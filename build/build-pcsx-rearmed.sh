#!/bin/sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
. "$SCRIPT_DIR/lib/common.sh"

[ "$(id -u)" -eq 0 ] || die "build-pcsx-rearmed.sh must run as root"

ROOTFS_DIR="$BUILD_ROOT/rootfs"
SOURCE_DIR="$BUILD_ROOT/src/pcsx-rearmed"
TARGET_DIR="$ROOTFS_DIR/tmp/a20-build/pcsx-rearmed"
OUT_DIR="$ARTIFACT_ROOT/opt/a20/emulation/cores"

run_chroot "$ROOTFS_DIR" apt-get update
run_chroot "$ROOTFS_DIR" apt-get install -y --no-install-recommends \
    build-essential
prepare_component_source pcsx-rearmed "$SOURCE_DIR"
case "$TARGET_DIR" in
    "$ROOTFS_DIR"/tmp/a20-build/*) rm -rf -- "$TARGET_DIR" ;;
    *) die "unsafe chroot build target: $TARGET_DIR" ;;
esac
mkdir -p "$TARGET_DIR" "$OUT_DIR"
cp -a "$SOURCE_DIR/." "$TARGET_DIR/"

run_chroot "$ROOTFS_DIR" /bin/sh -c '
set -eu
cd /tmp/a20-build/pcsx-rearmed
make -j"$(nproc)" -f Makefile.libretro platform=unix \
    GIT_VERSION=l-178-ge18c574
'

install -m 0755 "$TARGET_DIR/pcsx_rearmed_libretro.so" \
    "$OUT_DIR/pcsx_rearmed_libretro.so"
log "built PCSX-ReARMed libretro core"
