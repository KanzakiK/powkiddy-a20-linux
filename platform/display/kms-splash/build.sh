#!/bin/sh
set -eu

SRC_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
OUT_DIR=${OUT_DIR:-"$PWD/out/kms-splash"}
CC=${CC:-cc}
PKG_CONFIG=${PKG_CONFIG:-pkg-config}
CFLAGS=${CFLAGS:--O2 -Wall -Wextra -Werror}

mkdir -p "$OUT_DIR"
"$CC" $CFLAGS \
    -o "$OUT_DIR/a20-kms-splash" \
    "$SRC_DIR/a20-kms-splash.c" \
    $("$PKG_CONFIG" --cflags --libs libdrm) -lm
