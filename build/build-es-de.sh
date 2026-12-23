#!/bin/sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
. "$SCRIPT_DIR/lib/common.sh"

[ "$(id -u)" -eq 0 ] || die "build-es-de.sh must run as root"

ROOTFS_DIR="$BUILD_ROOT/rootfs"
SOURCE_DIR="$BUILD_ROOT/src/es-de"
TARGET_DIR="$ROOTFS_DIR/tmp/a20-build/es-de"
OUT_DIR="$ARTIFACT_ROOT/opt/a20/es-de"
ES_DE_SOURCE_DATE_EPOCH=${A20_ES_DE_EPOCH:-1797974593}

[ -x "$ROOTFS_DIR/usr/bin/cmake" ] || die "rootfs is not built"

run_chroot "$ROOTFS_DIR" apt-get update
run_chroot "$ROOTFS_DIR" apt-get install -y --no-install-recommends \
    libsdl2-dev libharfbuzz-dev libicu-dev libgit2-dev libpugixml-dev \
    libbluetooth-dev libfreeimage-dev libavcodec-dev libavformat-dev \
    libavutil-dev libswscale-dev libswresample-dev libcurl4-openssl-dev \
    libfreetype-dev libgl-dev libgles-dev libegl-dev

prepare_component_source es-de "$SOURCE_DIR"
case "$TARGET_DIR" in
    "$ROOTFS_DIR"/tmp/a20-build/*) rm -rf -- "$TARGET_DIR" ;;
    *) die "unsafe chroot build target: $TARGET_DIR" ;;
esac
mkdir -p "$TARGET_DIR" "$OUT_DIR"
cp -a "$SOURCE_DIR/." "$TARGET_DIR/"

run_chroot "$ROOTFS_DIR" env \
    SOURCE_DATE_EPOCH="$ES_DE_SOURCE_DATE_EPOCH" \
    /bin/sh -c '
set -eu
cd /tmp/a20-build/es-de
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DGLES=ON \
    -DAPPLICATION_UPDATER=OFF
cmake --build build -j"$(nproc)" --target es-de
'

install -m 0755 "$TARGET_DIR/es-de" "$OUT_DIR/es-de"
cp -a "$TARGET_DIR/resources" "$OUT_DIR/"
cp -a "$TARGET_DIR/themes" "$OUT_DIR/"
install -m 0644 "$REPO_ROOT/platform/es-de-assets/splash.png" \
    "$OUT_DIR/resources/graphics/splash.png"
log "built ES-DE GLES binary and resources"
