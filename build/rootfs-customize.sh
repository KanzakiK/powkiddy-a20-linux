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
install -m 0644 "$REPO_ROOT/configs/apt/99a20-fast-indexes.conf" \
    "$TARGET/etc/apt/apt.conf.d/"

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
rm -f "$TARGET/etc/a20-retroarch/autoconfig/Microsoft X-Box 360 pad.cfg"
chmod 0755 "$TARGET/etc/rc.local" \
    "$TARGET/etc/custom_service/start_service.sh" \
    "$TARGET/etc/initramfs/post-update.d/99-uboot" \
    "$TARGET/etc/initramfs-tools/hooks/edid"
install_tree_files "$REPO_ROOT/platform/rootfs-overlay/usr/lib/systemd/system" \
    "$TARGET/usr/lib/systemd/system" 0644
mkdir -p "$TARGET/usr/lib/firmware/brcm"
install_tree_files "$REPO_ROOT/platform/firmware/brcm" \
    "$TARGET/usr/lib/firmware/brcm" 0644
for suffix in bin clm_blob txt; do
    ln -sfn "brcmfmac43456-sdio.$suffix" \
        "$TARGET/usr/lib/firmware/brcm/brcmfmac43456-sdio.khadas,vim3l.$suffix"
done
for file in \
    armbian-led-state-restore.sh \
    armbian-led-state-save.sh \
    armbian-console-loglevel
do
    install -D -m 0755 \
        "$REPO_ROOT/platform/rootfs-overlay/usr/lib/armbian/$file" \
        "$TARGET/usr/lib/armbian/$file"
done
for file in \
    armbian-led-state.service \
    armbian-console-loglevel.service
do
    install -D -m 0644 \
        "$REPO_ROOT/platform/rootfs-overlay/usr/lib/systemd/system/$file" \
        "$TARGET/usr/lib/systemd/system/$file"
done
chmod 0755 "$TARGET/home/lordos/ES-DE/a20-switch/switch-to-lordos.sh"
chmod 0755 "$TARGET/home/lordos/ES-DE/a20-switch/toggle-language.sh"
install -m 0755 "$REPO_ROOT/platform/supervisor/a20-stated" \
    "$TARGET/usr/local/sbin/a20-stated"
install -m 0755 "$REPO_ROOT/platform/supervisor/a20-state" \
    "$TARGET/usr/local/bin/a20-state"

for file in "$REPO_ROOT"/platform/input/*.py; do
    install -m 0755 "$file" "$TARGET/usr/local/sbin/${file##*/}"
done
for file in "$REPO_ROOT"/platform/scripts/*; do
    [ -f "$file" ] || continue
    name=${file##*/}
    case "$name" in
        README.md) continue ;;
        a20-wifi-rebind.sh)
            rm -f "$TARGET/usr/local/sbin/a20-wifi-rebind.sh"
            install -m 0755 "$file" \
                "$TARGET/usr/local/sbin/a20-wifi-rebind"
            continue
            ;;
    esac
    install -m 0755 "$file" "$TARGET/usr/local/sbin/$name"
done
install -m 0755 "$REPO_ROOT/platform/scripts/a20-gadget-init.sh" \
    "$TARGET/a20-gadget-init.sh"

for file in "$REPO_ROOT"/platform/wrappers/*; do
    [ -f "$file" ] || continue
    name=${file##*/}
    case "$name" in
        README.md) continue ;;
    esac
    install -m 0755 "$file" "$TARGET/usr/local/bin/$name"
done
# ES-DE resolves the generic "retroarch" command through PATH. Keep the
# /usr/local entry ahead of Debian's /usr/bin/retroarch so every frontend
# launch traverses the A20 wrapper and its appendconfig layers.
ln -sfn /usr/local/bin/a20-retroarch "$TARGET/usr/local/bin/retroarch"
for file in "$REPO_ROOT"/platform/services/*.service; do
    install -m 0644 "$file" "$TARGET/etc/systemd/system/${file##*/}"
