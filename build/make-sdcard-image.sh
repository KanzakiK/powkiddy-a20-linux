#!/bin/sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
. "$SCRIPT_DIR/lib/common.sh"

[ "$(id -u)" -eq 0 ] || die "make-sdcard-image.sh must run as root in WSL"

ROOTFS_DIR="$BUILD_ROOT/rootfs"
ROOT_UUID=${A20_ROOT_UUID:-0384276f-e8fd-460b-b463-681300d87660}
IMAGE_MB=${A20_IMAGE_SIZE_MB:-16384}
BOOT_MB=${A20_BOOT_PART_MB:-512}
IMAGE_PATH=${1:-"$ARTIFACT_ROOT/a20-armbian-lordos-es-6.18.66.img"}
WORK_DIR="$BUILD_ROOT/image"

case "$IMAGE_MB" in ''|*[!0-9]*) die "invalid A20_IMAGE_SIZE_MB" ;; esac
case "$BOOT_MB" in ''|*[!0-9]*) die "invalid A20_BOOT_PART_MB" ;; esac
[ "$BOOT_MB" -ge 64 ] || die "boot partition must be at least 64 MiB"
[ "$IMAGE_MB" -gt $((BOOT_MB + 1024)) ] || die "image is too small"

"$SCRIPT_DIR/assemble-rootfs.sh" "$ROOT_UUID"

ROOTFS_MB=$(du -sm "$ROOTFS_DIR" | awk '{ print $1 }')
P2_MB=$((IMAGE_MB - BOOT_MB - 1))
[ "$ROOTFS_MB" -lt $((P2_MB - 128)) ] || {
    die "rootfs is ${ROOTFS_MB} MiB, too large for ${P2_MB} MiB partition"
}

mkdir -p "$WORK_DIR" "$(dirname -- "$IMAGE_PATH")"
BOOT_IMG="$WORK_DIR/boot.fat"
ROOT_IMG="$WORK_DIR/rootfs.ext4"
rm -f -- "$BOOT_IMG" "$ROOT_IMG" "$IMAGE_PATH" "$IMAGE_PATH.sha256"

log "creating FAT32 /roms partition"
truncate -s "${BOOT_MB}M" "$BOOT_IMG"
mkfs.vfat -F 32 -n TF "$BOOT_IMG" >/dev/null
mcopy -i "$BOOT_IMG" "$ARTIFACT_ROOT/boot/uEnv.txt" ::uEnv.txt
mcopy -i "$BOOT_IMG" "$ARTIFACT_ROOT/boot/boot.scr" ::boot.scr
mcopy -i "$BOOT_IMG" \
    "$ARTIFACT_ROOT/boot/zImage-6.18.66-osd2-n12-vblank-fix" \
    ::zImage-6.18.66-osd2-n12-vblank-fix
mcopy -i "$BOOT_IMG" "$ARTIFACT_ROOT/boot/uInitrd-6.18.66" \
    ::uInitrd-6.18.66
mmd -i "$BOOT_IMG" ::dtb
mmd -i "$BOOT_IMG" ::dtb/amlogic
mcopy -i "$BOOT_IMG" \
    "$ARTIFACT_ROOT/boot/dtb/amlogic/meson-sm1-a20-min.dtb" \
    ::dtb/amlogic/meson-sm1-a20-min.dtb
fsck.vfat -n "$BOOT_IMG" >/dev/null

log "creating ext4 rootfs partition ($ROOT_UUID)"
truncate -s "${P2_MB}M" "$ROOT_IMG"
mkfs.ext4 -q -F -L armbian-rootfs -U "$ROOT_UUID" -m 1 \
    -d "$ROOTFS_DIR" "$ROOT_IMG"
e2fsck -fn "$ROOT_IMG" >/dev/null

log "assembling ${IMAGE_MB} MiB disk image"
truncate -s "${IMAGE_MB}M" "$IMAGE_PATH"
P1_SECTORS=$((BOOT_MB * 2048))
P2_START=$((2048 + P1_SECTORS))
{
    echo 'label: dos'
    echo 'unit: sectors'
    echo "start=2048, size=$P1_SECTORS, type=c, bootable"
    echo "start=$P2_START, type=83"
} | sfdisk -q "$IMAGE_PATH"

dd if="$BOOT_IMG" of="$IMAGE_PATH" bs=1M seek=1 \
    conv=notrunc,sparse status=none
P2_SEEK_MB=$((BOOT_MB + 1))
dd if="$ROOT_IMG" of="$IMAGE_PATH" bs=1M seek="$P2_SEEK_MB" \
    conv=notrunc,sparse status=none
sync

MANIFEST="$IMAGE_PATH.manifest.txt"
{
    echo "image=$IMAGE_PATH"
    echo "image_size_bytes=$(stat -c %s "$IMAGE_PATH")"
    echo "root_uuid=$ROOT_UUID"
    echo "boot_partition_mb=$BOOT_MB"
    echo "rootfs_partition_mb=$P2_MB"
    echo "rootfs_source_mb=$ROOTFS_MB"
    echo "superproject_commit=$(git -C "$REPO_ROOT" rev-parse HEAD)"
    echo "[partition-table]"
    sfdisk -d "$IMAGE_PATH"
    echo "[boot-files]"
    mdir -i "$BOOT_IMG" -/ :: 2>/dev/null || true
    echo "[boot-sha256]"
    sha256sum \
        "$ARTIFACT_ROOT/boot/uEnv.txt" \
        "$ARTIFACT_ROOT/boot/boot.scr" \
        "$ARTIFACT_ROOT/boot/zImage-6.18.66-osd2-n12-vblank-fix" \
        "$ARTIFACT_ROOT/boot/uInitrd-6.18.66" \
        "$ARTIFACT_ROOT/boot/dtb/amlogic/meson-sm1-a20-min.dtb"
} > "$MANIFEST"

log "hashing disk image"
sha256sum "$IMAGE_PATH" > "$IMAGE_PATH.sha256"
rm -f -- "$BOOT_IMG" "$ROOT_IMG"

log "image ready: $IMAGE_PATH"
