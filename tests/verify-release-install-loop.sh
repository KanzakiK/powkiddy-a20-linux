#!/bin/sh
set -eu

ARCHIVE=${1:?usage: sudo sh verify-release-install-loop.sh ARCHIVE}

die() {
    printf 'release loop install failed: %s\n' "$*" >&2
    exit 1
}

[ "$(id -u)" -eq 0 ] || die "run as root"
[ -f "$ARCHIVE" ] || die "missing archive: $ARCHIVE"

WORK=$(mktemp -d /var/tmp/a20-release-loop.XXXXXX)
IMG15="$WORK/card15.img"
IMG64="$WORK/card64.img"
LOOP15=
LOOP64=
MOUNTED1=0
MOUNTED2=0
cleanup() {
    set +e
    [ "$MOUNTED2" -eq 1 ] && umount "$WORK/mnt2"
    [ "$MOUNTED1" -eq 1 ] && umount "$WORK/mnt1"
    [ -n "$LOOP15" ] && losetup -d "$LOOP15"
    [ -n "$LOOP64" ] && losetup -d "$LOOP64"
    rm -rf -- "$WORK"
}
trap cleanup EXIT HUP INT TERM

tar -I zstd -xf "$ARCHIVE" -C "$WORK"
BUNDLE="$WORK/a20-linux-runtime-6.18.66"
[ -x "$BUNDLE/install-a20-tf.sh" ] || die "missing installer"

truncate -s 15G "$IMG15"
LOOP15=$(losetup --find --show --partscan "$IMG15")
sh "$BUNDLE/install-a20-tf.sh" --bundle-dir "$BUNDLE" \
    --target "$LOOP15" --root-gb 32 --language zh-CN --apply
fsck.vfat -n "${LOOP15}p1" >/dev/null
e2fsck -fn "${LOOP15}p2" >/dev/null

mkdir -p "$WORK/mnt1" "$WORK/mnt2"
mount -o ro "${LOOP15}p1" "$WORK/mnt1"
MOUNTED1=1
mount -o ro "${LOOP15}p2" "$WORK/mnt2"
MOUNTED2=1
for file in \
    uEnv.txt boot.scr zImage-6.18.66-osd2-n12-vblank-fix \
    uInitrd-6.18.66 dtb/amlogic/meson-sm1-a20-min.dtb
do
    cmp "$BUNDLE/boot/$file" "$WORK/mnt1/$file"
done
[ "$(cat "$WORK/mnt2/etc/a20-locale.conf")" = "A20_LOCALE=zh-CN" ]
[ "$(readlink "$WORK/mnt2/usr/local/bin/retroarch")" = \
  "/usr/local/bin/a20-retroarch" ]
[ "$(grep -c '^/swapfile[[:space:]]' "$WORK/mnt2/etc/fstab")" -eq 1 ] ||
    die "installed rootfs lost the /swapfile fstab entry"
[ -f "$WORK/mnt2/swapfile" ] || die "installed rootfs lost /swapfile"
swap_bytes=$(stat -c '%s' "$WORK/mnt2/swapfile")
swap_blocks=$(stat -c '%b' "$WORK/mnt2/swapfile")
[ $((swap_blocks * 512)) -ge "$swap_bytes" ] ||
    die "installed /swapfile contains holes and cannot be activated"
[ "$(blkid -p -s TYPE -o value "$WORK/mnt2/swapfile")" = swap ] ||
    die "installed /swapfile has no swap signature"
[ "$(chroot "$WORK/mnt2" /usr/local/sbin/a20-locale status)" = "zh-CN" ]
[ "$(chroot "$WORK/mnt2" systemctl is-enabled lordos.service \
    2>/dev/null || true)" = "disabled" ] ||
    die "installed rootfs enables lordos.service at boot"
grep -qx 'ConditionPathExists=/run/a20/allow-lordos' \
    "$WORK/mnt2/etc/systemd/system/lordos.service.d/05-a20-on-demand.conf" ||
    die "installed rootfs lost the LordOS on-demand condition"
[ -f "$WORK/mnt2/var/lib/systemd/linger/lordos" ] ||
    die "installed rootfs lost the lordos linger marker"
[ "$(stat -c '%u:%g' "$WORK/mnt2/home/lordos")" = "1000:1000" ] ||
    die "installed /home/lordos is not owned by lordos"
[ "$(stat -c '%a' "$WORK/mnt2/home/lordos")" = "700" ] ||
    die "installed /home/lordos mode is not 0700"

root_hash=$(awk -F: '$1 == "root" { print $2 }' "$WORK/mnt2/etc/shadow")
lordos_hash=$(awk -F: '$1 == "lordos" { print $2 }' \
    "$WORK/mnt2/etc/shadow")
case "$root_hash" in
    '!'*) ;;
    *) die "root password is not locked" ;;
esac
case "$lordos_hash" in
    '$6$'*) ;;
    *) die "default lordos password hash is missing" ;;
esac
salt=$(printf '%s' "$lordos_hash" | cut -d '$' -f3)
calculated=$(printf '1234\n' | openssl passwd -6 -salt "$salt" -stdin)
[ "$calculated" = "$lordos_hash" ] ||
    die "default lordos password does not verify as 1234"
[ ! -e "$WORK/mnt2/root/.ssh/authorized_keys" ] ||
    die "root authorized_keys leaked into default install"
[ ! -e "$WORK/mnt2/home/lordos/.ssh/authorized_keys" ] ||
    die "lordos authorized_keys leaked into default install"

umount "$WORK/mnt2"
MOUNTED2=0
umount "$WORK/mnt1"
MOUNTED1=0

truncate -s 64G "$IMG64"
LOOP64=$(losetup --find --show --partscan "$IMG64")
layout=$(sh "$BUNDLE/install-a20-tf.sh" --bundle-dir "$BUNDLE" \
    --target "$LOOP64" --root-gb 32 --language en-US 2>&1)
printf '%s\n' "$layout" | grep -q 'p2=/dev/loop.* (32768 MiB ext4' ||
    die "64 GiB card did not select a 32768 MiB rootfs"

printf 'release loop install verification passed: %s\n' "$ARCHIVE"
