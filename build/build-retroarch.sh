#!/bin/sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
. "$SCRIPT_DIR/lib/common.sh"

[ "$(id -u)" -eq 0 ] || die "build-retroarch.sh must run as root"

ROOTFS_DIR="$BUILD_ROOT/rootfs"
SOURCE_DIR="$BUILD_ROOT/src/retroarch"
TARGET_DIR="$ROOTFS_DIR/tmp/a20-build/retroarch"
OUT_DIR="$ARTIFACT_ROOT/opt/a20/retroarch-gles3/bin"
RETROARCH_GIT_VERSION=${A20_RETROARCH_GIT_VERSION:-$(expected_commit retroarch | cut -c1-7)}
RETROARCH_SOURCE_DATE_EPOCH=${A20_RETROARCH_EPOCH:-1797724800}

[ -x "$ROOTFS_DIR/usr/bin/make" ] || die "rootfs is not built"

run_chroot "$ROOTFS_DIR" apt-get update
run_chroot "$ROOTFS_DIR" apt-get install -y --no-install-recommends \
    libsdl2-dev libxkbcommon-dev libdrm-dev libudev-dev zlib1g-dev \
    libfreetype-dev libasound2-dev

prepare_component_source retroarch "$SOURCE_DIR"
case "$TARGET_DIR" in
    "$ROOTFS_DIR"/tmp/a20-build/*) rm -rf -- "$TARGET_DIR" ;;
    *) die "unsafe chroot build target: $TARGET_DIR" ;;
esac
mkdir -p "$TARGET_DIR" "$OUT_DIR"
cp -a "$SOURCE_DIR/." "$TARGET_DIR/"

run_chroot "$ROOTFS_DIR" env \
    GIT_VERSION="$RETROARCH_GIT_VERSION" \
    SOURCE_DATE_EPOCH="$RETROARCH_SOURCE_DATE_EPOCH" \
    /bin/sh -c '
set -eu
cd /tmp/a20-build/retroarch
./configure --prefix=/opt/a20/retroarch-gles3 \
    --enable-sdl2 --disable-sdl3 --disable-opengl1 --disable-opengl \
    --enable-opengles --enable-opengles3 --enable-opengles3_1 \
    --disable-vulkan --disable-x11 --disable-wayland --disable-kms \
    --enable-alsa --disable-pulse --enable-udev --disable-qt \
    --disable-discord --disable-vg --disable-ffmpeg \
    --enable-freetype --enable-zlib
make -j"$(nproc)"
'

install -m 0755 "$TARGET_DIR/retroarch" "$OUT_DIR/retroarch"
log "built RetroArch GLES3 binary"
