#!/bin/sh
set -eu

TARGET=$1
REPO_ROOT=$2

[ -d "$TARGET" ] || {
    echo "rootfs target missing: $TARGET" >&2
    exit 1
}

mkdir -p "$TARGET/usr/share/keyrings" "$TARGET/etc/apt/sources.list.d"
rm -f "$TARGET/etc/apt/sources.list"
rm -f "$TARGET"/etc/apt/sources.list.d/*
install -m 0644 /usr/share/keyrings/debian-archive-keyring.gpg \
    "$TARGET/usr/share/keyrings/"
install -m 0644 "$REPO_ROOT/configs/apt/armbian-archive-keyring.gpg" \
    "$TARGET/usr/share/keyrings/armbian-archive-keyring.gpg"
install -m 0644 "$REPO_ROOT/configs/apt/armbian.gpg" \
    "$TARGET/usr/share/keyrings/armbian.gpg"
install -m 0644 "$REPO_ROOT/configs/apt/lordos-archive-keyring.gpg" \
    "$TARGET/usr/share/keyrings/"
install -m 0644 "$REPO_ROOT/configs/apt/"*.sources \
    "$TARGET/etc/apt/sources.list.d/"

if [ "${A20_SKIP_PACKAGE_INSTALL:-0}" != "1" ]; then
    awk 'NF && $1 !~ /^#/ { print $1 }' \
        "$REPO_ROOT/configs/rootfs/packages.list" > "$TARGET/tmp/a20-packages.list"
    chroot "$TARGET" /bin/sh -c '
set -eu
export DEBIAN_FRONTEND=noninteractive
apt-get update
xargs -r apt-get install -y --no-install-recommends < /tmp/a20-packages.list
apt-get clean
rm -f /tmp/a20-packages.list
'
fi

mkdir -p "$TARGET/usr/local/bin" "$TARGET/usr/local/sbin"
mkdir -p "$TARGET/usr/local/share/a20-power-overlay"
mkdir -p "$TARGET/etc/systemd/system" "$TARGET/var/lib/a20" "$TARGET/run/a20"
mkdir -p "$TARGET/home/lordos" "$TARGET/root/.ssh" "$TARGET/home/lordos/.ssh"
mkdir -p "$TARGET/roms"

install_tree_files() {
    src=$1
    dst=$2
    mode=$3
    (
        cd "$src"
        find . -type f -print
    ) | while IFS= read -r rel; do
        rel=${rel#./}
        install -D -m "$mode" "$src/$rel" "$dst/$rel"
    done
}

install_tree_files "$REPO_ROOT/platform/rootfs-overlay/etc" "$TARGET/etc" 0644
install_tree_files "$REPO_ROOT/platform/rootfs-overlay/home" "$TARGET/home" 0644
mkdir -p "$TARGET/usr/lib/firmware/brcm"
install_tree_files "$REPO_ROOT/platform/firmware/brcm" \
    "$TARGET/usr/lib/firmware/brcm" 0644
chmod 0755 "$TARGET/home/lordos/ES-DE/a20-switch/switch-to-lordos.sh"
install -m 0755 "$REPO_ROOT/platform/supervisor/a20-stated" \
    "$TARGET/usr/local/sbin/a20-stated"
install -m 0755 "$REPO_ROOT/platform/supervisor/a20-state" \
    "$TARGET/usr/local/bin/a20-state"

for file in "$REPO_ROOT"/platform/input/*.py; do
    install -m 0755 "$file" "$TARGET/usr/local/sbin/${file##*/}"
done
for file in "$REPO_ROOT"/platform/scripts/*; do
    name=${file##*/}
    case "$name" in
        README.md) continue ;;
    esac
    install -m 0755 "$file" "$TARGET/usr/local/sbin/$name"
done
install -m 0755 "$REPO_ROOT/platform/scripts/a20-gadget-init.sh" \
    "$TARGET/a20-gadget-init.sh"

for file in "$REPO_ROOT"/platform/wrappers/*; do
    name=${file##*/}
    case "$name" in
        README.md) continue ;;
    esac
    install -m 0755 "$file" "$TARGET/usr/local/bin/$name"
done
for file in "$REPO_ROOT"/platform/services/*.service; do
    install -m 0644 "$file" "$TARGET/etc/systemd/system/${file##*/}"
done
install_tree_files "$REPO_ROOT/platform/power-overlay/assets" \
    "$TARGET/usr/local/share/a20-power-overlay" 0644

if [ -n "${A20_AUTHORIZED_KEYS_FILE:-}" ] && [ -f "$A20_AUTHORIZED_KEYS_FILE" ]; then
    install -m 0600 "$A20_AUTHORIZED_KEYS_FILE" "$TARGET/root/.ssh/authorized_keys"
    install -m 0600 "$A20_AUTHORIZED_KEYS_FILE" "$TARGET/home/lordos/.ssh/authorized_keys"
fi

install -m 0644 "$REPO_ROOT/configs/rootfs/hostname" "$TARGET/etc/hostname"
install -m 0644 "$REPO_ROOT/configs/rootfs/hosts" "$TARGET/etc/hosts"

chroot "$TARGET" /bin/sh -c '
set -eu
if ! id lordos >/dev/null 2>&1; then
    useradd -m -u 1000 -s /bin/bash -G audio,video,input,render lordos
fi
usermod -aG sudo,audio,video,plugdev,input,kvm,render lordos
chown -R lordos:lordos /home/lordos
chmod 0700 /home/lordos
chmod 0700 /root/.ssh /home/lordos/.ssh
chmod 0775 /var/lib/a20 /run/a20
chown lordos:lordos /var/lib/a20 /run/a20
chmod 0755 /a20-gadget-init.sh /usr/local/sbin/a20-gadget-init.sh
systemctl enable a20-stated.service a20-gamepad.service a20-uinput.service
systemctl enable a20-cpufreq-schedutil.service a20-zram.service
systemctl enable ssh.service NetworkManager.service
systemctl set-default multi-user.target
'
