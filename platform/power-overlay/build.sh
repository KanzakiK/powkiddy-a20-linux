#!/bin/sh
set -eu

SRC_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
OUT_DIR=${OUT_DIR:-"$PWD/out/power-overlay"}
CC=${CC:-cc}
PKG_CONFIG=${PKG_CONFIG:-pkg-config}
CFLAGS=${CFLAGS:--O2 -Wall -Wextra -Werror}
PROTOCOL=/usr/share/wayland-protocols/stable/xdg-shell/xdg-shell.xml

mkdir -p "$OUT_DIR"
wayland-scanner client-header "$PROTOCOL" "$OUT_DIR/xdg-shell-client-protocol.h"
wayland-scanner private-code "$PROTOCOL" "$OUT_DIR/xdg-shell-protocol.c"

"$CC" $CFLAGS \
    -I"$OUT_DIR" \
    -o "$OUT_DIR/a20-power-overlay" \
    "$SRC_DIR/a20-power-overlay.c" \
    "$OUT_DIR/xdg-shell-protocol.c" \
    $("$PKG_CONFIG" --cflags --libs wayland-client)
