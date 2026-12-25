#!/bin/sh
set -eu

ROOTFS_DIR=${1:?usage: verify-rootfs-base.sh ROOTFS_DIR}
SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)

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
    /etc/systemd/system.conf.d/a20-panvk.conf \
    /etc/modules-load.d/uinput.conf \
    /etc/modules-load.d/ophub-load-list.conf \
    /etc/modules \
    /etc/udev/rules.d/99-amvenc.rules \
    /etc/udev/rules.d/10-wifi-disable-powermanagement.rules \
    /etc/udev/rules.d/99-armbian-serial-getty.rules \
    /etc/sysctl.d/99-zz-armbian-tuning-profile.conf \
    /usr/lib/armbian/armbian-led-state-restore.sh \
    /usr/lib/armbian/armbian-led-state-save.sh \
    /usr/lib/armbian/armbian-console-loglevel \
    /usr/lib/systemd/system/armbian-led-state.service \
    /usr/lib/systemd/system/armbian-console-loglevel.service \
    /etc/rc.local \
    /etc/custom_service/start_service.sh \
    /etc/armbian-release \
    /etc/armbian-image-release \
    /etc/ophub-release \
    /etc/armbian.txt \
    /etc/sysctl.conf \
    /etc/systemd/system.conf \
    /etc/timezone \
    /etc/apt/apt.conf.d/99a20-fast-indexes.conf \
    /etc/a20-locale.conf \
    /opt/a20/es-de/LICENSE \
    /opt/a20/es-de/licenses/ICU \
    /usr/share/libretro/assets/rgui/font/bitmap10x10_chn.bin \
    /usr/share/libretro/assets/rgui/font/bitmap10x10_eng.bin \
    /etc/environment \
    /etc/locale.conf \
    /etc/securetty \
    /etc/NetworkManager/conf.d/unmanaged-usb0.conf \
    /etc/NetworkManager/conf.d/zz-10-override-wifi-random-mac-disable.conf \
    /etc/NetworkManager/conf.d/zz-20-override-wifi-powersave-disable.conf \
    /etc/netplan/00-default-use-network-manager.yaml \
    /etc/firefox-esr/lordos-session.js \
    /etc/firefox-esr/lordos-video.js \
    /etc/lordos/session.conf \
    /etc/systemd/logind.conf.d/lordos.conf \
    /etc/systemd/system/lordos.service.d/05-a20-on-demand.conf \
    /var/lib/systemd/linger/lordos \
    /etc/systemd/sleep.conf.d/00-disable.conf \
    /etc/systemd/zram-generator.conf \
    /etc/default/armbian-tuning-profile \
    /etc/initramfs/post-update.d/99-uboot \
    /etc/initramfs-tools/hooks/edid \
    /usr/lib/systemd/system/serial-getty@.service.d/10-term.conf \
    /usr/lib/systemd/system/systemd-modules-load.service.d/10-timeout.conf \
    /home/lordos/.local/share/applications/a20-switch-es.desktop \
    /home/lordos/Desktop/a20-switch-es.desktop \
    /home/lordos/.local/share/applications/a20-switch-language.desktop \
    /home/lordos/ES-DE/a20-switch/toggle-language.sh \
    /home/lordos/.config/lordos/settings.json \
    "/home/lordos/.config/retroarch/autoconfig/Microsoft X-Box 360 pad.cfg"
do
    check_file "$path"
done

for path in \
    /home/lordos/Desktop/a20-switch-es.desktop \
    /home/lordos/.local/share/applications/a20-switch-es.desktop
do
    grep -qx 'Exec=/usr/local/bin/a20-frontend-switch es' "$ROOTFS_DIR$path" || {
        printf 'ES-DE switch entry has no frontend command: %s\n' "$path" >&2
        exit 1
    }
    grep -qx 'Icon=/opt/a20/es-de/resources/graphics/window_icon_256.png' \
        "$ROOTFS_DIR$path" || {
        printf 'ES-DE switch entry has no ES icon: %s\n' "$path" >&2
        exit 1
    }
done

