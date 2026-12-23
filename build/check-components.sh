#!/bin/sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
. "$SCRIPT_DIR/lib/common.sh"

while IFS="$(printf '\t')" read -r component expected; do
    case "$component" in
        ''|\#*) continue ;;
    esac
    verify_component "$component"
    log "checked $component ($expected)"
done < "$UPSTREAM_LOCK"

log "all pinned component commits verified"
