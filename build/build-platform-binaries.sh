#!/bin/sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
. "$SCRIPT_DIR/lib/common.sh"

mkdir -p "$ARTIFACT_ROOT/usr/local/sbin" "$ARTIFACT_ROOT/usr/local/bin"

OUT_DIR="$ARTIFACT_ROOT/usr/local/sbin" \
CC=aarch64-linux-gnu-gcc \
    "$REPO_ROOT/platform/display/drm-switch/build.sh"

OUT_DIR="$ARTIFACT_ROOT/usr/local/sbin" \
CC=aarch64-linux-gnu-gcc \
PKG_CONFIG=aarch64-linux-gnu-pkg-config \
    "$REPO_ROOT/platform/display/kms-splash/build.sh"

OUT_DIR="$ARTIFACT_ROOT/usr/local/bin" \
CC=aarch64-linux-gnu-gcc \
PKG_CONFIG=aarch64-linux-gnu-pkg-config \
    "$REPO_ROOT/platform/power-overlay/build.sh"

log "built A20 display and power-overlay binaries"