done
install_tree_files "$REPO_ROOT/platform/power-overlay/assets" \
    "$TARGET/usr/local/share/a20-power-overlay" 0644

# Keep both supported interface locales generated. The managed state below
# changes messages/language without replacing the user's regional formats.
python3 "$REPO_ROOT/platform/scripts/a20-locale" \
    --root "$TARGET" set zh-CN

if [ -n "${A20_AUTHORIZED_KEYS_FILE:-}" ]; then
    if [ ! -f "$A20_AUTHORIZED_KEYS_FILE" ]; then
        echo "A20_AUTHORIZED_KEYS_FILE not found: $A20_AUTHORIZED_KEYS_FILE" >&2
        exit 1
    fi
    install -m 0600 "$A20_AUTHORIZED_KEYS_FILE" "$TARGET/root/.ssh/authorized_keys"
    install -m 0600 "$A20_AUTHORIZED_KEYS_FILE" "$TARGET/home/lordos/.ssh/authorized_keys"
fi

install -m 0644 "$REPO_ROOT/configs/rootfs/hostname" "$TARGET/etc/hostname"
install -m 0644 "$REPO_ROOT/configs/rootfs/hosts" "$TARGET/etc/hosts"

access_methods=0
if [ -n "${A20_AUTHORIZED_KEYS_FILE:-}" ]; then
    access_methods=1
fi
if [ -n "${A20_ROOT_PASSWORD_HASH_FILE:-}" ]; then
    [ -f "$A20_ROOT_PASSWORD_HASH_FILE" ] || {
        echo "A20_ROOT_PASSWORD_HASH_FILE not found: $A20_ROOT_PASSWORD_HASH_FILE" >&2
        exit 1
    }
    root_password_hash=$(sed -n '1p' "$A20_ROOT_PASSWORD_HASH_FILE")
    case "$root_password_hash" in
        '$1$'*|'$5$'*|'$6$'*|'$y$'*|'$2a$'*|'$2b$'*|'$2y$'*) ;;
        *)
            echo "A20_ROOT_PASSWORD_HASH_FILE does not contain a supported crypt(3) hash" >&2
            exit 1
            ;;
    esac
    printf 'root:%s\n' "$root_password_hash" | chroot "$TARGET" chpasswd -e
    unset root_password_hash
    access_methods=1
fi
if [ "$access_methods" -eq 0 ] && [ "${A20_ALLOW_NO_LOGIN:-0}" != "1" ]; then
    echo "refusing to build an image with no root login path; set A20_AUTHORIZED_KEYS_FILE or A20_ROOT_PASSWORD_HASH_FILE" >&2
    exit 1
fi

# Match the active A20 baseline where it changes runtime behavior.
sed -i 's|^#watchdog-device[[:space:]]*=[[:space:]]*/dev/watchdog$|watchdog-device\t\t= /dev/watchdog|' \
    "$TARGET/etc/watchdog.conf"
sed -i 's/^COMPRESS=.*/COMPRESS=gzip/' "$TARGET/etc/initramfs-tools/initramfs.conf"
grep -q '^RESUME=' "$TARGET/etc/initramfs-tools/initramfs.conf" ||
    printf '\nRESUME=none\n' >> "$TARGET/etc/initramfs-tools/initramfs.conf"
sed -i 's/^update_initramfs=.*/update_initramfs=no/' \
    "$TARGET/etc/initramfs-tools/update-initramfs.conf"

sed -i \
    -e 's/^#Port 22$/Port 22/' \
    -e 's/^#PermitRootLogin prohibit-password$/PermitRootLogin yes/' \
    -e 's/^#PubkeyAuthentication yes$/PubkeyAuthentication yes/' \
    -e 's/^#PasswordAuthentication yes$/PasswordAuthentication yes/' \
    "$TARGET/etc/ssh/sshd_config"

