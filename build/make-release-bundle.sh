#!/bin/sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
. "$SCRIPT_DIR/lib/common.sh"

[ "$(id -u)" -eq 0 ] || die "make-release-bundle.sh must run as root in WSL/Linux"

ROOTFS_DIR=${A20_ROOTFS_DIR:-"$BUILD_ROOT/rootfs"}
BOOT_DIR="$ARTIFACT_ROOT/boot"
UBOOT="$ARTIFACT_ROOT/u-boot/uboot-v13-padded.bin"
VERSION=${A20_RELEASE_VERSION:-6.18.66}
ROOT_UUID=${A20_ROOT_UUID:-0384276f-e8fd-460b-b463-681300d87660}
RELEASE_EPOCH=${A20_RELEASE_EPOCH:-1796107910}
ZSTD_LEVEL=${A20_RELEASE_ZSTD_LEVEL:-19}
RELEASE_ROOT=${A20_RELEASE_ROOT:-"$ARTIFACT_ROOT/release"}
UBOOT_SIZE=859648
UBOOT_MD5=bf5ea5cf9743e41f35154f88aa909623
COMMIT=$(git -C "$REPO_ROOT" rev-parse HEAD)
SHORT_COMMIT=$(printf '%s' "$COMMIT" | cut -c1-12)
DIRTY=0
if [ -n "$(git -C "$REPO_ROOT" status --porcelain --untracked-files=normal \
    --ignore-submodules=all)" ]; then
    DIRTY=1
fi
if [ "$DIRTY" -ne 0 ] && [ "${A20_ALLOW_DIRTY_RELEASE:-0}" != "1" ]; then
    die "refusing to build a release from a dirty superproject"
fi

case "$ZSTD_LEVEL" in
    1|2|3|4|5|6|7|8|9|10|11|12|13|14|15|16|17|18|19) ;;
    *) die "invalid A20_RELEASE_ZSTD_LEVEL: $ZSTD_LEVEL" ;;
esac
case "$RELEASE_EPOCH" in
    ''|*[!0-9]*) die "invalid A20_RELEASE_EPOCH: $RELEASE_EPOCH" ;;
esac

[ -d "$ROOTFS_DIR" ] || die "assembled rootfs directory not found: $ROOTFS_DIR"
[ -f "$ROOTFS_DIR/a20-use-systemd" ] ||
    die "rootfs is not assembled: $ROOTFS_DIR"
for file in \
    uEnv.txt boot.scr zImage-6.18.66-osd2-n12-vblank-fix \
    uInitrd-6.18.66 dtb/amlogic/meson-sm1-a20-min.dtb
do
    [ -f "$BOOT_DIR/$file" ] || die "missing boot artifact: $BOOT_DIR/$file"
done
[ -f "$UBOOT" ] || die "missing U-Boot artifact: $UBOOT"
[ "$(stat -c %s "$UBOOT")" = "$UBOOT_SIZE" ] ||
    die "unexpected U-Boot size: $(stat -c %s "$UBOOT")"
[ "$(md5sum "$UBOOT" | awk '{ print $1 }')" = "$UBOOT_MD5" ] ||
    die "unexpected U-Boot reproducible MD5"
grep -q "root=UUID=$ROOT_UUID" "$BOOT_DIR/uEnv.txt" ||
    die "uEnv.txt does not match release root UUID"

log "verifying release rootfs inputs"
bash "$REPO_ROOT/tests/verify-rootfs-base.sh" "$ROOTFS_DIR"
bash "$REPO_ROOT/tests/verify-runtime-deps.sh" "$ROOTFS_DIR"
bash "$REPO_ROOT/tests/verify-wiliwili.sh" "$ROOTFS_DIR"

