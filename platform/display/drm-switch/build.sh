#!/bin/sh
set -eu

SRC_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
OUT_DIR=${OUT_DIR:-"$PWD/out/drm-switch"}
CC=${CC:-cc}
CFLAGS=${CFLAGS:--O2 -Wall}

mkdir -p "$OUT_DIR"
"$CC" $CFLAGS -static -I"$SRC_DIR" -D__user= \
    -o "$OUT_DIR/a20-drm-switch" "$SRC_DIR/drm-switch.c"
