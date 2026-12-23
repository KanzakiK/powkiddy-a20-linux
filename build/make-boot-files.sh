#!/bin/sh
set -eu

REPO_ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
OUT_DIR=${1:?usage: make-boot-files.sh OUT_DIR ROOT_UUID}
ROOT_UUID=${2:?usage: make-boot-files.sh OUT_DIR ROOT_UUID}
BOOT_EPOCH=${BOOT_EPOCH:-1797758045}

mkdir -p "$OUT_DIR"

sed "s/@ROOT_UUID@/$ROOT_UUID/g" \
    "$REPO_ROOT/configs/boot/uEnv.txt.in" > "$OUT_DIR/uEnv.txt"

SOURCE_DATE_EPOCH="$BOOT_EPOCH" mkimage \
    -A arm -O linux -T script -C none \
    -d "$REPO_ROOT/configs/boot/boot.cmd" \
    "$OUT_DIR/boot.scr"
