#!/bin/sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)

log() {
    printf '[A20 install] %s\n' "$*" >&2
}

die() {
    printf '[A20 install] ERROR: %s\n' "$*" >&2
    exit 1
}

usage() {
    cat >&2 <<'EOF'
usage: sudo sh install-a20-tf.sh --target DEVICE [options]

Options:
  --target DEVICE              unmounted target TF card block device
  --root-gb N                  ext4 rootfs size on larger cards (default: 32)
  --bundle-dir DIR             extracted release directory (default: script dir)
  --work-dir DIR               disk-backed scratch directory (default: /var/tmp)
  --language CODE              initial interface language: zh-CN or en-US (default: zh-CN)
  --ssh-key FILE               public key installed for root and lordos
  --root-password-hash-file F  crypt(3) root password hash
  --apply                      erase the target and write the card
  --help                       show this help

Without --apply this prints the layout and verifies the release bundle only.
Without --ssh-key or --root-password-hash-file, --apply creates the default
local login lordos/1234. The root password stays locked in that default mode.
EOF
}

TARGET=
ROOT_GB=32
BUNDLE_DIR=$SCRIPT_DIR
WORK_PARENT=/var/tmp
LANGUAGE=zh-CN
SSH_KEY=
ROOT_HASH=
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
        --bundle-dir)
            [ "$#" -ge 2 ] || die "--bundle-dir needs a directory"
            BUNDLE_DIR=$2
            shift 2
            ;;
        --work-dir)
            [ "$#" -ge 2 ] || die "--work-dir needs a directory"
            WORK_PARENT=$2
            shift 2
            ;;
        --language)
            [ "$#" -ge 2 ] || die "--language needs zh-CN or en-US"
            LANGUAGE=$2
            shift 2
            ;;
        --ssh-key)
            [ "$#" -ge 2 ] || die "--ssh-key needs a file"
            SSH_KEY=$2
            shift 2
            ;;
        --root-password-hash-file)
            [ "$#" -ge 2 ] || die "--root-password-hash-file needs a file"
            ROOT_HASH=$2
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

[ "$(id -u)" -eq 0 ] || die "installer must run as root in Linux/WSL"
[ -n "$TARGET" ] || {
    usage
    die "--target is required"
}
case "$ROOT_GB" in
    ''|*[!0-9]*) die "invalid --root-gb: $ROOT_GB" ;;
esac
[ "$ROOT_GB" -ge 0 ] || die "invalid --root-gb: $ROOT_GB"
case "$LANGUAGE" in
    zh-CN|en-US) ;;
    *) die "unsupported language: $LANGUAGE" ;;
esac
[ -b "$TARGET" ] || die "target is not a block device: $TARGET"
[ -d "$WORK_PARENT" ] || die "scratch directory not found: $WORK_PARENT"

for command in sfdisk mkfs.vfat mcopy mmd mkfs.ext4 e2fsck fsck.vfat \
    zstd tar python3 openssl sha256sum lsblk blockdev partx debugfs
do
    command -v "$command" >/dev/null 2>&1 ||
        die "missing host command: $command"
done

for file in \
    rootfs.tar.zst \
    install-a20-tf.sh \
    README.md \
    SHA256SUMS \
    manifest.txt \
    boot/uEnv.txt \
    boot/boot.scr \
    boot/zImage-6.18.66-osd2-n12-vblank-fix \
    boot/uInitrd-6.18.66 \
    boot/dtb/amlogic/meson-sm1-a20-min.dtb \
    out/u-boot/uboot-v13-padded.bin \
    platform/android-boot/build-env.py \
    platform/android-boot/provision-a20-android.py \
    platform/android-boot/a20-env-guard.sh \
    platform/android-boot/a20_env_guard.rc
do
    [ -f "$BUNDLE_DIR/$file" ] ||
        die "release bundle is missing: $BUNDLE_DIR/$file"
done

log "verifying release checksums"
(cd "$BUNDLE_DIR" && sha256sum -c SHA256SUMS >/dev/null) ||
    die "release checksum verification failed"

