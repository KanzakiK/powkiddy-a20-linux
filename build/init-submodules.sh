#!/bin/sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
REPO_ROOT=$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd)

git -C "$REPO_ROOT" submodule update --init --depth 1
git -C "$REPO_ROOT/components/flycast" \
    submodule update --init --recursive --depth 1
git -C "$REPO_ROOT/components/wiliwili" \
    submodule update --init --recursive --depth 1

# PPSSPP's ffmpeg/macOS/iOSAndroid-only test submodules are not needed with
# system FFmpeg and the Linux GLES target. Fetch only the build dependencies.
for path in \
    assets/debugger \
    ext/SPIRV-Cross \
    ext/aemu_postoffice \
    ext/armips \
    ext/cpu_features \
    ext/glslang \
    ext/libchdr \
    ext/lua \
    ext/miniupnp \
    ext/naett \
    ext/nanosvg \
    ext/rapidjson \
    ext/rcheevos \
    ext/zstd \
    libretro/libretro-common
do
    git -C "$REPO_ROOT/components/ppsspp" \
        submodule update --init --recursive --depth 1 -- "$path"
done
