#!/bin/sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
. "$SCRIPT_DIR/lib/common.sh"

[ "$(id -u)" -eq 0 ] || die "build-rootfs.sh must run as root in WSL (use sudo -E)"

ROOTFS_DIR="$BUILD_ROOT/rootfs"
[ -f "$REPO_ROOT/configs/rootfs/packages.list" ] || die "missing rootfs package list"

case "$ROOTFS_DIR" in
    "$BUILD_ROOT"/rootfs) rm -rf -- "$ROOTFS_DIR" ;;
    *) die "unsafe rootfs target: $ROOTFS_DIR" ;;
esac

CUSTOMIZE_CMD="$SCRIPT_DIR/rootfs-customize.sh \"\$1\" \"$REPO_ROOT\""

log "creating minimal arm64 Debian Trixie rootfs"
mmdebstrap \
    --arch=arm64 \
    --variant=apt \
    --mode=root \
    --components='main contrib non-free non-free-firmware' \
    --include='debian-archive-keyring ca-certificates' \
    --aptopt='Apt::Install-Recommends "false"' \
    --customize-hook="$CUSTOMIZE_CMD" \
    trixie "$ROOTFS_DIR" \
    http://deb.debian.org/debian

log "rootfs prepared at $ROOTFS_DIR"
