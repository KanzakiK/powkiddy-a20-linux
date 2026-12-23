#!/bin/sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
. "$SCRIPT_DIR/lib/common.sh"

[ "$(id -u)" -eq 0 ] || die "build-lordos.sh must run as root"

ROOTFS_DIR="$BUILD_ROOT/rootfs"
SOURCE_DIR="$BUILD_ROOT/src/lordos"
TARGET_DIR="$ROOTFS_DIR/tmp/a20-build/lordos"
OUT_DIR="$ARTIFACT_ROOT/usr/lib/lordos/bin"

[ -x "$ROOTFS_DIR/usr/bin/make" ] || die "rootfs is not built"
prepare_component_source lordos "$SOURCE_DIR"

case "$TARGET_DIR" in
    "$ROOTFS_DIR"/tmp/a20-build/*) rm -rf -- "$TARGET_DIR" ;;
    *) die "unsafe chroot build target: $TARGET_DIR" ;;
esac
mkdir -p "$TARGET_DIR" "$OUT_DIR" "$ARTIFACT_ROOT/etc"
cp -a "$SOURCE_DIR/." "$TARGET_DIR/"

chroot "$ROOTFS_DIR" /bin/sh -c '
set -eu
cd /tmp/a20-build/lordos
make -C server -j"$(nproc)" RELEASE=1 SESSIOND=0 GPU=1 build/lord-server
'

install -m 0755 "$TARGET_DIR/server/build/lord-server" \
    "$OUT_DIR/lord-server"
install -m 0644 "$SOURCE_DIR/tools/iso/rootfs/etc/systemd/system/lordos.service" \
    "$ARTIFACT_ROOT/etc/lordos.service"
log "built LordOS lord-server"
