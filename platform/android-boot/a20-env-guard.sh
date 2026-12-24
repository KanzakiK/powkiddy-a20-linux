#!/system/bin/sh

DEV="${A20_ENV_GUARD_DEV:-/dev/block/env}"
IMAGE="${A20_ENV_GUARD_IMAGE:-/vendor/etc/a20-env-guard/env-chain-64k.bin}"
EXPECTED_MD5="${A20_ENV_GUARD_EXPECTED_MD5:-}"
STATE_DIR="${A20_ENV_GUARD_STATE:-/data/adb/a20-env-guard}"
LOG="$STATE_DIR/guard.log"
CHAIN_FLAG_CMD="mmc read 0x3000000 0x26c000 1"
CHAIN_MAINLINE_CMD="mmc read 0x1000000 0x26a080 0x68f; go 0x1000000"
ENV_SIZE=65536

mkdir -p "$STATE_DIR" 2>/dev/null
chmod 700 "$STATE_DIR" 2>/dev/null

log() {
    echo "$(date '+%Y-%m-%d %H:%M:%S') $*" >> "$LOG"
}

file_md5() {
    dd if="$1" bs=512 count=128 2>/dev/null | md5sum | cut -d' ' -f1
}

file_size() {
    wc -c < "$1" 2>/dev/null | tr -d ' '
}

env_payload() {
    # U-Boot env starts with a 4-byte CRC32 before the NUL-separated entries.
    dd if="$1" bs=512 count=128 2>/dev/null | tail -c +5
}

env_bootcmd() {
    env_payload "$1" |
        tr '\000' '\n' |
        grep '^bootcmd=' |
        head -n 1
}

has_chain_bootcmd() {
    bootcmd="$(env_bootcmd "$1")"
    case "$bootcmd" in
        *"$CHAIN_FLAG_CMD"*"$CHAIN_MAINLINE_CMD"*) return 0 ;;
        *) return 1 ;;
    esac
}

restore_env() {
    reason="$1"
    before="$(file_md5 "$DEV")"
    if has_chain_bootcmd "$DEV"; then
        [ "$reason" = "startup" ] && log "OK chain_bootcmd_present md5=$before"
        return 0
    fi

    image_md5="$(file_md5 "$IMAGE" 2>/dev/null || true)"
    image_size="$(file_size "$IMAGE" 2>/dev/null || true)"
    if [ ! -f "$IMAGE" ] ||
        [ "$image_size" != "$ENV_SIZE" ] ||
        ! has_chain_bootcmd "$IMAGE"; then
        log "ERROR missing_or_bad_image reason=$reason before=$before"
        return 1
    fi
    if [ -n "$EXPECTED_MD5" ] && [ "$image_md5" != "$EXPECTED_MD5" ]; then
        log "ERROR image_md5_mismatch reason=$reason image=$image_md5"
        return 1
    fi

    log "RESTORE reason=$reason before=$before"
    dd if="$IMAGE" of="$DEV" bs=4096 count=16 2>/dev/null
    sync
    sleep 1
    after="$(file_md5 "$DEV")"
    if has_chain_bootcmd "$DEV"; then
        log "RESTORE_OK after=$after"
        return 0
    fi

    log "ERROR readback=$after"
    return 1
}

mode="${1:---watch}"
restore_env startup || true

if [ "$mode" = "--once" ]; then
    exit 0
fi

waited=0
while [ "$(getprop sys.boot_completed)" != "1" ] && [ "$waited" -lt 120 ]; do
    sleep 1
    waited=$((waited + 1))
done
restore_env boot_completed || true

while :; do
    sleep 60
    restore_env watch || true
done