python3 - "$ROOTFS_DIR/home/lordos/.config/lordos/settings.json" <<'PY'
import json
import pathlib
import sys

settings = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
expected = {
    "theme": "default",
    "desktopChosen": True,
    "firstStart": None,
    "welcomeShown": True,
}
for key, value in expected.items():
    if settings.get(key) != value:
        raise SystemExit(
            f"clean LordOS first-run default mismatch: "
            f"{key}={settings.get(key)!r}, expected {value!r}"
        )
expected_power = {
    "offAC": 0,
    "offBattery": 0,
    "lockDelay": -1,
    "sleepAC": 0,
    "sleepBattery": 0,
    "lowBattery": True,
    "menuPercent": True,
}
if settings.get("power") != expected_power:
    raise SystemExit(
        f"clean LordOS idle/lock settings mismatch: "
        f"{settings.get('power')!r}"
    )
PY

grep -q '<fullname>A20 系统</fullname>' \
    "$ROOTFS_DIR/home/lordos/ES-DE/custom_systems/es_systems.xml" || {
    printf 'default ES-DE A20 system name is not localized\n' >&2
    exit 1
}

grep -qx 'LORD_GPU=1' "$ROOTFS_DIR/etc/environment" || {
    printf '/etc/environment missing LORD_GPU=1\n' >&2
    exit 1
}
grep -qx 'PAN_I_WANT_A_BROKEN_VULKAN_DRIVER=1' "$ROOTFS_DIR/etc/environment" || {
    printf '/etc/environment missing PAN_I_WANT_A_BROKEN_VULKAN_DRIVER=1\n' >&2
    exit 1
}
grep -qx 'en_US.UTF-8 UTF-8' "$ROOTFS_DIR/etc/locale.gen" || {
    printf 'en_US.UTF-8 is not enabled in /etc/locale.gen\n' >&2
    exit 1
}
chroot "$ROOTFS_DIR" locale -a | grep -qi '^en_US\.utf8$' || {
    printf 'en_US.UTF-8 locale was not generated\n' >&2
    exit 1
}
chroot "$ROOTFS_DIR" locale -a | grep -qi '^zh_CN\.utf8$' || {
    printf 'zh_CN.UTF-8 locale was not generated\n' >&2
    exit 1
}
grep -q '^watchdog-device.*/dev/watchdog' "$ROOTFS_DIR/etc/watchdog.conf" || {
    printf 'watchdog-device is not enabled in /etc/watchdog.conf\n' >&2
    exit 1
}
grep -qx 'update_initramfs=no' "$ROOTFS_DIR/etc/initramfs-tools/update-initramfs.conf" || {
    printf 'automatic initramfs updates are not disabled\n' >&2
    exit 1
}
grep -q '<bool name="ParseGamelistOnly" value="false" />' \
    "$ROOTFS_DIR/home/lordos/ES-DE/settings/es_settings.xml" || {
    printf 'ES-DE is not configured to scan ROM directories on a fresh image\n' >&2
    exit 1
}
grep -qx 'Type=simple' \
    "$ROOTFS_DIR/etc/systemd/system/a20-wifi-rebind.service" || {
    printf 'Wi-Fi recovery service must not block the boot transaction\n' >&2
    exit 1
}
if grep -q '^Before=NetworkManager.service$' \
    "$ROOTFS_DIR/etc/systemd/system/a20-wifi-rebind.service"; then
    printf 'Wi-Fi recovery service must not delay NetworkManager\n' >&2
    exit 1
