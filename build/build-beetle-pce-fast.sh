#!/bin/sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
. "$SCRIPT_DIR/lib/common.sh"

[ "$(id -u)" -eq 0 ] || die "build-beetle-pce-fast.sh must run as root"

ROOTFS_DIR="$BUILD_ROOT/rootfs"
SOURCE_DIR="$BUILD_ROOT/src/beetle-pce-fast"
TARGET_DIR="$ROOTFS_DIR/tmp/a20-build/beetle-pce-fast"
OUT_DIR="$ARTIFACT_ROOT/opt/a20/emulation/cores"

run_chroot "$ROOTFS_DIR" apt-get update
run_chroot "$ROOTFS_DIR" apt-get install -y --no-install-recommends \
    build-essential
prepare_component_source beetle-pce-fast "$SOURCE_DIR"
case "$TARGET_DIR" in
    "$ROOTFS_DIR"/tmp/a20-build/*) rm -rf -- "$TARGET_DIR" ;;
    *) die "unsafe chroot build target: $TARGET_DIR" ;;
esac
mkdir -p "$TARGET_DIR" "$OUT_DIR"
cp -a "$SOURCE_DIR/." "$TARGET_DIR/"

run_chroot "$ROOTFS_DIR" /bin/sh -c '
set -eu
cd /tmp/a20-build/beetle-pce-fast
make -j"$(nproc)" platform=unix
'

install -m 0755 "$TARGET_DIR/mednafen_pce_fast_libretro.so" \
    "$OUT_DIR/mednafen_pce_fast_libretro.so"
log "built Mednafen PCE Fast libretro core"
