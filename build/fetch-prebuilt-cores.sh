#!/bin/sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
. "$SCRIPT_DIR/lib/common.sh"

LOCK="$REPO_ROOT/manifests/prebuilt-libretro-cores.tsv"
CACHE_DIR=${A20_CORE_CACHE_DIR:-"$BUILD_ROOT/downloads/cores"}
SEED_DIR=${A20_CORE_SEED_DIR:-"$REPO_ROOT/dtb-work/es-cores-aarch64"}
OUT_DIR="$ARTIFACT_ROOT/opt/a20/emulation/cores"
TMP_DIR="$BUILD_ROOT/tmp"

mkdir -p "$CACHE_DIR" "$OUT_DIR" "$TMP_DIR"

while IFS="$(printf '\t')" read -r core archive url archive_sha binary_sha version; do
    case "$core" in
        ''|\#*) continue ;;
    esac
    [ -n "$archive" ] && [ -n "$url" ] && [ -n "$archive_sha" ] &&
        [ -n "$binary_sha" ] || die "malformed prebuilt core lock row: $core"

    archive_path="$CACHE_DIR/$archive"
    if [ ! -f "$archive_path" ] && [ -f "$SEED_DIR/$archive" ]; then
        log "seeding $archive from $SEED_DIR"
        cp -- "$SEED_DIR/$archive" "$archive_path"
    fi
    if [ ! -f "$archive_path" ]; then
        log "downloading $archive"
        tmp_download="$archive_path.download"
        rm -f -- "$tmp_download"
        curl -fL --retry 3 --connect-timeout 20 -o "$tmp_download" "$url"
        mv -- "$tmp_download" "$archive_path"
    fi

    assert_sha256 "$archive_path" "$archive_sha"
    core_tmp="$TMP_DIR/$core.tmp"
    rm -f -- "$core_tmp"
    unzip -p "$archive_path" "$core" > "$core_tmp"
    [ -s "$core_tmp" ] || die "archive $archive has no member $core"
    actual=$(sha256 "$core_tmp")
    [ "$actual" = "$binary_sha" ] ||
        die "SHA-256 mismatch for $core: got $actual, expected $binary_sha"
    install -m 0755 "$core_tmp" "$OUT_DIR/$core"
    rm -f -- "$core_tmp"
    log "staged prebuilt core $core ($version)"
done < "$LOCK"

log "prebuilt libretro cores staged"
