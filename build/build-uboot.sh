#!/bin/sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
. "$SCRIPT_DIR/lib/common.sh"

SOURCE_DIR="$BUILD_ROOT/src/u-boot"
OUT_DIR="$ARTIFACT_ROOT/u-boot"
UBOOT_EPOCH=${A20_UBOOT_EPOCH:-1797942074}
UBOOT_PADDED_SIZE=859648
BOARD_PADDED_MD5=38760a3e54f607f901e09f5778a033d3
EXPECTED_REPRO_MD5=bf5ea5cf9743e41f35154f88aa909623

prepare_component_source u-boot "$SOURCE_DIR"
mkdir -p "$OUT_DIR"

log "building U-Boot v2021.07 + A20 v13 patch"
(
    cd "$SOURCE_DIR"
    make a20menu_defconfig
    SOURCE_DATE_EPOCH="$UBOOT_EPOCH" make -j"$(nproc)" \
        CROSS_COMPILE=aarch64-linux-gnu-
)

cp "$SOURCE_DIR/u-boot.bin" "$OUT_DIR/u-boot.bin"
cp "$SOURCE_DIR/u-boot.bin" "$OUT_DIR/uboot-v13-padded.bin"
truncate -s "$UBOOT_PADDED_SIZE" "$OUT_DIR/uboot-v13-padded.bin"

actual_md5=$(md5sum "$OUT_DIR/uboot-v13-padded.bin" | awk '{ print $1 }')
[ "$actual_md5" = "$EXPECTED_REPRO_MD5" ] ||
    die "U-Boot reproducible MD5 mismatch: got $actual_md5, expected $EXPECTED_REPRO_MD5"

log "U-Boot reproducible clean build: MD5 $actual_md5 (board historical build: $BOARD_PADDED_MD5)"
log "U-Boot padded SHA-256: $(sha256 "$OUT_DIR/uboot-v13-padded.bin")"