fi
grep -q '^joypad_autoconfig_dir = "/home/lordos/.config/retroarch/autoconfig"$' \
    "$ROOTFS_DIR/etc/a20-retroarch.cfg" || {
    printf 'RetroArch autoconfig must use the user-writable directory\n' >&2
    exit 1
}
grep -q '^core_info_cache_enable = "false"$' \
    "$ROOTFS_DIR/etc/a20-retroarch.cfg" || {
    printf 'RetroArch core-info cache must be disabled for the read-only system tree\n' >&2
    exit 1
}
grep -qx 'menu_driver = "rgui"' \
    "$ROOTFS_DIR/etc/a20-retroarch.cfg" || {
    printf 'RetroArch managed menu driver must remain RGUI\n' >&2
    exit 1
}
grep -qx 'user_language = "12"' \
    "$ROOTFS_DIR/etc/a20-retroarch.cfg" || {
    printf 'RetroArch managed language must remain Simplified Chinese\n' >&2
    exit 1
}
grep -qx 'assets_directory = "/usr/share/libretro/assets"' \
    "$ROOTFS_DIR/etc/a20-retroarch.cfg" || {
    printf 'RetroArch must resolve RGUI assets from the managed system tree\n' >&2
    exit 1
}
grep -qx 'A20_LOCALE=zh-CN' "$ROOTFS_DIR/etc/a20-locale.conf" || {
    printf 'unexpected managed A20 locale state\n' >&2
    exit 1
}
grep -qx 'LANG=en_US.UTF-8' "$ROOTFS_DIR/etc/locale.conf" || {
    printf 'managed locale switch must preserve the regional LANG baseline\n' >&2
    exit 1
}
grep -qx 'LANGUAGE=zh_CN' "$ROOTFS_DIR/etc/locale.conf" || {
    printf 'system message language is not Chinese\n' >&2
    exit 1
}
grep -qx 'LC_MESSAGES=zh_CN.UTF-8' "$ROOTFS_DIR/etc/locale.conf" || {
    printf 'system LC_MESSAGES is not Chinese\n' >&2
    exit 1
}
locale_state=$(chroot "$ROOTFS_DIR" /usr/local/sbin/a20-locale status)
[ "$locale_state" = "zh-CN" ] || {
    printf 'a20-locale status returned: %s\n' "$locale_state" >&2
    exit 1
}
grep -q '"language": "zh-Hans"' \
    "$ROOTFS_DIR/home/lordos/.config/lordos/settings.json" || {
    printf 'LordOS language is not synchronized\n' >&2
    exit 1
}
grep -q '"loginLanguage": "zh-Hans"' \
    "$ROOTFS_DIR/home/lordos/.config/lordos/settings.json" || {
    printf 'LordOS login language is not synchronized\n' >&2
    exit 1
}
grep -q '<string name="ApplicationLanguage" value="zh_CN" />' \
    "$ROOTFS_DIR/home/lordos/ES-DE/settings/es_settings.xml" || {
    printf 'ES-DE application language is not synchronized\n' >&2
    exit 1
}
grep -q '<string name="ThemeLanguage" value="zh_CN" />' \
    "$ROOTFS_DIR/home/lordos/ES-DE/settings/es_settings.xml" || {
    printf 'ES-DE theme language is not synchronized\n' >&2
    exit 1
}
grep -q '"app_lang": "zh-Hans"' \
    "$ROOTFS_DIR/home/lordos/.config/wiliwili/wiliwili_config.json" || {
    printf 'Wiliwili language is not synchronized\n' >&2
    exit 1
}

[ -L "$ROOTFS_DIR/usr/local/bin/retroarch" ] || {
    printf 'missing RetroArch frontend entry: /usr/local/bin/retroarch\n' >&2
    exit 1
}
retroarch_link=$(readlink "$ROOTFS_DIR/usr/local/bin/retroarch")
[ "$retroarch_link" = "/usr/local/bin/a20-retroarch" ] || {
    printf 'unexpected RetroArch entry target: %s\n' "$retroarch_link" >&2
    exit 1
}
retroarch_command=$(chroot "$ROOTFS_DIR" env \
    PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin \
    /bin/sh -c 'command -v retroarch')
[ "$retroarch_command" = "/usr/local/bin/retroarch" ] || {
    printf 'unexpected retroarch PATH resolution: %s\n' \
        "$retroarch_command" >&2
    exit 1
}
retroarch_target=$(chroot "$ROOTFS_DIR" readlink -f \
    /usr/local/bin/retroarch)
[ "$retroarch_target" = "/usr/local/bin/a20-retroarch" ] || {
    printf 'unexpected retroarch wrapper resolution: %s\n' \
        "$retroarch_target" >&2
    exit 1
}

