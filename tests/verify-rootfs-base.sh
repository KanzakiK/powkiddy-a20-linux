#!/bin/sh
set -eu

ROOTFS_DIR=${1:?usage: verify-rootfs-base.sh ROOTFS_DIR}

[ -d "$ROOTFS_DIR" ] || {
    printf 'missing rootfs: %s\n' "$ROOTFS_DIR" >&2
    exit 1
}

check_file() {
    path=$1
    [ -f "$ROOTFS_DIR$path" ] || {
        printf 'missing rootfs file: %s\n' "$path" >&2
        exit 1
    }
}

check_sha256() {
    path=$1
    expected=$2
    actual=$(sha256sum "$ROOTFS_DIR$path" | awk '{print $1}')
    [ "$actual" = "$expected" ] || {
        printf 'hash mismatch for %s: got %s expected %s\n' \
            "$path" "$actual" "$expected" >&2
        exit 1
    }
}

for path in \
    /a20-gadget-init.sh \
    /etc/a20/es-compositor \
    /etc/profile.d/a20-panvk.sh \
    /etc/systemd/journald.conf.d/90-a20-size.conf \
    /etc/systemd/system.conf.d/a20-panvk.conf
do
    check_file "$path"
done

owner_mode=$(stat -c '%U:%G %a' \
    "$ROOTFS_DIR/etc/profile.d/a20-panvk.sh")
[ "$owner_mode" = "root:root 644" ] || {
    printf 'unexpected overlay ownership/mode: %s\n' "$owner_mode" >&2
    exit 1
}

owner_mode=$(stat -c '%U:%G %a' \
    "$ROOTFS_DIR/usr/lib/firmware/brcm/BCM4345C5.hcd")
[ "$owner_mode" = "root:root 644" ] || {
    printf 'unexpected firmware ownership/mode: %s\n' "$owner_mode" >&2
    exit 1
}

check_sha256 /usr/lib/firmware/brcm/BCM4345C5.hcd \
    26edc9ccddee26f30e0902e56f28bd22d3c7a289983adfd2f39036dcde7c83ee
check_sha256 /usr/lib/firmware/brcm/brcmfmac43456-sdio.amlogic,sm1.txt \
    a3212980b2b4f16c4ea99db1089df8fa569cd0214c562114d9948b26b1751927
check_file /usr/lib/firmware/brcm/brcmfmac43456-sdio.bin

groups=$(chroot "$ROOTFS_DIR" id -nG lordos)
for group in sudo audio video plugdev input kvm render; do
    case " $groups " in
        *" $group "*) ;;
        *)
            printf 'lordos missing group: %s (got %s)\n' "$group" "$groups" >&2
            exit 1
            ;;
    esac
done

for service in a20-stated a20-gamepad a20-uinput a20-cpufreq-schedutil \
    a20-zram bluetooth ssh NetworkManager
do
    state=$(chroot "$ROOTFS_DIR" systemctl is-enabled "$service" 2>/dev/null || true)
    [ "$state" = enabled ] || {
        printf 'service not enabled: %s (%s)\n' "$service" "$state" >&2
        exit 1
    }
done

for file in \
    /usr/sbin/mkinitramfs \
    /usr/local/sbin/a20-stated \
    /usr/local/bin/a20-state \
    /usr/local/sbin/a20-gamepad-std.py \
    /usr/local/bin/a20-es-de \
    /usr/local/bin/a20-retroarch \
    /usr/local/bin/a20-flycast \
    /usr/local/bin/a20-ppsspp
do
    check_file "$file"
done

printf 'rootfs base verification passed: %s\n' "$ROOTFS_DIR"
