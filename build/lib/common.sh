#!/bin/sh
set -eu

[ -n "${SCRIPT_DIR:-}" ] || {
    printf '[A20] ERROR: entry script must set SCRIPT_DIR before sourcing common.sh\n' >&2
    exit 1
}
REPO_ROOT=$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd)
BUILD_ROOT=${A20_BUILD_ROOT:-"$HOME/.cache/a20-build"}
ARTIFACT_ROOT=${A20_ARTIFACT_ROOT:-"$REPO_ROOT/out"}
UPSTREAM_LOCK="$REPO_ROOT/manifests/upstream-lock.tsv"

mkdir -p "$BUILD_ROOT/src" "$BUILD_ROOT/build" "$ARTIFACT_ROOT"

log() {
    printf '[A20] %s\n' "$*" >&2
}

die() {
    printf '[A20] ERROR: %s\n' "$*" >&2
    exit 1
}

expected_commit() {
    component=$1
    commit=$(awk -v id="$component" '$1 == id { print $2; exit }' "$UPSTREAM_LOCK")
    [ -n "$commit" ] || die "no upstream lock for $component"
    printf '%s\n' "$commit"
}

verify_component() {
    component=$1
    expected=$(expected_commit "$component")
    repo="$REPO_ROOT/components/$component"
    [ -d "$repo/.git" ] || [ -f "$repo/.git" ] || die "missing submodule: $component"
    actual=$(git -C "$repo" rev-parse HEAD)
    [ "$actual" = "$expected" ] ||
        die "$component is at $actual, expected $expected"

    if [ "${A20_CHECK_SUBMODULE_CLEAN:-0}" = "1" ] && [ "$component" != "linux" ]; then
        git -C "$repo" -c core.filemode=false diff --quiet \
            --ignore-submodules=all --ignore-cr-at-eol ||
            die "$component working tree is dirty"
    fi
}

materialize_component() {
    component=$1
    destination=$2
    repo="$REPO_ROOT/components/$component"

    case "$destination" in
        "$BUILD_ROOT"/src/*) ;;
        *) die "refusing to replace destination outside build cache: $destination" ;;
    esac

    materialize_repo_tree "$repo" "$destination"
}

# git archive omits gitlink contents. Overlay every initialized nested
# submodule at its recorded HEAD so upstream dependencies remain inside the
# pinned parent commit without copying Git metadata.
materialize_repo_tree() {
    rm -rf -- "$2"
    mkdir -p "$2"
    git -C "$1" archive HEAD | tar -x -C "$2"

    [ -f "$1/.gitmodules" ] || return 0
    git -C "$1" config -f .gitmodules --get-regexp '\.path$' |
        while read -r _ submodule_path; do
            case "$submodule_path" in
                ''|/*|*..*) die "unsafe submodule path in $1: $submodule_path" ;;
            esac
            if [ ! -e "$1/$submodule_path/.git" ]; then
                log "skipping uninitialized nested submodule: $1/$submodule_path"
                continue
            fi
            materialize_repo_tree \
                "$1/$submodule_path" "$2/$submodule_path"
        done
}

apply_series() {
    component=$1
    destination=$2
    series="$REPO_ROOT/patches/$component/series"

    [ -f "$series" ] || return 0
    while IFS= read -r patch_name; do
        case "$patch_name" in
            ''|\#*) continue ;;
        esac
        patch_path="$REPO_ROOT/patches/$component/$patch_name"
        [ -f "$patch_path" ] || die "missing patch: $patch_path"
        log "applying $component/$patch_name"
        (
            cd "$destination"
            git apply --whitespace=nowarn "$patch_path"
        )
    done < "$series"
}

prepare_component_source() {
    component=$1
    destination=$2
    verify_component "$component"
    materialize_component "$component" "$destination"
    apply_series "$component" "$destination"
}

sha256() {
    sha256sum "$1" | awk '{ print $1 }'
}

assert_sha256() {
    file=$1
    expected=$2
    actual=$(sha256 "$file")
    [ "$actual" = "$expected" ] ||
        die "SHA-256 mismatch for $file: got $actual, expected $expected"
}

# systemd-resolved rewrites /etc/resolv.conf to a symlink that only exists when
# the target runs systemd. Component builds need a working resolver briefly for
# apt; restore the original link before returning so host DNS never enters the
# final rootfs.
run_chroot() {
    rootfs=$1
    shift

    original_link=$(readlink "$rootfs/etc/resolv.conf" 2>/dev/null || true)
    replaced_link=0
    if [ -L "$rootfs/etc/resolv.conf" ]; then
        rm -f -- "$rootfs/etc/resolv.conf"
        cp -L /etc/resolv.conf "$rootfs/etc/resolv.conf"
        replaced_link=1
    fi

    status=0
    chroot "$rootfs" "$@" || status=$?

    if [ "$replaced_link" -eq 1 ]; then
        rm -f -- "$rootfs/etc/resolv.conf"
        ln -s "$original_link" "$rootfs/etc/resolv.conf"
    fi
    return "$status"
}
