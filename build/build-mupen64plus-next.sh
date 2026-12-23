#!/bin/sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
. "$SCRIPT_DIR/lib/common.sh"

[ "$(id -u)" -eq 0 ] || die "build-mupen64plus-next.sh must run as root"

ROOTFS_DIR="$BUILD_ROOT/rootfs"
SOURCE_DIR="$BUILD_ROOT/src/mupen64plus-next"
TARGET_DIR="$ROOTFS_DIR/tmp/a20-build/mupen64plus-next"
OUT_DIR="$ARTIFACT_ROOT/opt/a20/emulation/cores"
GIT_VERSION="\\ $(expected_commit mupen64plus-next | cut -c1-7)"

[ -x "$ROOTFS_DIR/usr/bin/make" ] || die "rootfs is not built"

run_chroot "$ROOTFS_DIR" apt-get update
run_chroot "$ROOTFS_DIR" apt-get install -y --no-install-recommends \
    build-essential libpng-dev zlib1g-dev

prepare_component_source mupen64plus-next "$SOURCE_DIR"
case "$TARGET_DIR" in
    "$ROOTFS_DIR"/tmp/a20-build/*) rm -rf -- "$TARGET_DIR" ;;
    *) die "unsafe chroot build target: $TARGET_DIR" ;;
esac
mkdir -p "$TARGET_DIR" "$OUT_DIR"
cp -a "$SOURCE_DIR/." "$TARGET_DIR/"

run_chroot "$ROOTFS_DIR" env GIT_VERSION="$GIT_VERSION" /bin/sh -c '
set -eu
cd /tmp/a20-build/mupen64plus-next
make -j"$(nproc)" platform=unix ARCH=aarch64 FORCE_GLES3=1
'

install -m 0755 "$TARGET_DIR/mupen64plus_next_libretro.so" \
    "$OUT_DIR/mupen64plus_next_libretro.so"
log "built Mupen64Plus-Next GLES3 libretro core"
