#!/bin/sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
. "$SCRIPT_DIR/lib/common.sh"

[ "$(id -u)" -eq 0 ] || die "build-all.sh must run as root in WSL"

export A20_BUILD_ROOT=${A20_BUILD_ROOT:-"$HOME/.cache/a20-build"}
export A20_ARTIFACT_ROOT=${A20_ARTIFACT_ROOT:-"$REPO_ROOT/out"}
ROOTFS_DIR="$A20_BUILD_ROOT/rootfs"
PRISTINE_ROOTFS="$A20_BUILD_ROOT/rootfs-pristine"

"$SCRIPT_DIR/check-components.sh"
"$SCRIPT_DIR/build-uboot.sh"
"$SCRIPT_DIR/build-linux.sh"
"$SCRIPT_DIR/build-kernel-modules.sh"
"$SCRIPT_DIR/build-platform-binaries.sh"

if [ "${A20_SKIP_ROOTFS:-0}" != "1" ]; then
    "$SCRIPT_DIR/build-rootfs.sh"
    rm -rf -- "$PRISTINE_ROOTFS"
    mv -- "$ROOTFS_DIR" "$PRISTINE_ROOTFS"
    cp -a --reflink=auto "$PRISTINE_ROOTFS" "$ROOTFS_DIR"
fi

"$SCRIPT_DIR/build-lordos.sh"
"$SCRIPT_DIR/build-cage.sh"
"$SCRIPT_DIR/build-retroarch.sh"
"$SCRIPT_DIR/build-es-de.sh"
"$SCRIPT_DIR/build-flycast.sh"
"$SCRIPT_DIR/build-mupen64plus-next.sh"
"$SCRIPT_DIR/build-ppsspp.sh"
"$SCRIPT_DIR/build-wiliwili.sh"
"$SCRIPT_DIR/fetch-prebuilt-cores.sh"

if [ "${A20_SKIP_ROOTFS:-0}" != "1" ]; then
    rm -rf -- "$ROOTFS_DIR"
    mv -- "$PRISTINE_ROOTFS" "$ROOTFS_DIR"
fi

"$SCRIPT_DIR/make-sdcard-image.sh"

log "complete: $(ls -1t "$ARTIFACT_ROOT"/a20-*.img | head -n 1)"