for core in \
    "Beetle PCE Fast/Beetle PCE Fast.opt" \
    "FinalBurn Neo/FinalBurn Neo.opt" \
    "Flycast/Flycast.opt" \
    "Gambatte/Gambatte.opt" \
    "Genesis Plus GX/Genesis Plus GX.opt" \
    "mGBA/mGBA.opt" \
    "Mupen64Plus-Next/Mupen64Plus-Next.opt" \
    "Nestopia/Nestopia.opt" \
    "ParaLLEl N64/ParaLLEl N64.opt" \
    "PCSX-ReARMed/PCSX-ReARMed.opt" \
    "PPSSPP/PPSSPP.opt" \
    "Snes9x/Snes9x.opt"
do
    check_file "/home/lordos/.config/retroarch/config/$core"
done

grep -q '^ARMBIAN_PRETTY_NAME="Armbian OS 26.11.0 trixie"' \
    "$ROOTFS_DIR/etc/os-release" || {
    printf 'rootfs os-release does not match the Armbian baseline\n' >&2
    exit 1
}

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
check_sha256 /usr/lib/firmware/brcm/brcmfmac43456-sdio.bin \
    ddf83f2100885b166be52d21c8966db164fdd4e1d816aca2acc67ee9cc28d726
for suffix in bin clm_blob txt; do
    link="$ROOTFS_DIR/usr/lib/firmware/brcm/brcmfmac43456-sdio.khadas,vim3l.$suffix"
    [ -L "$link" ] || {
        printf 'missing VIM3L firmware link: %s\n' "$link" >&2
        exit 1
    }
done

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

chroot "$ROOTFS_DIR" id lordos-greeter >/dev/null 2>&1 || {
    printf 'missing LordOS login-screen user: lordos-greeter\n' >&2
    exit 1
}
greeter_groups=$(chroot "$ROOTFS_DIR" id -nG lordos-greeter)
for group in audio video input render; do
    case " $greeter_groups " in
        *" $group "*) ;;
        *)
            printf 'lordos-greeter missing group: %s (got %s)\n' \
                "$group" "$greeter_groups" >&2
            exit 1
            ;;
    esac
done

if ! sh "$SCRIPT_DIR/check-rootfs-login.sh" "$ROOTFS_DIR"; then
    printf 'image has no usable login path (root/lordos locked and no keys)\n' >&2
    exit 1
fi

for module in a20-axp209-psy a20-spk-ctl meson-vdec amvenc_avc amvenc_hevc; do
    check_file "/lib/modules/6.18.66-ophub/updates/$module.ko"
    vermagic=$(chroot "$ROOTFS_DIR" modinfo -F vermagic \
        "/lib/modules/6.18.66-ophub/updates/$module.ko")
    [ "$vermagic" = "6.18.66-ophub SMP preempt mod_unload aarch64" ] || {
        printf 'unexpected vermagic for %s: %s\n' "$module" "$vermagic" >&2
        exit 1
    }
done
for module in axp20x_battery axp20x_usb_power; do
    check_file "/lib/modules/6.18.66-ophub/kernel/drivers/power/supply/$module.ko"
done

for service in a20-stated a20-gamepad a20-uinput a20-cpufreq-schedutil \
    a20-zram a20-wifi-rebind bluetooth NetworkManager upower lord-fand lord-netperm \
    lordos-text-login armbian-led-state armbian-console-loglevel
do
    state=$(chroot "$ROOTFS_DIR" systemctl is-enabled "$service" 2>/dev/null || true)
    [ "$state" = enabled ] || {
        printf 'service not enabled: %s (%s)\n' "$service" "$state" >&2
        exit 1
    }
done

for service in a20-es-de a20-keytest a20-cpufreq-axp209 a20-battery chrony-wait; do
    state=$(chroot "$ROOTFS_DIR" systemctl is-enabled "$service" 2>/dev/null || true)
    [ "$state" = disabled ] || {
        printf 'fallback/diagnostic service must stay disabled: %s (%s)\n' \
            "$service" "$state" >&2
        exit 1
    }
done