TARGET=$(readlink -f -- "$TARGET")
TARGET_TYPE=$(lsblk -dn -o TYPE "$TARGET" 2>/dev/null || true)
case "$TARGET_TYPE" in
    disk|loop) ;;
    *) die "unsupported target type '$TARGET_TYPE': $TARGET" ;;
esac
if lsblk -nr -o MOUNTPOINT "$TARGET" 2>/dev/null |
    grep -q '[^[:space:]]'
then
    die "target or one of its partitions is mounted: $TARGET"
fi

SECTOR_SIZE=$(blockdev --getss "$TARGET")
TOTAL_SECTORS=$(blockdev --getsz "$TARGET")
[ "$SECTOR_SIZE" -eq 512 ] ||
    die "unsupported sector size $SECTOR_SIZE (expected 512)"
[ "$TOTAL_SECTORS" -gt 0 ] || die "cannot read target size: $TARGET"
TOTAL_MB=$((TOTAL_SECTORS / 2048))
MIN_TOTAL_MB=14336
[ "$TOTAL_MB" -ge "$MIN_TOTAL_MB" ] ||
    die "target is too small (${TOTAL_MB} MiB; minimum $MIN_TOTAL_MB MiB usable, a nominal 16 GB card)"

if [ "$ROOT_GB" -gt 0 ] &&
   [ "$TOTAL_MB" -ge $((ROOT_GB * 1024 + 4096)) ]
then
    ROOT_MB=$((ROOT_GB * 1024))
    P1_MB=$((TOTAL_MB - 1 - ROOT_MB))
else
    P1_MB=512
fi
P1_SECTORS=$((P1_MB * 2048))
P2_START=$((2048 + P1_SECTORS))
P2_SECTORS=$((TOTAL_SECTORS - P2_START))
P2_MB=$((P2_SECTORS / 2048))
[ "$P2_MB" -ge 10240 ] ||
    die "rootfs partition would be too small (${P2_MB} MiB)"

case "$TARGET" in
    *[0-9]) P1="${TARGET}p1"; P2="${TARGET}p2" ;;
    *) P1="${TARGET}1"; P2="${TARGET}2" ;;
esac

ROOT_UUID=$(sed -n 's/^root_uuid=//p' "$BUNDLE_DIR/manifest.txt" | head -n 1)
[ -n "$ROOT_UUID" ] || die "manifest has no root_uuid"
grep -q "root=UUID=$ROOT_UUID" "$BUNDLE_DIR/boot/uEnv.txt" ||
    die "uEnv.txt does not match manifest root_uuid"

if [ -n "$SSH_KEY" ]; then
    [ -f "$SSH_KEY" ] || die "SSH key file not found: $SSH_KEY"
    grep -Eq '^(ssh-|ecdsa-|sk-)' "$SSH_KEY" ||
        die "SSH key file is not an OpenSSH public key"
    if grep -q 'PRIVATE KEY' "$SSH_KEY"; then
        die "refusing to embed a private key"
    fi
fi
if [ -n "$ROOT_HASH" ]; then
    [ -f "$ROOT_HASH" ] || die "password hash file not found: $ROOT_HASH"
    hash_line=$(sed -n '1p' "$ROOT_HASH")
    case "$hash_line" in
        \$1\$*|\$5\$*|\$6\$*|\$y\$*|\$2a\$*|\$2b\$*|\$2y\$*) ;;
        *) die "unsupported crypt(3) password hash" ;;
    esac
fi

USE_DEFAULT_PASSWORD=0
if [ "$APPLY" -eq 1 ] && [ -z "$SSH_KEY" ] && [ -z "$ROOT_HASH" ]; then
    USE_DEFAULT_PASSWORD=1
fi

log "target=$TARGET type=$TARGET_TYPE size=$((TOTAL_MB / 1024)) GiB"
log "p1=$P1 (${P1_MB} MiB FAT32 TF)  p2=$P2 (${P2_MB} MiB ext4 UUID=$ROOT_UUID)"
if [ "$USE_DEFAULT_PASSWORD" -eq 1 ]; then
    log "credential: lordos/1234; root password remains locked"
fi
if [ "$APPLY" -ne 1 ]; then
    log "dry-run only; pass --apply to erase and write this target"
    exit 0
