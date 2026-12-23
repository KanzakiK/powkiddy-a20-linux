#!/bin/sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
. "$SCRIPT_DIR/lib/common.sh"

[ "$(id -u)" -eq 0 ] || die "install-wiliwili.sh must run as root in WSL"

ROOTFS_DIR="$BUILD_ROOT/rootfs"
STAGE_DIR=${A20_WILIWILI_STAGE_DIR:-"$REPO_ROOT/dtb-work/wili/native-sdl2"}
BINARY_SHA256=0633ab5dea46e838f563b8f7078fff4d76dfc1a61ae0af353579a532372cfc73
RESOURCES_SHA256=6ccc6b9dedd2382b034f5889ccae2d0bd63ff081c42296472bf2d6e24af3b81c

[ -d "$ROOTFS_DIR" ] || die "run build/build-rootfs.sh first"
[ -f "$STAGE_DIR/wiliwili" ] || die "missing Wiliwili binary: $STAGE_DIR/wiliwili"
[ -f "$STAGE_DIR/resources.tgz" ] || die "missing Wiliwili resources: $STAGE_DIR/resources.tgz"

assert_sha256 "$STAGE_DIR/wiliwili" "$BINARY_SHA256"
assert_sha256 "$STAGE_DIR/resources.tgz" "$RESOURCES_SHA256"

DEST="$ROOTFS_DIR/opt/wiliwili-sdl2"
case "$DEST" in
    "$ROOTFS_DIR"/opt/wiliwili-sdl2) ;;
    *) die "unsafe Wiliwili destination: $DEST" ;;
esac

rm -rf -- "$DEST"
mkdir -p "$DEST"
install -m 0755 "$STAGE_DIR/wiliwili" "$DEST/wiliwili"
tar -xzf "$STAGE_DIR/resources.tgz" -C "$DEST"
[ -f "$DEST/resources/icon/logo.png" ] ||
    die "Wiliwili resources did not install the application icon"
chown -R root:root "$DEST"
chmod -R u=rwX,go=rX "$DEST"

log "installed Wiliwili SDL2 runtime at $DEST"