[ ! -e "$ROOTFS_DIR/etc/systemd/user/default.target.wants/filter-chain.service" ] || {
    printf 'echo-cancel filter-chain.service is enabled in the default user session\n' >&2
    exit 1
}
[ ! -e "$ROOTFS_DIR/usr/share/pipewire/pipewire.conf.d/lordos-voice.conf" ] || {
    printf 'LordOS echo-cancel graph is still loaded by the clean rootfs\n' >&2
    exit 1
}
check_file /usr/share/pipewire/pipewire.conf.d/lordos-voice.conf.a20-disabled
if find "$ROOTFS_DIR/var/lib/a20" "$ROOTFS_DIR/run/a20" \
    -type f -print -quit 2>/dev/null | grep -q .; then
    printf 'runtime desired state leaked into the clean rootfs\n' >&2
    exit 1
fi

lordos_state=$(chroot "$ROOTFS_DIR" systemctl is-enabled lordos.service \
    2>/dev/null || true)
[ "$lordos_state" = disabled ] || {
    printf 'lordos.service must stay disabled for on-demand startup (%s)\n' \
        "$lordos_state" >&2
    exit 1
}
grep -qx 'ConditionPathExists=/run/a20/allow-lordos' \
    "$ROOTFS_DIR/etc/systemd/system/lordos.service.d/05-a20-on-demand.conf" || {
    printf 'LordOS on-demand condition drop-in is invalid\n' >&2
    exit 1
}
grep -q 'A20_ES_READY_MARKER=/run/user/1000/a20-es-ready' \
    "$ROOTFS_DIR/usr/local/sbin/a20-cage-es-child" || {
    printf 'Cage ES child does not use the user-runtime ES marker\n' >&2
    exit 1
}

for masked in getty@tty1.service ssh.service ssh.socket \
    NetworkManager-wait-online.service suspend.target hibernate.target \
    hybrid-sleep.target sleep.target systemd-firstboot.service \
    systemd-networkd-wait-online.service
do
    state=$(chroot "$ROOTFS_DIR" systemctl is-enabled "$masked" 2>/dev/null || true)
    [ "$state" = masked ] || {
        printf 'service not masked: %s (%s)\n' "$masked" "$state" >&2
        exit 1
    }
done

default_target=$(chroot "$ROOTFS_DIR" systemctl get-default)
[ "$default_target" = graphical.target ] || {
    printf 'unexpected default target: %s\n' "$default_target" >&2
    exit 1
}

[ "$(grep -c '^/swapfile[[:space:]]' "$ROOTFS_DIR/etc/fstab")" -eq 1 ] || {
    printf 'expected exactly one /swapfile fstab entry\n' >&2
    exit 1
}
check_file /swapfile
swap_bytes=$(stat -c '%s' "$ROOTFS_DIR/swapfile")
swap_blocks=$(stat -c '%b' "$ROOTFS_DIR/swapfile")
[ $((swap_blocks * 512)) -ge "$swap_bytes" ] || {
    printf 'sparse /swapfile cannot be activated by swapon\n' >&2
    exit 1
}
[ "$(blkid -p -s TYPE -o value "$ROOTFS_DIR/swapfile" 2>/dev/null || true)" = swap ] || {
    printf '/swapfile does not contain a swap signature\n' >&2
    exit 1
}

for file in \
    /usr/sbin/mkinitramfs \
    /usr/local/sbin/a20-stated \
    /usr/local/bin/a20-state \
    /usr/local/sbin/a20-gamepad-std.py \
    /usr/local/sbin/a20_gamepad_i18n.py \
    /usr/local/sbin/a20_gamepad_policy.py \
    /usr/local/bin/a20-es-de \
    /usr/local/bin/a20-retroarch \
    /usr/local/bin/a20-locale-switch \
    /opt/a20/retroarch-gles3/bin/retroarch \
    /usr/local/bin/a20-flycast \
    /usr/local/bin/a20-ppsspp \
    /usr/local/sbin/a20-locale \
    /usr/local/sbin/a20-wifi-rebind
do
    check_file "$file"
done

printf 'rootfs base verification passed: %s\n' "$ROOTFS_DIR"
