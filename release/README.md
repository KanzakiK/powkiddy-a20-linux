# Powkiddy A20 Linux Runtime Bundle

## English

This bundle contains a prebuilt A20 Linux rootfs and boot files. It does not contain ROMs,
BIOS files, user saves, private keys, or Android partition images. No compiler and no source
build is required.

### Requirements

- A Powkiddy A20 with its original Android installation still present on eMMC.
- A blank TF card of at least 16 GB nominal capacity (about 14 GiB usable).
- A Linux or WSL host with `sfdisk`, `mkfs.vfat`, `mtools`, `e2fsprogs`, `zstd`, `tar`,
  `python3`, `openssl`, and standard coreutils.
- About 8 GiB of disk-backed scratch space (default `/var/tmp`; override with
  `--work-dir DIR`). Do not point this at a small tmpfs.
- Root privileges for the TF card device.

### Install On A Blank TF Card

1. Extract this archive and verify the outer `.sha256` file if one was published.
2. Confirm the target device with `lsblk`. All data on that device will be erased.
3. Review the layout without writing:

   ```sh
   sudo sh install-a20-tf.sh --target /dev/sdX --root-gb 32 --language zh-CN
   ```

4. Write the card. Without a credential option, the installer creates `lordos` with
   password `1234` and keeps the root password locked:

   ```sh
   sudo sh install-a20-tf.sh --target /dev/sdX --root-gb 32 \
     --language en-US --apply
   ```

   For key-only access, provide a public key instead:

   ```sh
   sudo sh install-a20-tf.sh --target /dev/sdX --root-gb 32 \
     --language en-US --ssh-key ~/.ssh/id_ed25519.pub --apply
   ```

   A custom root password hash can be used with
   `--root-password-hash-file /path/to/root.hash`.

The installer creates one FAT32 partition labelled `TF` and one ext4 partition labelled
`armbian-rootfs`. On larger cards, `--root-gb` chooses the rootfs size and the rest stays
available for `/roms`. On cards without enough room for that choice, it uses a 512 MiB boot/ROM
partition and gives the remaining space to rootfs. The selected interface language is written
into the extracted rootfs before the ext4 filesystem is created.

### Prepare Original Android Boot

Writing the TF card does not change eMMC. With the board in its original Android system and
root ADB available, run the bundled tool first as a dry run:

```sh
python3 platform/android-boot/provision-a20-android.py \
  --work-dir "$HOME/a20-provision" \
  --uboot out/u-boot/uboot-v13-padded.bin
```

Review the generated env backup, chain image, and U-Boot checksum. Only with explicit write
authorization run the same command with `--apply --install-guard`. The tool backs up and reads
back the touched Android env region. It does not overwrite BL2, BL31, or unrelated eMMC
partitions.

### First Boot And Language

The A20 exposes USB NCM at `192.168.42.1`. With the default credential mode, log in as `lordos`
with password `1234`; `sudo` uses the same password. Root password SSH stays locked by default.
Change the default password before enabling Wi-Fi or exposing the device on a shared network.
The default interface language is `zh-CN` unless `--language en-US` was used.

At runtime, switch between `zh-CN` and `en-US` from either:

- ES-DE: the `A20 System` entry named `toggle-language.sh`.
- LordOS: the `Switch Language` launcher.

The switch is refused while a game is running. The supervisor stops the current frontend,
updates all managed language settings, and restarts the same frontend in the selected language.

### Safety And Licenses

The installer is destructive to the selected target device and refuses mounted targets. Keep
the original Android eMMC untouched and retain your 128 GB reference backup before testing a
new card. A20-original scripts and platform userspace are MIT licensed; third-party components
remain under their upstream licenses. Public source repositories are listed in the main
project README and component metadata. The complete FBNeo license text is bundled at
`metadata/licenses/third-party/FBNeo-LICENSE.txt`; FBNeo permits non-commercial redistribution
only and requires source changes to be published.

## 中文

本发布包提供预先构建好的 A20 Linux rootfs 和启动文件，不包含 ROM、BIOS、用户存档、私钥或
Android 分区镜像。用户不需要安装交叉编译器，也不需要从源码执行构建。

