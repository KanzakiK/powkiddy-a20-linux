#!/bin/sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
. "$SCRIPT_DIR/lib/common.sh"

SOURCE_DIR="$BUILD_ROOT/src/linux-6.18.66"
KERNEL_OUT="$BUILD_ROOT/build/linux-6.18.66"
OUT_DIR="$ARTIFACT_ROOT/boot"
EXPECTED_IMAGE_SHA=066686ddb52c0871155af32bca0b28c59f359d2d7493becc89706bb0d6bbb840
EXPECTED_DTB_SHA=80aad639bcbd64e2d6f287a67d75bf6b5e339b035a8abb3fa97071be1bbc2c9f

prepare_component_source linux "$SOURCE_DIR"
rm -rf -- "$KERNEL_OUT"
mkdir -p "$KERNEL_OUT" "$OUT_DIR/dtb/amlogic"
cp "$REPO_ROOT/configs/linux/config-6.18.66-ophub" "$KERNEL_OUT/.config"

log "configuring Linux 6.18.66-ophub"
make -C "$SOURCE_DIR" O="$KERNEL_OUT" ARCH=arm64 \
    CROSS_COMPILE=aarch64-linux-gnu- olddefconfig

KERNEL_TARGETS=${A20_KERNEL_TARGETS:-"Image modules"}

log "building Linux targets: $KERNEL_TARGETS"
make -C "$SOURCE_DIR" O="$KERNEL_OUT" -j"$(nproc)" ARCH=arm64 \
    CROSS_COMPILE=aarch64-linux-gnu- \
    KBUILD_BUILD_VERSION=12 \
    KBUILD_BUILD_TIMESTAMP="Tue Dec 22 17:30:29 CST 2026" \
    KBUILD_BUILD_USER=liufe \
    KBUILD_BUILD_HOST=Z7000 \
    $KERNEL_TARGETS

release=$(cat "$KERNEL_OUT/include/config/kernel.release")
[ "$release" = "6.18.66-ophub" ] ||
    die "unexpected kernel release: $release"

cp "$KERNEL_OUT/arch/arm64/boot/Image" \
    "$OUT_DIR/zImage-6.18.66-osd2-n12-vblank-fix"
dtc -q -I dts -O dtb \
    -o "$OUT_DIR/dtb/amlogic/meson-sm1-a20-min.dtb" \
    "$REPO_ROOT/configs/dts/meson-sm1-a20-min.dts"

assert_sha256 "$OUT_DIR/dtb/amlogic/meson-sm1-a20-min.dtb" "$EXPECTED_DTB_SHA"

image_sha=$(sha256 "$OUT_DIR/zImage-6.18.66-osd2-n12-vblank-fix")
if [ "$image_sha" = "$EXPECTED_IMAGE_SHA" ]; then
    log "Linux Image exactly matches the current board #12 image"
else
    log "Linux Image rebuilt: $image_sha (current board: $EXPECTED_IMAGE_SHA)"
fi

log "kernel build tree: $KERNEL_OUT"