fi

ROOTFS_SOURCE_MB=$(sed -n 's/^rootfs_source_mb=//p' "$BUNDLE_DIR/manifest.txt" |
    head -n 1)
case "$ROOTFS_SOURCE_MB" in
    ''|*[!0-9]*) die "manifest has no valid rootfs_source_mb" ;;
esac
AVAILABLE_MB=$(df -Pm "$WORK_PARENT" | awk 'NR == 2 { print $4 }')
[ "$AVAILABLE_MB" -ge $((ROOTFS_SOURCE_MB + 1024)) ] ||
    die "insufficient scratch space in $WORK_PARENT: ${AVAILABLE_MB} MiB available, need $((ROOTFS_SOURCE_MB + 1024)) MiB"

WORK_ROOT=$(mktemp -d "$WORK_PARENT/a20-rootfs.XXXXXX")
ROOT_MOUNT=
cleanup() {
    if [ -n "$ROOT_MOUNT" ]; then
        umount "$ROOT_MOUNT" 2>/dev/null || true
    fi
    rm -rf -- "$WORK_ROOT"
}
trap cleanup EXIT HUP INT TERM
ROOTFS_DIR="$WORK_ROOT/rootfs"
mkdir -p "$ROOTFS_DIR"

log "extracting runtime rootfs"
tar --numeric-owner --xattrs --xattrs-include='*' --acls \
    -I zstd -xpf "$BUNDLE_DIR/rootfs.tar.zst" -C "$ROOTFS_DIR"
[ -f "$ROOTFS_DIR/a20-use-systemd" ] ||
    die "extracted rootfs is missing a20-use-systemd"
[ -L "$ROOTFS_DIR/usr/local/bin/retroarch" ] ||
    die "extracted rootfs is missing the RetroArch entry link"
[ "$(readlink "$ROOTFS_DIR/usr/local/bin/retroarch")" = \
  "/usr/local/bin/a20-retroarch" ] ||
    die "extracted rootfs has an unexpected RetroArch entry target"
[ -f "$ROOTFS_DIR/usr/local/sbin/a20-locale" ] ||
    die "extracted rootfs is missing a20-locale"
[ -f "$ROOTFS_DIR/swapfile" ] ||
    die "extracted rootfs is missing /swapfile"
swap_bytes=$(stat -c '%s' "$ROOTFS_DIR/swapfile")
[ "$swap_bytes" -ge 2147483648 ] ||
    die "extracted /swapfile is smaller than 2 GiB"

python3 "$ROOTFS_DIR/usr/local/sbin/a20-locale" \
    --root "$ROOTFS_DIR" set "$LANGUAGE"
grep -qx "A20_LOCALE=$LANGUAGE" "$ROOTFS_DIR/etc/a20-locale.conf" ||
    die "could not apply requested language: $LANGUAGE"

if [ -n "$SSH_KEY" ]; then
    install -d -m 0700 -o root -g root "$ROOTFS_DIR/root/.ssh"
    install -m 0600 -o root -g root "$SSH_KEY" \
        "$ROOTFS_DIR/root/.ssh/authorized_keys"
    lordos_ids=$(stat -c '%u:%g' "$ROOTFS_DIR/home/lordos")
    install -d -m 0700 -o root -g root "$ROOTFS_DIR/home/lordos/.ssh"
    install -m 0600 "$SSH_KEY" \
        "$ROOTFS_DIR/home/lordos/.ssh/authorized_keys"
    chown "$lordos_ids" "$ROOTFS_DIR/home/lordos/.ssh" \
        "$ROOTFS_DIR/home/lordos/.ssh/authorized_keys"
fi