### 环境要求

- 仍保留原厂 Android eMMC 的 Powkiddy A20。
- 一张至少 16 GB 标称容量的空白 TF 卡（实际可用约 14 GiB 以上）。
- Linux 或 WSL 主机，并安装 `sfdisk`、`mkfs.vfat`、`mtools`、`e2fsprogs`、`zstd`、
  `tar`、`python3`、`openssl` 和标准 coreutils。
- 约 8 GiB 的磁盘临时空间。默认使用 `/var/tmp`，可用 `--work-dir DIR` 指定；
  不要把临时目录放在容量较小的 tmpfs 上。
- 对目标 TF 卡块设备具有 root 权限。

### 写入空白 TF 卡

1. 解压本包；如果外侧还发布了 `.sha256` 文件，先校验压缩包。
2. 用 `lsblk` 确认目标设备。写入会清空该设备上的全部数据。
3. 先只查看布局，不写入：

   ```sh
   sudo sh install-a20-tf.sh --target /dev/sdX --root-gb 32 --language zh-CN
   ```

4. 写入卡片。不提供凭据参数时，安装器创建本地用户 `lordos`、默认密码为 `1234`，
   同时保持 root 密码锁定：

   ```sh
   sudo sh install-a20-tf.sh --target /dev/sdX --root-gb 32 \
     --language en-US --apply
   ```

   如只使用密钥登录，可提供 SSH 公钥：

   ```sh
   sudo sh install-a20-tf.sh --target /dev/sdX --root-gb 32 \
     --language en-US --ssh-key ~/.ssh/id_ed25519.pub --apply
   ```

   也可以使用 `--root-password-hash-file /path/to/root.hash` 提供自定义 root 密码哈希。

安装器会建立一个标签为 `TF` 的 FAT32 分区和一个标签为 `armbian-rootfs` 的 ext4 分区。大容量卡
由 `--root-gb` 决定 rootfs 大小，其余空间保留给 `/roms`。容量不足以容纳指定大小时，安装器使用
512 MiB 的启动/ROM 分区，把其余空间全部交给 rootfs。所选界面语言会在创建 ext4 文件系统前写入
解压后的 rootfs。

### 准备原厂 Android 启动链

写入 TF 卡不会改动 eMMC。在原厂 Android 中开启 root ADB 后，先运行随包工具做 dry-run：

```sh
python3 platform/android-boot/provision-a20-android.py \
  --work-dir "$HOME/a20-provision" \
  --uboot out/u-boot/uboot-v13-padded.bin
```

核对生成的 env 备份、链式镜像和 U-Boot 校验值。只有得到明确的写入授权后，才在同一命令上追加
`--apply --install-guard`。工具会备份并回读所修改的 Android env 区域，不覆盖 BL2、BL31 或无关
eMMC 分区。

### 首次启动与语言

A20 通过 USB NCM 提供 `192.168.42.1`。默认凭据模式下，用 `lordos` 和密码 `1234` 登录，
`sudo` 使用同一密码；root 密码 SSH 默认保持锁定。启用 Wi-Fi 或把设备接入共享网络前，应修改
默认密码。未指定 `--language en-US` 时默认界面语言为 `zh-CN`。

运行时可以从以下两个入口在 `zh-CN` 与 `en-US` 之间切换：

- ES-DE：`A20 系统` 下的 `toggle-language.sh` 项。
- LordOS：`切换语言` 启动器。

游戏运行期间会拒绝切换。supervisor 会停止当前前端，更新所有受管语言配置，再用所选语言重新启动
原前端。

### 安全与许可证

安装器会破坏性清空选定目标设备，并拒绝已挂载的目标。测试新卡时应保持原厂 Android eMMC 不变，
并保留 128 GB 参考卡备份。A20 原创脚本与平台 userspace 使用 MIT；第三方组件继续遵循各自上游
许可证，公开源码位置见主项目 README 和组件元数据。完整 FBNeo 许可证随包放在
`metadata/licenses/third-party/FBNeo-LICENSE.txt`；FBNeo 只允许非商业分发，并要求公开源码修改。