sed -i \
    -e 's/^# *en_US.UTF-8 UTF-8$/en_US.UTF-8 UTF-8/' \
    -e 's/^# *zh_CN.UTF-8 UTF-8$/zh_CN.UTF-8 UTF-8/' \
    "$TARGET/etc/locale.gen"
sed -i \
    -e 's/^#ADD_EXTRA_GROUPS=0$/ADD_EXTRA_GROUPS=1/' \
    -e 's/^#EXTRA_GROUPS="users"$/EXTRA_GROUPS="audio video plugdev input dialout netdev bluetooth render users games i2c gpio spi"/' \
    "$TARGET/etc/adduser.conf"

chroot "$TARGET" /bin/sh -c '
set -eu
getent group gpio >/dev/null 2>&1 || groupadd --system gpio
getent group spi >/dev/null 2>&1 || groupadd --system spi
if ! id lordos >/dev/null 2>&1; then
    useradd -m -u 1000 -s /bin/bash -G audio,video,input,render lordos
fi
usermod -aG sudo,audio,video,plugdev,input,kvm,render lordos
if ! id lordos-greeter >/dev/null 2>&1; then
    useradd --system --home-dir /var/lib/lordos-greeter --create-home \
        --shell /usr/sbin/nologin --comment LordOS lordos-greeter
fi
usermod -aG audio,video,input,render lordos-greeter
chown -R lordos:lordos /home/lordos
chmod 0700 /home/lordos
chmod 0700 /root/.ssh /home/lordos/.ssh
chmod 0775 /var/lib/a20 /run/a20
chown lordos:lordos /var/lib/a20 /run/a20
chmod 0755 /a20-gadget-init.sh /usr/local/sbin/a20-gadget-init.sh
locale-gen en_US.UTF-8 zh_CN.UTF-8 >/dev/null
systemctl enable a20-stated.service a20-gamepad.service a20-uinput.service
systemctl enable a20-cpufreq-schedutil.service a20-zram.service
systemctl enable a20-wifi-rebind.service
systemctl enable NetworkManager.service
systemctl enable lord-fand.service lord-netperm.service lordos-text-login.service
systemctl enable upower.service armbian-led-state.service armbian-console-loglevel.service
# Keep fallback, legacy and diagnostic units available for explicit use without
# racing the production Cage/ES session at boot.  This also protects clean
# builds from inheriting enablement from a previously reused Armbian rootfs.
systemctl disable \
    a20-es-de.service \
    a20-keytest.service \
    a20-cpufreq-axp209.service \
    a20-battery.service \
    chrony-wait.service
# Keep the LordOS filter-chain unit out of the default user session.
systemctl --global disable filter-chain.service
# Keep user@1000 and /run/user/1000 alive across SSH sessions; the Cage
# Wayland socket and the ES ready marker live there.
mkdir -p /var/lib/systemd/linger
touch /var/lib/systemd/linger/lordos
chmod 0644 /var/lib/systemd/linger/lordos
# LordOS is started on demand by a20-stated. Upstream leaves a
# multi-user enablement symlink that can race with default ES/DRM startup.
rm -f /etc/systemd/system/multi-user.target.wants/lordos.service \
      /etc/systemd/system/graphical.target.wants/lordos.service
systemctl disable e2scrub_reap.service smartmontools.service
# The initramfs gadget init starts sshd and the A20 console is the DRM/LordOS display.
systemctl mask getty@tty1.service ssh.service ssh.socket NetworkManager-wait-online.service
systemctl mask suspend.target hibernate.target hybrid-sleep.target sleep.target
systemctl mask systemd-firstboot.service systemd-networkd-wait-online.service
systemctl set-default graphical.target
'

# LordOS ships an echo-cancel graph in PipeWire's global config. On A20 it
# pulls the analog monitor into HDMI playback and raises the speaker amplifier.
voice_conf=/usr/share/pipewire/pipewire.conf.d/lordos-voice.conf
if [ -f "$TARGET$voice_conf" ]; then
    mv "$TARGET$voice_conf" "$TARGET$voice_conf.a20-disabled"
fi
