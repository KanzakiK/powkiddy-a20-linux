#!/bin/sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
. "$SCRIPT_DIR/lib/common.sh"

[ "$(id -u)" -eq 0 ] || die "build-cage.sh must run as root"

ROOTFS_DIR="$BUILD_ROOT/rootfs"
SOURCE_DIR="$BUILD_ROOT/src/cage"
TARGET_DIR="$ROOTFS_DIR/tmp/a20-build/cage"
OUT_DIR="$ARTIFACT_ROOT/usr/local/bin"

[ -x "$ROOTFS_DIR/usr/bin/meson" ] || die "rootfs is not built"

run_chroot "$ROOTFS_DIR" apt-get update
run_chroot "$ROOTFS_DIR" apt-get install -y --no-install-recommends \
    libwlroots-0.18-dev

prepare_component_source cage "$SOURCE_DIR"
case "$TARGET_DIR" in
    "$ROOTFS_DIR"/tmp/a20-build/*) rm -rf -- "$TARGET_DIR" ;;
    *) die "unsafe chroot build target: $TARGET_DIR" ;;
esac
mkdir -p "$TARGET_DIR" "$OUT_DIR"
cp -a "$SOURCE_DIR/." "$TARGET_DIR/"

run_chroot "$ROOTFS_DIR" /bin/sh -c '
set -eu
cd /tmp/a20-build/cage
meson setup build --buildtype=release -Dwerror=true
meson compile -C build
'

install -m 0755 "$TARGET_DIR/build/cage" "$OUT_DIR/cage-a20"
log "built Cage aarch64 binary"
