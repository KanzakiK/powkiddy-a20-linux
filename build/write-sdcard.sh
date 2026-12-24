#!/bin/sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
. "$SCRIPT_DIR/lib/common.sh"

[ "$(id -u)" -eq 0 ] || die "write-sdcard.sh must run as root in WSL/Linux"

usage() {
    cat >&2 <<'EOF'
usage: sudo build/write-sdcard.sh --target DEVICE [options]

Options:
  --target DEVICE       unmounted block device (for example /dev/sdX or /dev/mmcblkX)
  --root-gb N           rootfs size for large cards (default: 32; falls back to 512 MiB boot + rest)
  --rootfs-dir DIR      assembled rootfs directory (default: $A20_BUILD_ROOT/rootfs)
  --apply               actually partition and format DEVICE; without it only print the plan
  --help                show this help

This creates:
  p1 FAT32 label TF       boot files plus /roms storage
  p2 ext4 label armbian-rootfs  fixed UUID used by out/boot/uEnv.txt

On a 128 GB card the default plan is about 87 GiB for /roms and 32 GiB for rootfs,
matching the current board layout.  It never writes a block device unless --apply is given.
EOF
}

TARGET=
ROOT_GB=${A20_ROOT_PART_GB:-32}
ROOTFS_DIR=$BUILD_ROOT/rootfs
APPLY=0

while [ "$#" -gt 0 ]; do
    case "$1" in
        --target)
            [ "$#" -ge 2 ] || die "--target needs a device"
            TARGET=$2
            shift 2
            ;;
        --root-gb)
            [ "$#" -ge 2 ] || die "--root-gb needs a number"
            ROOT_GB=$2
            shift 2
            ;;
        --rootfs-dir)
            [ "$#" -ge 2 ] || die "--rootfs-dir needs a directory"
            ROOTFS_DIR=$2
            shift 2
            ;;
        --apply)
            APPLY=1
            shift
            ;;
        --help|-h)
            usage
            exit 0
            ;;
        *)
            usage
            die "unknown argument: $1"
            ;;
    esac
done

[ -n "$TARGET" ] || {
    usage
    die "--target is required"
}
[ -b "$TARGET" ] || die "target is not a block device: $TARGET"
[ -d "$ROOTFS_DIR" ] || die "assembled rootfs directory not found: $ROOTFS_DIR"
[ -f "$ROOTFS_DIR/a20-use-systemd" ] ||
    die "rootfs is not assembled (missing a20-use-systemd): $ROOTFS_DIR"
case "$ROOT_GB" in
    ''|*[!0-9]*) die "invalid --root-gb: $ROOT_GB" ;;
esac
[ "$ROOT_GB" -ge 0 ] || die "invalid --root-gb: $ROOT_GB"

TARGET=$(readlink -f -- "$TARGET")
TARGET_TYPE=$(lsblk -dn -o TYPE "$TARGET" 2>/dev/null || true)
case "$TARGET_TYPE" in
    disk|loop) ;;
    *) die "unsupported target type '$TARGET_TYPE': $TARGET" ;;
esac
if lsblk -nr -o MOUNTPOINT "$TARGET" 2>/dev/null | grep -q '[^[:space:]]'; then
    die "target or one of its partitions is mounted: $TARGET"
fi

SECTOR_SIZE=$(blockdev --getss "$TARGET")
TOTAL_SECTORS=$(blockdev --getsz "$TARGET")
[ "$SECTOR_SIZE" -eq 512 ] || die "unsupported sector size $SECTOR_SIZE (expected 512)"
[ "$TOTAL_SECTORS" -gt 0 ] || die "cannot read target size: $TARGET"
TOTAL_MB=$((TOTAL_SECTORS / 2048))
[ "$TOTAL_MB" -ge 1024 ] || die "target is too small (${TOTAL_MB} MiB)"

if [ "$ROOT_GB" -gt 0 ] && [ "$TOTAL_MB" -ge $((ROOT_GB * 1024 + 4096)) ]; then
    ROOT_MB=$((ROOT_GB * 1024))
    P1_MB=$((TOTAL_MB - 1 - ROOT_MB))