STAGE_PARENT="$BUILD_ROOT/release-staging"
BUNDLE_NAME="a20-linux-runtime-$VERSION"
BUNDLE="$STAGE_PARENT/$BUNDLE_NAME"
ARCHIVE="$RELEASE_ROOT/$BUNDLE_NAME-$SHORT_COMMIT.tar.zst"
case "$STAGE_PARENT" in
    "$BUILD_ROOT"/*) rm -rf -- "$STAGE_PARENT" ;;
    *) die "unsafe staging path: $STAGE_PARENT" ;;
esac
mkdir -p "$BUNDLE/boot" "$BUNDLE/out/u-boot" \
    "$BUNDLE/platform/android-boot" "$BUNDLE/metadata/components" \
    "$BUNDLE/metadata/modules" "$BUNDLE/metadata/licenses/components" \
    "$BUNDLE/metadata/licenses/third-party" \
    "$RELEASE_ROOT"

SANITIZED_ROOTFS="$STAGE_PARENT/.rootfs-sanitized"
cp -a --reflink=auto "$ROOTFS_DIR" "$SANITIZED_ROOTFS"
rm -f \
    "$SANITIZED_ROOTFS/root/.ssh/authorized_keys" \
    "$SANITIZED_ROOTFS/home/lordos/.ssh/authorized_keys" \
    "$SANITIZED_ROOTFS/etc/machine-id" \
    "$SANITIZED_ROOTFS/var/lib/dbus/machine-id" \
    "$SANITIZED_ROOTFS"/etc/ssh/ssh_host_* \
    "$SANITIZED_ROOTFS/etc/shadow-" \
    "$SANITIZED_ROOTFS/etc/gshadow-"
rm -rf -- "$SANITIZED_ROOTFS/home/lordos/.cache"
python3 - "$SANITIZED_ROOTFS/etc/shadow" <<'PY'
import pathlib
import sys

path = pathlib.Path(sys.argv[1])
output = []
for line in path.read_text(encoding="utf-8").splitlines():
    fields = line.split(":")
    if fields and fields[0] in ("root", "lordos"):
        fields[1] = "!"
    output.append(":".join(fields))
path.write_text("\n".join(output) + "\n", encoding="utf-8")
PY

log "archiving sanitized runtime rootfs"
tar --sparse --numeric-owner --xattrs --xattrs-include='*' --acls \
    --sort=name --mtime="@$RELEASE_EPOCH" \
    --exclude='./var/cache/apt/archives/*.deb' \
    -I "zstd -T0 -$ZSTD_LEVEL" \
    -C "$SANITIZED_ROOTFS" -cf "$BUNDLE/rootfs.tar.zst" .
rm -rf -- "$SANITIZED_ROOTFS"

cp -a "$BOOT_DIR/." "$BUNDLE/boot/"
cp "$UBOOT" "$BUNDLE/out/u-boot/uboot-v13-padded.bin"
for file in \
    build-env.py provision-a20-android.py \
    a20-env-guard.sh a20_env_guard.rc README.md
do
    cp "$REPO_ROOT/platform/android-boot/$file" \
        "$BUNDLE/platform/android-boot/$file"
done
install -m 0755 "$REPO_ROOT/release/install-a20-tf.sh" \
    "$BUNDLE/install-a20-tf.sh"
install -m 0644 "$REPO_ROOT/release/README.md" "$BUNDLE/README.md"
cp "$REPO_ROOT/manifests/upstream-lock.tsv" \
    "$BUNDLE/metadata/upstream-lock.tsv"
cp "$REPO_ROOT/manifests/prebuilt-libretro-cores.tsv" \
    "$BUNDLE/metadata/prebuilt-libretro-cores.tsv"
cp "$REPO_ROOT/manifests/rootfs-packages.lock" \
    "$BUNDLE/metadata/rootfs-packages.lock"
cp "$REPO_ROOT"/manifests/components/*.toml \
    "$BUNDLE/metadata/components/"
cp "$REPO_ROOT"/manifests/modules/*.toml \
    "$BUNDLE/metadata/modules/"
cp "$REPO_ROOT"/LICENSES/third-party/* \
    "$BUNDLE/metadata/licenses/third-party/"
install -m 0644 "$REPO_ROOT/LICENSE" \
    "$BUNDLE/metadata/licenses/A20-MIT.txt"
install -m 0644 "$REPO_ROOT/LICENSES/README.md" \
    "$BUNDLE/metadata/licenses/README.md"
install -m 0644 "$REPO_ROOT/components/linux/COPYING" \
    "$BUNDLE/metadata/licenses/components/linux-COPYING.txt"
install -m 0644 "$REPO_ROOT/components/linux/LICENSES/preferred/GPL-2.0" \
    "$BUNDLE/metadata/licenses/components/linux-GPL-2.0.txt"
install -m 0644 "$REPO_ROOT/components/u-boot/Licenses/gpl-2.0.txt" \
    "$BUNDLE/metadata/licenses/components/u-boot-GPL-2.0.txt"
for item in \
    meson-sm1-codecs:components/meson-sm1-codecs/LICENSE \
    lordos:components/lordos/LICENSE \
    cage:components/cage/LICENSE \
    es-de:components/es-de/LICENSE \
    flycast:components/flycast/LICENSE \
    mupen64plus-next:components/mupen64plus-next/LICENSE \
    retroarch:components/retroarch/COPYING \
    wiliwili:components/wiliwili/LICENSE \
    ppsspp:components/ppsspp/LICENSE.TXT
do
    name=${item%%:*}
    source=${item#*:}
    install -m 0644 "$REPO_ROOT/$source" \
        "$BUNDLE/metadata/licenses/components/$name.txt"
done
python3 - "$REPO_ROOT" "$BUNDLE/metadata/COMPONENTS.txt" <<'PY'
import pathlib
import sys
import tomllib

repo = pathlib.Path(sys.argv[1])
output = pathlib.Path(sys.argv[2])
lines = [
    "id\tlicense\tpinned\tupstream\ta20_source",
]
for group in ("components", "modules"):
    for path in sorted((repo / "manifests" / group).glob("*.toml")):
        data = tomllib.loads(path.read_text(encoding="utf-8"))
        pinned = (
            data.get("a20_commit")
            or data.get("base")
            or data.get("tag")
            or "repository-commit"
        )
        upstream = data.get("repository", data.get("source_dir", ""))
        a20_source = data.get("a20_repository", "")
        lines.append(
            "\t".join(
                [
                    str(data.get("id", path.stem)),
                    str(data.get("license", "see upstream")),
                    str(pinned),
                    str(upstream),
                    str(a20_source),
                ]
            )
        )
output.write_text("\n".join(lines) + "\n", encoding="utf-8")
PY

ROOTFS_MB=$(du -sm "$ROOTFS_DIR" | awk '{ print $1 }')
cat > "$BUNDLE/manifest.txt" <<EOF
bundle=$BUNDLE_NAME
version=$VERSION
architecture=arm64
kernel_release=6.18.66-ophub
root_uuid=$ROOT_UUID
rootfs_source_mb=$ROOTFS_MB
rootfs_archive=rootfs.tar.zst
credentials=installer-injected
source_date_epoch=$RELEASE_EPOCH
superproject_commit=$COMMIT
superproject_dirty=$DIRTY
metadata=metadata/COMPONENTS.txt
EOF

SUMS_TMP="$STAGE_PARENT/$BUNDLE_NAME.SHA256SUMS"
(
    cd "$BUNDLE"
    find . -type f ! -name SHA256SUMS -print |
        LC_ALL=C sort |
        while IFS= read -r file; do
            sha256sum "$file"
        done
) > "$SUMS_TMP"
mv "$SUMS_TMP" "$BUNDLE/SHA256SUMS"

log "creating single release archive"
rm -f -- "$ARCHIVE" "$ARCHIVE.sha256"
tar --sort=name --mtime="@$RELEASE_EPOCH" --owner=0 --group=0 \
    --numeric-owner -I "zstd -T0 -$ZSTD_LEVEL" \
    -C "$STAGE_PARENT" -cf "$ARCHIVE" "$BUNDLE_NAME"
(
    cd "$RELEASE_ROOT"
    sha256sum "${ARCHIVE##*/}"
) > "$ARCHIVE.sha256"

log "release archive: $ARCHIVE"
log "release sha256: $(awk '{ print $1 }' "$ARCHIVE.sha256")"
