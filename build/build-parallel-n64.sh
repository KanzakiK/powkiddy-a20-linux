#!/bin/sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
. "$SCRIPT_DIR/lib/common.sh"

[ "$(id -u)" -eq 0 ] || die "build-parallel-n64.sh must run as root"

ROOTFS_DIR="$BUILD_ROOT/rootfs"
SOURCE_DIR="$BUILD_ROOT/src/parallel-n64"
TARGET_DIR="$ROOTFS_DIR/tmp/a20-build/parallel-n64"
OUT_DIR="$ARTIFACT_ROOT/opt/a20/emulation/cores"
GIT_VERSION="\\ $(expected_commit parallel-n64 | cut -c1-7)"

run_chroot "$ROOTFS_DIR" apt-get update
run_chroot "$ROOTFS_DIR" apt-get install -y --no-install-recommends \
    build-essential libpng-dev zlib1g-dev
prepare_component_source parallel-n64 "$SOURCE_DIR"
case "$TARGET_DIR" in
    "$ROOTFS_DIR"/tmp/a20-build/*) rm -rf -- "$TARGET_DIR" ;;
    *) die "unsafe chroot build target: $TARGET_DIR" ;;
esac
mkdir -p "$TARGET_DIR" "$OUT_DIR"
cp -a "$SOURCE_DIR/." "$TARGET_DIR/"

run_chroot "$ROOTFS_DIR" env GIT_VERSION="$GIT_VERSION" /bin/sh -c '
set -eu
cd /tmp/a20-build/parallel-n64
make -j"$(nproc)" platform=unix
'

install -m 0755 "$TARGET_DIR/parallel_n64_libretro.so" \
    "$OUT_DIR/parallel_n64_libretro.so"
log "built parallel-n64 libretro core"
