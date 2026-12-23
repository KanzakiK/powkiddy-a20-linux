#!/bin/sh
set -eu

ROOTFS_DIR=${1:?usage: verify-wiliwili.sh ROOTFS_DIR}

[ -d "$ROOTFS_DIR" ] || {
    printf 'missing rootfs: %s\n' "$ROOTFS_DIR" >&2
    exit 1
}

binary="$ROOTFS_DIR/opt/wiliwili-sdl2/wiliwili"
[ -x "$binary" ] || {
    printf 'missing executable: %s\n' "$binary" >&2
    exit 1
}

actual=$(sha256sum "$binary" | awk '{print $1}')
expected=0633ab5dea46e838f563b8f7078fff4d76dfc1a61ae0af353579a532372cfc73
if [ "$actual" != "$expected" ]; then
    if [ "${A20_REQUIRE_WILIWILI_BOARD_HASH:-0}" = "1" ]; then
        printf 'Wiliwili hash mismatch: got %s expected %s\n' \
            "$actual" "$expected" >&2
        exit 1
    fi
    readelf -h "$binary" | grep -q 'Machine:.*AArch64' || {
        printf 'Wiliwili is neither board-match nor AArch64 ELF: %s\n' \
            "$actual" >&2
        exit 1
    }
fi

for path in \
    /opt/wiliwili-sdl2/resources/icon/logo.png \
    /home/lordos/.config/wiliwili/mpv.conf \
    /home/lordos/.config/wiliwili/gamecontrollerdb.txt \
    /home/lordos/.config/wiliwili/wiliwili_config.json \
    /home/lordos/.local/share/applications/wiliwili.desktop \
    /home/lordos/Desktop/wiliwili.desktop
do
    [ -f "$ROOTFS_DIR$path" ] || {
        printf 'missing Wiliwili file: %s\n' "$path" >&2
        exit 1
    }
done

python3 -m json.tool \
    "$ROOTFS_DIR/home/lordos/.config/wiliwili/wiliwili_config.json" >/dev/null

if grep -qE 'SESSDATA|cookie|refreshToken' \
    "$ROOTFS_DIR/home/lordos/.config/wiliwili/wiliwili_config.json"; then
    printf 'personal Wiliwili credentials leaked into rootfs template\n' >&2
    exit 1
fi

printf 'Wiliwili runtime verification passed: %s\n' "$ROOTFS_DIR"
