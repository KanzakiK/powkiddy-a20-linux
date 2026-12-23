#!/bin/sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
. "$SCRIPT_DIR/lib/common.sh"

SOURCE_DIR="$BUILD_ROOT/src/linux-6.18.66"
KERNEL_OUT="$BUILD_ROOT/build/linux-6.18.66"
OUT_DIR="$ARTIFACT_ROOT/modules"

[ -f "$KERNEL_OUT/include/config/kernel.release" ] ||
    die "run build/build-linux.sh first"

mkdir -p "$OUT_DIR"

build_module() {
    name=$1
    stage="$BUILD_ROOT/build/modules/$name"
    rm -rf -- "$stage"
    mkdir -p "$stage"
    cp "$REPO_ROOT/platform/kernel-modules/$name/"* "$stage/"
    make -C "$SOURCE_DIR" O="$KERNEL_OUT" M="$stage" \
        ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- \
        KBUILD_MODPOST_WARN=1 modules
    cp "$stage/$name.ko" "$OUT_DIR/$name.ko"
    log "built $name.ko"
}

build_module a20-axp209-psy
build_module a20-spk-ctl

CODECS_DIR="$BUILD_ROOT/src/meson-sm1-codecs"
prepare_component_source meson-sm1-codecs "$CODECS_DIR"
make -C "$CODECS_DIR" KDIR="$KERNEL_OUT" \
    ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- \
    CC=aarch64-linux-gnu-gcc KBUILD_MODPOST_WARN=1

mkdir -p "$OUT_DIR/codecs"
cp "$CODECS_DIR/vdec/meson-vdec.ko" "$OUT_DIR/codecs/"
cp "$CODECS_DIR/venc-h264/amvenc_avc.ko" "$OUT_DIR/codecs/"
cp "$CODECS_DIR/venc-hevc/amvenc_hevc.ko" "$OUT_DIR/codecs/"
cp "$CODECS_DIR/venc-h264/venc" "$OUT_DIR/codecs/venc"
log "built codec modules and venc"
