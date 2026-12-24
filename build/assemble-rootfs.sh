#!/bin/sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
. "$SCRIPT_DIR/lib/common.sh"

[ "$(id -u)" -eq 0 ] || die "assemble-rootfs.sh must run as root in WSL"

ROOTFS_DIR="$BUILD_ROOT/rootfs"
KERNEL_SOURCE="$BUILD_ROOT/src/linux-6.18.66"
KERNEL_OUT="$BUILD_ROOT/build/linux-6.18.66"
KERNEL_RELEASE=6.18.66-ophub
INITRD_NAME=uInitrd-6.18.66
ROOT_UUID=${1:-0384276f-e8fd-460b-b463-681300d87660}
INITRD_EPOCH=${A20_INITRD_EPOCH:-1796107910}

case "$ROOT_UUID" in
    ????????-????-????-????-????????????) ;;
    *) die "invalid ROOT_UUID: $ROOT_UUID" ;;
esac

[ -d "$ROOTFS_DIR" ] || die "run build/build-rootfs.sh first"
[ -f "$KERNEL_OUT/include/config/kernel.release" ] ||
    die "run build/build-linux.sh first"
[ "$(cat "$KERNEL_OUT/include/config/kernel.release")" = "$KERNEL_RELEASE" ] ||
    die "unexpected kernel build release"

for artifact in \
    "$ARTIFACT_ROOT/modules/a20-axp209-psy.ko" \
    "$ARTIFACT_ROOT/modules/a20-spk-ctl.ko" \
    "$ARTIFACT_ROOT/modules/codecs/meson-vdec.ko" \
    "$ARTIFACT_ROOT/modules/codecs/amvenc_avc.ko" \
    "$ARTIFACT_ROOT/modules/codecs/amvenc_hevc.ko" \
    "$ARTIFACT_ROOT/modules/codecs/venc" \
    "$ARTIFACT_ROOT/usr/lib/lordos/bin/lord-server" \
    "$ARTIFACT_ROOT/etc/lordos.service" \
    "$ARTIFACT_ROOT/usr/local/bin/cage-a20" \
    "$ARTIFACT_ROOT/usr/local/sbin/a20-drm-switch" \
    "$ARTIFACT_ROOT/usr/local/sbin/a20-kms-splash" \
    "$ARTIFACT_ROOT/usr/local/bin/a20-power-overlay" \
    "$ARTIFACT_ROOT/opt/a20/es-de/es-de" \
    "$ARTIFACT_ROOT/opt/a20/retroarch-gles3/bin/retroarch" \
    "$ARTIFACT_ROOT/opt/a20/emulation/cores/mupen64plus_next_libretro.so" \
    "$ARTIFACT_ROOT/opt/a20/emulation/cores/flycast_libretro.so" \
    "$ARTIFACT_ROOT/opt/a20/emulation/cores/ppsspp_libretro.so" \
    "$ARTIFACT_ROOT/opt/a20/emulation/cores/fbneo_libretro.so" \
    "$ARTIFACT_ROOT/opt/a20/emulation/cores/mednafen_pce_fast_libretro.so" \
    "$ARTIFACT_ROOT/opt/a20/emulation/cores/parallel_n64_libretro.so" \
    "$ARTIFACT_ROOT/opt/a20/emulation/cores/pcsx_rearmed_libretro.so" \
    "$ARTIFACT_ROOT/opt/a20/emulation/standalone/flycast/flycast" \
    "$ARTIFACT_ROOT/opt/a20/emulation/standalone/ppsspp/PPSSPPSDL"
do
    [ -f "$artifact" ] || die "missing build artifact: $artifact"
done

log "installing kernel modules"
make -C "$KERNEL_SOURCE" O="$KERNEL_OUT" ARCH=arm64 \
    CROSS_COMPILE=aarch64-linux-gnu- \
    INSTALL_MOD_PATH="$ROOTFS_DIR" INSTALL_MOD_STRIP=1 modules_install
rm -f "$ROOTFS_DIR/lib/modules/$KERNEL_RELEASE/build" \
    "$ROOTFS_DIR/lib/modules/$KERNEL_RELEASE/source"