else
    P1_MB=512
    [ "$TOTAL_MB" -ge 2048 ] || die "target < 2 GiB cannot hold the A20 base layout"
fi
P1_SECTORS=$((P1_MB * 2048))
P2_START=$((2048 + P1_SECTORS))
P2_SECTORS=$((TOTAL_SECTORS - P2_START))
[ "$P2_SECTORS" -gt $((1024 * 1024)) ] || die "rootfs partition would be too small"

case "$TARGET" in
    *[0-9]) P1="${TARGET}p1"; P2="${TARGET}p2" ;;
    *) P1="${TARGET}1"; P2="${TARGET}2" ;;
esac

ROOT_UUID=${A20_ROOT_UUID:-0384276f-e8fd-460b-b463-681300d87660}
BOOT_DIR="$ARTIFACT_ROOT/boot"
for file in \
    uEnv.txt boot.scr zImage-6.18.66-osd2-n12-vblank-fix \
    uInitrd-6.18.66 dtb/amlogic/meson-sm1-a20-min.dtb
do
    [ -f "$BOOT_DIR/$file" ] || die "missing boot artifact: $BOOT_DIR/$file"
done
grep -q "root=UUID=$ROOT_UUID" "$BOOT_DIR/uEnv.txt" ||
    die "uEnv.txt does not contain root=UUID=$ROOT_UUID"

log "target=$TARGET type=$TARGET_TYPE size=$((TOTAL_MB / 1024)) GiB"
log "p1=$P1 (${P1_MB} MiB FAT32 TF)  p2=$P2 (${ROOT_MB:-$((P2_SECTORS / 2048))} MiB ext4 UUID=$ROOT_UUID)"
log "rootfs source=$ROOTFS_DIR"
if [ "$APPLY" -ne 1 ]; then
    log "dry-run only; pass --apply to erase and write this target"
    exit 0
fi

log "writing MBR partition table"
printf 'label: dos\nunit: sectors\nsector-size: 512\nstart=2048, size=%s, type=c, bootable\nstart=%s, size=%s, type=83\n' \
    "$P1_SECTORS" "$P2_START" "$P2_SECTORS" |
    sfdisk --quiet --wipe always "$TARGET"
sync
partx -u "$TARGET" 2>/dev/null || blockdev --rereadpt "$TARGET" || true
i=0
while [ ! -b "$P1" ] || [ ! -b "$P2" ]; do
    i=$((i + 1))
    [ "$i" -le 15 ] || die "partition nodes did not appear: $P1 $P2"
    sleep 1
done

log "formatting FAT32 boot/roms partition"
mkfs.vfat -F 32 -n TF "$P1" >/dev/null
mcopy -i "$P1" "$BOOT_DIR/uEnv.txt" ::uEnv.txt
mcopy -i "$P1" "$BOOT_DIR/boot.scr" ::boot.scr
mcopy -i "$P1" \
    "$BOOT_DIR/zImage-6.18.66-osd2-n12-vblank-fix" \
    ::zImage-6.18.66-osd2-n12-vblank-fix
mcopy -i "$P1" "$BOOT_DIR/uInitrd-6.18.66" ::uInitrd-6.18.66
mmd -i "$P1" ::dtb
mmd -i "$P1" ::dtb/amlogic
mcopy -i "$P1" \
    "$BOOT_DIR/dtb/amlogic/meson-sm1-a20-min.dtb" \
    ::dtb/amlogic/meson-sm1-a20-min.dtb
fsck.vfat -n "$P1" >/dev/null

log "creating ext4 rootfs partition"
mkfs.ext4 -q -F -L armbian-rootfs -U "$ROOT_UUID" -m 1 \
    -d "$ROOTFS_DIR" "$P2"
sync
e2fsck -fn "$P2" >/dev/null
sync

log "card ready: $TARGET (p1=/roms ${P1_MB} MiB, p2=/ ${ROOT_MB:-$((P2_SECTORS / 2048))} MiB)"
