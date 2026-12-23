#!/bin/sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
. "$SCRIPT_DIR/lib/common.sh"

[ "$(id -u)" -eq 0 ] || die "build-flycast.sh must run as root"

ROOTFS_DIR="$BUILD_ROOT/rootfs"
SOURCE_DIR="$BUILD_ROOT/src/flycast"
CORE_TARGET="$ROOTFS_DIR/tmp/a20-build/flycast-libretro"
STANDALONE_TARGET="$ROOTFS_DIR/tmp/a20-build/flycast-standalone"
CORE_OUT="$ARTIFACT_ROOT/opt/a20/emulation/cores"
STANDALONE_OUT="$ARTIFACT_ROOT/opt/a20/emulation/standalone/flycast"

[ -x "$ROOTFS_DIR/usr/bin/cmake" ] || die "rootfs is not built"

run_chroot "$ROOTFS_DIR" apt-get update
run_chroot "$ROOTFS_DIR" apt-get install -y --no-install-recommends \
    libsdl2-dev libegl-dev libgles-dev libcurl4-openssl-dev libpng-dev \
    libzstd-dev libzip-dev liblzma-dev libbz2-dev libpulse-dev \
    libevdev-dev libasound2-dev libudev-dev

prepare_component_source flycast "$SOURCE_DIR"
for dir in "$CORE_TARGET" "$STANDALONE_TARGET"; do
    case "$dir" in
        "$ROOTFS_DIR"/tmp/a20-build/*) rm -rf -- "$dir" ;;
        *) die "unsafe chroot build target: $dir" ;;
    esac
done
mkdir -p "$CORE_TARGET" "$STANDALONE_TARGET" "$CORE_OUT" "$STANDALONE_OUT"
cp -a "$SOURCE_DIR/." "$CORE_TARGET/"
cp -a "$SOURCE_DIR/." "$STANDALONE_TARGET/"

run_chroot "$ROOTFS_DIR" /bin/sh -c '
set -eu
cd /tmp/a20-build/flycast-libretro
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release \
    -DUSE_GLES=ON -DUSE_GLES2=OFF -DUSE_OPENGL=ON -DUSE_VULKAN=OFF \
    -DUSE_DISCORD=OFF -DUSE_BREAKPAD=OFF -DLIBRETRO=ON
cmake --build build -j"$(nproc)" --target flycast_libretro

cd /tmp/a20-build/flycast-standalone
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release \
    -DUSE_GLES=ON -DUSE_GLES2=OFF -DUSE_OPENGL=ON -DUSE_VULKAN=OFF \
    -DUSE_DISCORD=OFF -DUSE_BREAKPAD=OFF -DLIBRETRO=OFF
cmake --build build -j"$(nproc)" --target flycast
'

install -m 0755 "$CORE_TARGET/build/flycast_libretro.so" \
    "$CORE_OUT/flycast_libretro.so"
install -m 0755 "$STANDALONE_TARGET/build/flycast" \
    "$STANDALONE_OUT/flycast"
log "built Flycast libretro core and standalone"
