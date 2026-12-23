#!/bin/sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
. "$SCRIPT_DIR/lib/common.sh"

[ "$(id -u)" -eq 0 ] || die "build-ppsspp.sh must run as root"

ROOTFS_DIR="$BUILD_ROOT/rootfs"
SOURCE_DIR="$BUILD_ROOT/src/ppsspp"
CORE_TARGET="$ROOTFS_DIR/tmp/a20-build/ppsspp-libretro"
STANDALONE_TARGET="$ROOTFS_DIR/tmp/a20-build/ppsspp-standalone"
CORE_OUT="$ARTIFACT_ROOT/opt/a20/emulation/cores"
STANDALONE_OUT="$ARTIFACT_ROOT/opt/a20/emulation/standalone/ppsspp"

[ -x "$ROOTFS_DIR/usr/bin/cmake" ] || die "rootfs is not built"

run_chroot "$ROOTFS_DIR" apt-get update
run_chroot "$ROOTFS_DIR" apt-get install -y --no-install-recommends \
    libsdl2-dev libegl-dev libgles-dev libavcodec-dev libavformat-dev \
    libavutil-dev libswscale-dev libswresample-dev libavfilter-dev \
    libavdevice-dev libpng-dev libzstd-dev libfreetype-dev \
    libfontconfig-dev libwayland-dev libx11-dev

prepare_component_source ppsspp "$SOURCE_DIR"
for dir in "$CORE_TARGET" "$STANDALONE_TARGET"; do
    case "$dir" in
        "$ROOTFS_DIR"/tmp/a20-build/*) rm -rf -- "$dir" ;;
        *) die "unsafe chroot build target: $dir" ;;
    esac
done
mkdir -p "$CORE_TARGET" "$STANDALONE_TARGET" "$CORE_OUT" "$STANDALONE_OUT"
cp -a "$SOURCE_DIR/." "$CORE_TARGET/"
cp -a "$SOURCE_DIR/." "$STANDALONE_TARGET/"
mkdir -p "$CORE_TARGET/.git" "$STANDALONE_TARGET/.git"
GIT_VERSION=$(expected_commit ppsspp | cut -c1-7)
cat > "$ROOTFS_DIR/tmp/a20-build/git" <<EOF
#!/bin/sh
if [ "\$1" = "--version" ]; then
    printf '%s\\n' "git version 2.47.3"
else
    printf '%s\\n' "$GIT_VERSION"
fi
EOF
chmod 0755 "$ROOTFS_DIR/tmp/a20-build/git"

run_chroot "$ROOTFS_DIR" /bin/sh -c '
set -eu
export PATH=/tmp/a20-build:$PATH
cd /tmp/a20-build/ppsspp-libretro
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release \
    -DGIT_EXECUTABLE=/tmp/a20-build/git \
    -DUSING_GLES2=ON -DUSING_EGL=OFF -DUSING_FBDEV=ON -DVULKAN=OFF \
    -DUSE_FFMPEG=ON -DUSE_SYSTEM_FFMPEG=ON -DUSE_SYSTEM_LIBPNG=ON \
    -DUSE_SYSTEM_ZSTD=ON -DUSE_SYSTEM_LIBSDL2=ON -DUSE_SYSTEM_FREETYPE=ON \
    -DUSE_DISCORD=OFF -DUSE_WAYLAND_WSI=ON -DUSE_MINIUPNPC=OFF \
    -DLIBRETRO=ON -DHEADLESS=OFF -DUNITTEST=OFF
cmake --build build -j"$(nproc)" --target ppsspp_libretro

cd /tmp/a20-build/ppsspp-standalone
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release \
    -DGIT_EXECUTABLE=/tmp/a20-build/git \
    -DUSING_GLES2=ON -DUSING_EGL=OFF -DUSING_FBDEV=ON -DVULKAN=OFF \
    -DUSE_FFMPEG=ON -DUSE_SYSTEM_FFMPEG=ON -DUSE_SYSTEM_LIBPNG=ON \
    -DUSE_SYSTEM_ZSTD=ON -DUSE_SYSTEM_LIBSDL2=ON -DUSE_SYSTEM_FREETYPE=ON \
    -DUSE_DISCORD=OFF -DUSE_WAYLAND_WSI=ON -DUSE_MINIUPNPC=ON \
    -DLIBRETRO=OFF -DHEADLESS=OFF -DUNITTEST=OFF
cmake --build build -j"$(nproc)" --target PPSSPPSDL
'

install -m 0755 "$CORE_TARGET/build/lib/ppsspp_libretro.so" \
    "$CORE_OUT/ppsspp_libretro.so"
install -m 0755 "$STANDALONE_TARGET/build/PPSSPPSDL" \
    "$STANDALONE_OUT/PPSSPPSDL"
cp -a "$SOURCE_DIR/assets" "$STANDALONE_OUT/"
rm -rf -- \
    "$STANDALONE_OUT/assets/compatvr.ini" \
    "$STANDALONE_OUT/assets/debugger" \
    "$STANDALONE_OUT/assets/knownfuncs.ini" \
    "$STANDALONE_OUT/assets/mime" \
    "$STANDALONE_OUT/assets/redump.csv" \
    "$STANDALONE_OUT/assets/ui_images/svg_sources.txt"
log "built PPSSPP libretro core and standalone"
