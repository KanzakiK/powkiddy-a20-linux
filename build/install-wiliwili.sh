#!/bin/sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
. "$SCRIPT_DIR/lib/common.sh"

[ "$(id -u)" -eq 0 ] || die "install-wiliwili.sh must run as root in WSL"

ROOTFS_DIR="$BUILD_ROOT/rootfs"
BOARD_BINARY_SHA256=0633ab5dea46e838f563b8f7078fff4d76dfc1a61ae0af353579a532372cfc73
BOARD_RESOURCES_SHA256=6ccc6b9dedd2382b034f5889ccae2d0bd63ff081c42296472bf2d6e24af3b81c

if [ -n "${A20_WILIWILI_STAGE_DIR:-}" ]; then
    STAGE_DIR=$A20_WILIWILI_STAGE_DIR
elif [ -f "$ARTIFACT_ROOT/wiliwili/wiliwili" ] &&
     [ -f "$ARTIFACT_ROOT/wiliwili/resources.tgz" ]; then
    STAGE_DIR="$ARTIFACT_ROOT/wiliwili"
else
    STAGE_DIR="$REPO_ROOT/dtb-work/wili/native-sdl2"
fi

[ -d "$ROOTFS_DIR" ] || die "run build/build-rootfs.sh first"
[ -f "$STAGE_DIR/wiliwili" ] || die "missing Wiliwili binary: $STAGE_DIR/wiliwili"
[ -f "$STAGE_DIR/resources.tgz" ] || die "missing Wiliwili resources: $STAGE_DIR/resources.tgz"

binary_sha=$(sha256 "$STAGE_DIR/wiliwili")
if [ "$binary_sha" = "$BOARD_BINARY_SHA256" ]; then
    assert_sha256 "$STAGE_DIR/resources.tgz" "$BOARD_RESOURCES_SHA256"
    log "using verified board-matching Wiliwili stage"
elif [ -f "$STAGE_DIR/.rebuilt" ]; then
    readelf -h "$STAGE_DIR/wiliwili" | grep -q 'Machine:.*AArch64' ||
        die "rebuilt Wiliwili is not an AArch64 ELF"
    log "using rebuilt Wiliwili artifact sha256=$binary_sha"
else
    die "Wiliwili stage is neither board-matching nor a marked clean rebuild"
fi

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