if [ -n "$ROOT_HASH" ] || [ "$USE_DEFAULT_PASSWORD" -eq 1 ]; then
    shadow="$ROOTFS_DIR/etc/shadow"
    [ -f "$shadow" ] || die "rootfs has no /etc/shadow"
    shadow_tmp="$WORK_ROOT/shadow"
    if [ "$USE_DEFAULT_PASSWORD" -eq 1 ]; then
        salt=$(openssl rand -hex 8)
        default_hash=$(printf '1234\n' |
            openssl passwd -6 -salt "$salt" -stdin)
        case "$default_hash" in
            \$6\$*) ;;
            *) die "failed to generate default password hash" ;;
        esac
        awk -v replacement="$default_hash" '
            BEGIN { FS = OFS = ":" }
            $1 == "root" { $2 = "!" }
            $1 == "lordos" { $2 = replacement }
            { print }
        ' "$shadow" > "$shadow_tmp"
    else
        awk -v replacement="$hash_line" '
            BEGIN { FS = OFS = ":" }
            $1 == "root" { $2 = replacement }
            { print }
        ' "$shadow" > "$shadow_tmp"
    fi
    shadow_owner=$(stat -c '%u:%g' "$shadow")
    shadow_mode=$(stat -c '%a' "$shadow")
    install -m "$shadow_mode" "$shadow_tmp" "$shadow"
    chown "$shadow_owner" "$shadow"
fi

ROOTFS_MB=$(du -sm "$ROOTFS_DIR" | awk '{ print $1 }')
[ "$ROOTFS_MB" -lt $((P2_MB - 256)) ] ||
    die "rootfs is ${ROOTFS_MB} MiB, too large for ${P2_MB} MiB partition"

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
mcopy -i "$P1" "$BUNDLE_DIR/boot/uEnv.txt" ::uEnv.txt
mcopy -i "$P1" "$BUNDLE_DIR/boot/boot.scr" ::boot.scr
mcopy -i "$P1" \
    "$BUNDLE_DIR/boot/zImage-6.18.66-osd2-n12-vblank-fix" \
    ::zImage-6.18.66-osd2-n12-vblank-fix
mcopy -i "$P1" "$BUNDLE_DIR/boot/uInitrd-6.18.66" ::uInitrd-6.18.66
mmd -i "$P1" ::dtb
mmd -i "$P1" ::dtb/amlogic
mcopy -i "$P1" \
    "$BUNDLE_DIR/boot/dtb/amlogic/meson-sm1-a20-min.dtb" \
    ::dtb/amlogic/meson-sm1-a20-min.dtb
fsck.vfat -n "$P1" >/dev/null

log "creating ext4 rootfs partition (${ROOTFS_MB} MiB source)"
mkfs.ext4 -q -F -L armbian-rootfs -U "$ROOT_UUID" -m 1 \
    -d "$ROOTFS_DIR" "$P2"
sync
e2fsck -fn "$P2" >/dev/null
ROOT_MOUNT="$WORK_ROOT/mnt-root"
mkdir -p "$ROOT_MOUNT"
mount -t ext4 "$P2" "$ROOT_MOUNT"
# tar --sparse and mkfs.ext4 -d both preserve holes. swapon rejects such a
# file, so allocate it inside the final ext4 filesystem and recreate its
# signature before declaring the card ready.
fallocate -l "$swap_bytes" "$ROOT_MOUNT/swapfile"
chmod 0600 "$ROOT_MOUNT/swapfile"
swap_blocks=$(stat -c '%b' "$ROOT_MOUNT/swapfile")
[ $((swap_blocks * 512)) -ge "$swap_bytes" ] ||
    die "installed /swapfile still contains holes"
mkswap "$ROOT_MOUNT/swapfile" >/dev/null
[ "$(blkid -p -s TYPE -o value "$ROOT_MOUNT/swapfile")" = swap ] ||
    die "installed /swapfile has no swap signature"
sync
umount "$ROOT_MOUNT"
ROOT_MOUNT=
e2fsck -fn "$P2" >/dev/null
debugfs -R 'cat /etc/a20-locale.conf' "$P2" 2>/dev/null |
    grep -qx "A20_LOCALE=$LANGUAGE" ||
    die "written rootfs content verification failed"
debugfs -R 'stat /usr/local/bin/retroarch' "$P2" 2>/dev/null |
    grep -q 'Type: symlink' ||
    die "written rootfs lost the RetroArch entry link"
sync

log "card ready: $TARGET (p1=/roms ${P1_MB} MiB, p2=/ ${P2_MB} MiB)"
