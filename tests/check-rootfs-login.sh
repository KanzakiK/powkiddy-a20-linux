#!/bin/sh
set -eu

ROOTFS_DIR=${1:?usage: check-rootfs-login.sh ROOTFS_DIR}
SHADOW="$ROOTFS_DIR/etc/shadow"

[ -f "$SHADOW" ] || exit 1

has_active_password() {
    user=$1
    hash=$(awk -F: -v user="$user" '$1 == user { print $2; exit }' "$SHADOW")
    case "$hash" in
        \$*) return 0 ;;
        *) return 1 ;;
    esac
}

has_authorized_key() {
    file=$1
    [ -s "$file" ] || return 1
    grep -Eq '^(ssh-|ecdsa-|sk-)' "$file"
}

if has_authorized_key "$ROOTFS_DIR/root/.ssh/authorized_keys" ||
   has_active_password root; then
    exit 0
fi

if has_authorized_key "$ROOTFS_DIR/home/lordos/.ssh/authorized_keys" ||
   has_active_password lordos; then
    exit 0
fi

exit 1