MODULE_DIR="$ROOTFS_DIR/lib/modules/$KERNEL_RELEASE/updates"
mkdir -p "$MODULE_DIR"
install -m 0644 "$ARTIFACT_ROOT/modules/a20-axp209-psy.ko" "$MODULE_DIR/"
install -m 0644 "$ARTIFACT_ROOT/modules/a20-spk-ctl.ko" "$MODULE_DIR/"
install -m 0644 "$ARTIFACT_ROOT/modules/codecs/meson-vdec.ko" "$MODULE_DIR/"
install -m 0644 "$ARTIFACT_ROOT/modules/codecs/amvenc_avc.ko" "$MODULE_DIR/"
install -m 0644 "$ARTIFACT_ROOT/modules/codecs/amvenc_hevc.ko" "$MODULE_DIR/"
install -m 0755 "$ARTIFACT_ROOT/modules/codecs/venc" \
    "$ROOTFS_DIR/usr/local/bin/venc"

log "installing SM1 video firmware"
python3 "$REPO_ROOT/components/meson-sm1-codecs/get-firmware.py" \
    --dest "$ROOTFS_DIR/lib/firmware"

log "checking A20 Broadcom firmware overlay"
assert_sha256 \
    "$ROOTFS_DIR/usr/lib/firmware/brcm/BCM4345C5.hcd" \
    26edc9ccddee26f30e0902e56f28bd22d3c7a289983adfd2f39036dcde7c83ee
assert_sha256 \
    "$ROOTFS_DIR/usr/lib/firmware/brcm/brcmfmac43456-sdio.amlogic,sm1.txt" \
    a3212980b2b4f16c4ea99db1089df8fa569cd0214c562114d9948b26b1751927
assert_sha256 \
    "$ROOTFS_DIR/usr/lib/firmware/brcm/brcmfmac43456-sdio.bin" \
    ddf83f2100885b166be52d21c8966db164fdd4e1d816aca2acc67ee9cc28d726

log "installing A20 userspace artifacts"
mkdir -p "$ROOTFS_DIR/usr/lib/lordos/bin" "$ROOTFS_DIR/etc/systemd/system"
mkdir -p "$ROOTFS_DIR/usr/local/bin" "$ROOTFS_DIR/opt/a20/emulation/cores"
install -m 0755 "$ARTIFACT_ROOT/usr/lib/lordos/bin/lord-server" \
    "$ROOTFS_DIR/usr/lib/lordos/bin/lord-server"
install -m 0644 "$ARTIFACT_ROOT/etc/lordos.service" \
    "$ROOTFS_DIR/etc/systemd/system/lordos.service"
install -m 0755 "$ARTIFACT_ROOT/usr/local/bin/cage-a20" \
    "$ROOTFS_DIR/usr/local/bin/cage-a20"
install -m 0755 "$ARTIFACT_ROOT/usr/local/sbin/a20-drm-switch" \
    "$ROOTFS_DIR/usr/local/sbin/a20-drm-switch"
install -m 0755 "$ARTIFACT_ROOT/usr/local/sbin/a20-kms-splash" \
    "$ROOTFS_DIR/usr/local/sbin/a20-kms-splash"
install -m 0755 "$ARTIFACT_ROOT/usr/local/bin/a20-power-overlay" \
    "$ROOTFS_DIR/usr/local/bin/a20-power-overlay"

rm -rf -- "$ROOTFS_DIR/opt/a20"
mkdir -p "$ROOTFS_DIR/opt/a20"
cp -a "$ARTIFACT_ROOT/opt/a20/." "$ROOTFS_DIR/opt/a20/"
for license_item in LICENSE licenses; do
    if [ -e "$REPO_ROOT/components/es-de/$license_item" ]; then
        cp -a "$REPO_ROOT/components/es-de/$license_item" \
            "$ROOTFS_DIR/opt/a20/es-de/"
    fi
done
find "$ROOTFS_DIR/opt/a20" -type d -exec chmod 0755 {} +
find "$ROOTFS_DIR/opt/a20" -type f -exec chmod 0644 {} +
chmod 0755 \
    "$ROOTFS_DIR/opt/a20/es-de/es-de" \
    "$ROOTFS_DIR/opt/a20/retroarch-gles3/bin/retroarch" \
    "$ROOTFS_DIR/opt/a20/emulation/standalone/flycast/flycast" \
    "$ROOTFS_DIR/opt/a20/emulation/standalone/ppsspp/PPSSPPSDL" \
    "$ROOTFS_DIR/opt/a20/emulation/cores/"*.so
