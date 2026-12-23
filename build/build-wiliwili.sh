#!/bin/sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
. "$SCRIPT_DIR/lib/common.sh"

[ "$(id -u)" -eq 0 ] || die "build-wiliwili.sh must run as root in WSL"

ROOTFS_DIR="$BUILD_ROOT/rootfs"
SOURCE_DIR="$BUILD_ROOT/src/wiliwili"
BUILD_DIR="$BUILD_ROOT/build/wiliwili"
TOOLCHAIN_FILE="$BUILD_ROOT/build/wiliwili-toolchain.cmake"
OUT_DIR="$ARTIFACT_ROOT/wiliwili"

[ -d "$ROOTFS_DIR" ] || die "run build/build-rootfs.sh first"

log "installing Wiliwili cross-build dependencies into builder rootfs"
run_chroot "$ROOTFS_DIR" apt-get update
run_chroot "$ROOTFS_DIR" apt-get install -y --no-install-recommends \
    libmpv-dev libsdl2-dev

prepare_component_source wiliwili "$SOURCE_DIR"
rm -rf -- "$BUILD_DIR"
mkdir -p "$BUILD_DIR" "$OUT_DIR"

cat > "$TOOLCHAIN_FILE" <<EOF
set(CMAKE_SYSTEM_NAME Linux)
set(CMAKE_SYSTEM_PROCESSOR aarch64)
set(CMAKE_SYSROOT $ROOTFS_DIR)
set(CMAKE_C_COMPILER aarch64-linux-gnu-gcc)
set(CMAKE_CXX_COMPILER aarch64-linux-gnu-g++)
set(CMAKE_FIND_ROOT_PATH $ROOTFS_DIR)
set(CMAKE_FIND_ROOT_PATH_MODE_PROGRAM NEVER)
set(CMAKE_FIND_ROOT_PATH_MODE_LIBRARY ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_INCLUDE ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_PACKAGE ONLY)
EOF

export PKG_CONFIG_SYSROOT_DIR="$ROOTFS_DIR"
export PKG_CONFIG_LIBDIR="$ROOTFS_DIR/usr/lib/aarch64-linux-gnu/pkgconfig:$ROOTFS_DIR/usr/share/pkgconfig"
unset PKG_CONFIG_PATH || true

log "configuring Wiliwili v1.6.0 SDL2/GLES3 cross build"
cmake -S "$SOURCE_DIR" -B "$BUILD_DIR" -GNinja \
    -DPLATFORM_DESKTOP=ON \
    -DCMAKE_BUILD_TYPE=Release \
    "-DCMAKE_TOOLCHAIN_FILE=$TOOLCHAIN_FILE" \
    -DUSE_SDL2=ON \
    -DUSE_SYSTEM_SDL2=ON \
    -DUSE_GLFW=OFF \
    -DUSE_GLES3=ON \
    -DCURL_CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt \
    "-DCMAKE_EXE_LINKER_FLAGS=-L$ROOTFS_DIR/usr/lib/aarch64-linux-gnu -Wl,--allow-shlib-undefined -Wl,--undefined-version" \
    "-DCMAKE_SHARED_LINKER_FLAGS=-L$ROOTFS_DIR/usr/lib/aarch64-linux-gnu -Wl,--allow-shlib-undefined -Wl,--undefined-version"

log "building Wiliwili"
cmake --build "$BUILD_DIR" -j"$(nproc)"

[ -x "$BUILD_DIR/wiliwili" ] || die "Wiliwili build did not produce a binary"
[ -d "$BUILD_DIR/resources" ] || die "Wiliwili build did not produce resources"
readelf -h "$BUILD_DIR/wiliwili" | grep -q 'Machine:.*AArch64' ||
    die "Wiliwili output is not an AArch64 ELF"

install -m 0755 "$BUILD_DIR/wiliwili" "$OUT_DIR/wiliwili"
tar --sort=name --mtime='UTC 2026-12-18' --owner=0 --group=0 \
    --numeric-owner -C "$BUILD_DIR" -cf - resources |
    gzip -n > "$OUT_DIR/resources.tgz"
: > "$OUT_DIR/.rebuilt"

log "built Wiliwili $OUT_DIR/wiliwili sha256=$(sha256 "$OUT_DIR/wiliwili")"
