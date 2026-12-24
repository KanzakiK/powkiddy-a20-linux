#!/bin/sh
set -eu

ROOTFS_DIR=${1:?usage: verify-runtime-deps.sh ROOTFS_DIR}

[ -d "$ROOTFS_DIR" ] || {
    printf 'missing rootfs: %s\n' "$ROOTFS_DIR" >&2
    exit 1
}

ROOTFS_DIR=$(CDPATH= cd -- "$ROOTFS_DIR" && pwd)
failed=0
file_list=$(mktemp)
trap 'rm -f -- "$file_list"' EXIT

check_elf() {
    file=$1
    rel=${file#"$ROOTFS_DIR"}
    output=$(chroot "$ROOTFS_DIR" ldd "$rel" 2>&1 || true)
    missing=$(printf '%s\n' "$output" | grep 'not found' || true)
    if [ -n "$missing" ]; then
        printf 'missing shared library for %s:\n%s\n' "$rel" "$missing" >&2
        failed=1
    fi
}

for base in \
    "$ROOTFS_DIR/opt/a20" \
    "$ROOTFS_DIR/opt/wiliwili-sdl2" \
    "$ROOTFS_DIR/usr/local/bin" \
    "$ROOTFS_DIR/usr/local/sbin" \
    "$ROOTFS_DIR/usr/lib/lordos/bin"
do
    [ -d "$base" ] || continue
    find "$base" -type f -print >> "$file_list"
done

while IFS= read -r file; do
    magic=$(od -An -tx1 -N4 "$file" | tr -d ' \n')
    [ "$magic" = "7f454c46" ] || continue
    check_elf "$file"
done < "$file_list"

[ "$failed" -eq 0 ] || exit 1
printf 'runtime shared-library verification passed: %s\n' "$ROOTFS_DIR"
