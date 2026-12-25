#!/bin/sh
set -eu

ARCHIVE=${1:?usage: verify-release-bundle.sh ARCHIVE [--deep]}
DEEP=${2:-}

die() {
    printf 'release verification failed: %s\n' "$*" >&2
    exit 1
}

[ -f "$ARCHIVE" ] || die "missing archive: $ARCHIVE"
[ -f "$ARCHIVE.sha256" ] || die "missing outer sha256: $ARCHIVE.sha256"
(
    cd "$(dirname -- "$ARCHIVE")"
    sha256sum -c "$(basename -- "$ARCHIVE").sha256" >/dev/null
) || die "outer sha256 mismatch"

tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT HUP INT TERM
tar -I zstd -xf "$ARCHIVE" -C "$tmp"

bundle=$(find "$tmp" -mindepth 1 -maxdepth 1 -type d \
    -name 'a20-linux-runtime-*' | head -n 1)
[ -n "$bundle" ] || die "bundle directory not found"

(
    cd "$bundle"
    sha256sum -c SHA256SUMS >/dev/null
) || die "inner SHA256SUMS mismatch"

for file in \
    README.md manifest.txt rootfs.tar.zst install-a20-tf.sh \
    boot/uEnv.txt boot/boot.scr \
    boot/zImage-6.18.66-osd2-n12-vblank-fix \
    boot/uInitrd-6.18.66 \
    boot/dtb/amlogic/meson-sm1-a20-min.dtb \
    out/u-boot/uboot-v13-padded.bin \
    platform/android-boot/provision-a20-android.py \
    platform/android-boot/a20-env-guard.sh \
    metadata/COMPONENTS.txt metadata/upstream-lock.tsv \
    metadata/licenses/A20-MIT.txt metadata/licenses/README.md \
    metadata/licenses/components/linux-GPL-2.0.txt \
    metadata/licenses/components/retroarch.txt \
    metadata/licenses/third-party/FBNeo-LICENSE.txt
do
    [ -f "$bundle/$file" ] || die "missing bundle file: $file"
done
[ -s "$bundle/metadata/licenses/third-party/FBNeo-LICENSE.txt" ] ||
    die "missing full FBNeo license text"
[ -s "$bundle/metadata/licenses/A20-MIT.txt" ] ||
    die "missing A20 MIT license text"
[ -x "$bundle/install-a20-tf.sh" ] ||
    die "installer is not executable"

grep -qx 'architecture=arm64' "$bundle/manifest.txt" ||
    die "unexpected architecture"
grep -qx 'kernel_release=6.18.66-ophub' "$bundle/manifest.txt" ||
    die "unexpected kernel release"
grep -qx 'superproject_dirty=0' "$bundle/manifest.txt" ||
    die "release was built from a dirty superproject"
grep -q "$(printf '\t')" "$bundle/metadata/COMPONENTS.txt" ||
    die "component metadata is not tab-separated"

if [ "$DEEP" = "--deep" ]; then
    list="$tmp/rootfs.list"
    tar -I zstd -tf "$bundle/rootfs.tar.zst" > "$list"
    verbose="$tmp/rootfs.verbose"
    tar -I zstd --numeric-owner -tvf "$bundle/rootfs.tar.zst" > "$verbose"
    for path in \
        ./a20-use-systemd \
        ./etc/a20-locale.conf \
        ./etc/systemd/system/lordos.service.d/05-a20-on-demand.conf \
        ./var/lib/systemd/linger/lordos \
        ./usr/local/sbin/a20-locale \
        ./usr/local/bin/a20-locale-switch \
        ./usr/local/sbin/a20-stated
    do
        grep -Fqx "$path" "$list" || die "rootfs missing $path"
    done
    tar -I zstd -tvf "$bundle/rootfs.tar.zst" |
        grep -F './usr/local/bin/retroarch -> /usr/local/bin/a20-retroarch' \
        >/dev/null ||
        die "rootfs RetroArch entry link is missing or wrong"
    awk '$1 ~ /^d/ && $2 == "1000/1000" &&
         $NF ~ /^\.\/home\/lordos\/?$/ { found = 1 }
         END { exit !found }' "$verbose" ||
        die "rootfs lost lordos ownership on /home/lordos"
    if grep -E '^\./etc/systemd/system/[^/]+\.wants/lordos\.service$' "$list" >/dev/null; then
        die "rootfs contains an automatic lordos.service enable link"
    fi
    tar -I zstd -xOf "$bundle/rootfs.tar.zst" \
        ./etc/systemd/system/lordos.service.d/05-a20-on-demand.conf |
        grep -qx 'ConditionPathExists=/run/a20/allow-lordos' ||
        die "rootfs lost the LordOS on-demand condition"
    if grep -E '^\./(root/\.ssh/authorized_keys|home/lordos/\.ssh/authorized_keys|etc/ssh/ssh_host_|etc/machine-id|var/lib/dbus/machine-id|home/lordos/\.cache)' "$list" >/dev/null; then
        die "rootfs archive contains unsanitized credentials or machine state"
    fi

    ui_check="$tmp/ui-check"
    mkdir -p "$ui_check"
    tar -I zstd -xf "$bundle/rootfs.tar.zst" -C "$ui_check" \
        ./home/lordos/.config/lordos/settings.json \
        ./home/lordos/Desktop/a20-switch-es.desktop \
        ./home/lordos/.local/share/applications/a20-switch-es.desktop \
        ./home/lordos/ES-DE/custom_systems/es_systems.xml \
        ./usr/local/sbin/a20_gamepad_i18n.py \
        ./usr/local/sbin/a20_gamepad_policy.py
    python3 - "$ui_check/home/lordos/.config/lordos/settings.json" <<'PY'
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
            f"release LordOS first-run default mismatch: {key}={settings.get(key)!r}"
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
        f"release LordOS idle/lock settings mismatch: {settings.get('power')!r}"
    )
PY
    for desktop in \
        "$ui_check/home/lordos/Desktop/a20-switch-es.desktop" \
        "$ui_check/home/lordos/.local/share/applications/a20-switch-es.desktop"
    do
        grep -qx 'Exec=/usr/local/bin/a20-frontend-switch es' "$desktop" ||
            die "release ES-DE switch command is missing"
        grep -qx 'Icon=/opt/a20/es-de/resources/graphics/window_icon_256.png' \
            "$desktop" ||
            die "release ES-DE switch icon is missing"
    done
    for system in a20-switch cps1 cps2 mame; do
        grep -A1 "<name>$system</name>" \
            "$ui_check/home/lordos/ES-DE/custom_systems/es_systems.xml" |
            grep -q '<fullname>' ||
            die "release ES-DE system is missing: $system"
    done
    [ -x "$ui_check/usr/local/sbin/a20_gamepad_i18n.py" ] ||
        die "release gamepad notification localization module is missing"
    [ -x "$ui_check/usr/local/sbin/a20_gamepad_policy.py" ] ||
        die "release gamepad power/mouse policy module is missing"
fi

printf 'release bundle verification passed: %s\n' "$ARCHIVE"
