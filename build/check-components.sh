#!/bin/sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
. "$SCRIPT_DIR/lib/common.sh"

while IFS="$(printf '\t')" read -r component expected; do
    case "$component" in
        ''|\#*) continue ;;
    esac
    verify_component "$component"
    repo="$REPO_ROOT/components/$component"
    series="$REPO_ROOT/patches/$component/series"
    if [ -f "$series" ]; then
        patch_args=""
        while IFS= read -r patch_name; do
            case "$patch_name" in
                ''|\#*) continue ;;
            esac
            patch_args="$patch_args $REPO_ROOT/patches/$component/$patch_name"
        done < "$series"
        # shellcheck disable=SC2086
        git -C "$repo" apply --cached --check $patch_args
    fi
    log "checked $component ($expected)"
done < "$UPSTREAM_LOCK"

log "all pinned components and patch series apply cleanly"