chown -R root:root "$ROOTFS_DIR/opt/a20"

for core in \
    gambatte_libretro.so \
    genesis_plus_gx_libretro.so \
    mednafen_wswan_libretro.so \
    mgba_libretro.so \
    nestopia_libretro.so \
    snes9x_libretro.so
do
    src=$(find "$ROOTFS_DIR/usr/lib" -type f -name "$core" | head -n 1)
    [ -n "$src" ] || die "missing Debian libretro core: $core"
    install -m 0755 "$src" "$ROOTFS_DIR/opt/a20/emulation/cores/$core"
done

"$SCRIPT_DIR/install-wiliwili.sh"

log "writing boot-to-systemd flag, fstab and swapfile"
: > "$ROOTFS_DIR/a20-use-systemd"
chmod 0644 "$ROOTFS_DIR/a20-use-systemd"
cat > "$ROOTFS_DIR/etc/fstab" <<EOF
UUID=$ROOT_UUID	/	ext4	defaults,noatime,nodiratime,errors=remount-ro,commit=120	0	1
LABEL=TF	/roms	vfat	defaults,noatime,utf8=1,shortname=mixed	0	2
tmpfs	/tmp	tmpfs	defaults,nosuid	0	0
/swapfile	none	swap	sw	0	0
EOF

if [ ! -f "$ROOTFS_DIR/swapfile" ]; then
    fallocate -l 2G "$ROOTFS_DIR/swapfile"
    chmod 0600 "$ROOTFS_DIR/swapfile"
    mkswap "$ROOTFS_DIR/swapfile" >/dev/null
fi

# First boot regenerates unique SSH host keys from the enabled sshd-keygen unit.
rm -f "$ROOTFS_DIR"/etc/ssh/ssh_host_*

log "regenerating module dependency metadata"
run_chroot "$ROOTFS_DIR" depmod -a "$KERNEL_RELEASE"

log "generating initramfs and uInitrd"
install -m 0644 "$REPO_ROOT/configs/linux/config-6.18.66-ophub" \
    "$ROOTFS_DIR/boot/config-$KERNEL_RELEASE"
run_chroot "$ROOTFS_DIR" mkinitramfs -c gzip \
    -o "/tmp/$INITRD_NAME.payload" "$KERNEL_RELEASE"
mkdir -p "$ARTIFACT_ROOT/boot"
SOURCE_DATE_EPOCH="$INITRD_EPOCH" mkimage \
    -A arm64 -O linux -T ramdisk -C gzip -n uInitrd \
    -d "$ROOTFS_DIR/tmp/$INITRD_NAME.payload" \
    "$ARTIFACT_ROOT/boot/$INITRD_NAME"
rm -f "$ROOTFS_DIR/tmp/$INITRD_NAME.payload"

log "preparing boot files for root UUID $ROOT_UUID"
"$SCRIPT_DIR/make-boot-files.sh" "$ARTIFACT_ROOT/boot" "$ROOT_UUID"
mkdir -p "$ROOTFS_DIR/boot/dtb/amlogic"
cp "$ARTIFACT_ROOT/boot/zImage-6.18.66-osd2-n12-vblank-fix" "$ROOTFS_DIR/boot/"
cp "$ARTIFACT_ROOT/boot/dtb/amlogic/meson-sm1-a20-min.dtb" \
    "$ROOTFS_DIR/boot/dtb/amlogic/"
cp "$ARTIFACT_ROOT/boot/$INITRD_NAME" "$ROOTFS_DIR/boot/"
cp "$ARTIFACT_ROOT/boot/uEnv.txt" "$ROOTFS_DIR/boot/"
cp "$ARTIFACT_ROOT/boot/boot.scr" "$ROOTFS_DIR/boot/"

run_chroot "$ROOTFS_DIR" apt-get clean
log "verifying runtime shared-library closure"
bash "$REPO_ROOT/tests/verify-runtime-deps.sh" "$ROOTFS_DIR"
log "rootfs assembled at $ROOTFS_DIR"
