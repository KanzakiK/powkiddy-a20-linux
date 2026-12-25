# 安装、启动与默认登录

[目录](README.md) | [上一章：系统概览](01-overview.md) | [下一章：硬件适配矩阵](03-hardware-matrix.md)

安装预构建运行包不需要编译器。从
<https://github.com/KanzakiK/powkiddy-a20-linux/releases/latest> 下载最新
归档及同名 `.sha256` 文件。

## 环境要求与安全事项

- 仍保留原厂 Android eMMC 的 Powkiddy A20。
- 一张至少 16 GB 标称容量的空白 TF 卡。
- Linux 或 WSL，并安装 `sfdisk`、`mkfs.vfat`、`mtools`、`e2fsprogs`、
  `zstd`、`tar`、`python3`、`openssl` 和标准 coreutils。
- 约 8 GiB 的磁盘临时空间，不要指向容量很小的 tmpfs。
- 明确确认目标块设备；写卡会清空整张卡。

替换正在使用的系统前，请保留一张可用卡或分区备份。安装器拒绝写入已挂载设备，
并且不传 `--apply` 时只显示布局，不写卡。

## 写入 TF 卡

先校验下载的归档并解压，再用 `lsblk` 确认目标设备。大容量卡通常选择 32 GiB
rootfs，剩余空间留给 FAT32 的 `/roms`：

```sh
sudo sh install-a20-tf.sh --target /dev/sdX \
  --root-gb 32 --language zh-CN
```

检查输出的分区布局。只有确认 `/dev/sdX` 无误后才写卡：

```sh
sudo sh install-a20-tf.sh --target /dev/sdX \
  --root-gb 32 --language en-US --apply
```

未提供凭据参数时，安装器创建 `lordos`、默认密码 `1234`，保持 root 密码锁定，
`sudo` 使用 `lordos` 密码。它还支持：

- `--ssh-key ~/.ssh/id_ed25519.pub`：安装 SSH 公钥。
- `--root-password-hash-file /path/to/hash`：提供预生成的 root 密码哈希。
- `--language zh-CN` 或 `--language en-US`：设置首次启动的受管语言。

小容量卡会自动回退到 512 MiB 启动/ROM 分区。所有布局只创建标签为 `TF` 的
FAT32 分区和标签为 `armbian-rootfs` 的 ext4 分区。

## 准备 Android 启动链

写 TF 卡不会改动 eMMC。在原厂 Android 中开启 root ADB 后，先运行 Android 引导
工具做 dry-run：

```sh
python3 platform/android-boot/provision-a20-android.py \
  --work-dir "$HOME/a20-provision" \
  --uboot out/u-boot/uboot-v13-padded.bin
```

dry-run 只读取设备自己的 `/dev/block/env`、生成链式环境，不写设备。核对生成的
文件和 U-Boot 校验值后，只有明确授权时才执行写入：

```sh
python3 platform/android-boot/provision-a20-android.py \
  --work-dir "$HOME/a20-provision" \
  --uboot out/u-boot/uboot-v13-padded.bin \
  --apply --install-guard
```

该操作只写 Android env 区域和预留的主线 U-Boot 区域，随即读回校验，并把保护
脚本安装到 `/vendor`。它不会覆盖 BL2、BL31 或无关 Android 分区。

如果设备已有正确的 env 和 U-Boot，只更新保护脚本时使用
`--apply --install-guard --guard-only`。

链式逻辑使用三种一次性状态：

| 一次性值 | 下次启动目标 |
|---|---|
| `0x42` | 原厂 Android |
| `0x43` | 原厂 Amlogic USB 烧录 |
| 不存在、清零或其他值 | 从 TF 卡加载主线 U-Boot |

保护脚本只在链式 `bootcmd` 缺失时恢复，不按整块 env 的固定哈希比较。

## 首次启动

默认前台是 ES-DE，supervisor 会自动选择 HDMI 或内置 DSI。USB NCM 地址为
`192.168.42.1`。

默认访问方式：

| 凭据 | 默认值 |
|---|---|
| 本地与 SSH 登录 | `lordos` |
| 密码 | `1234` |
| `sudo` | 使用 `lordos` 密码 |
| root SSH 密码 | 锁定 |

LordOS 用户配置为桌面自动登录，但这不会删除操作系统账号密码，也不会设置 root
密码。接入不可信 Wi-Fi 前先修改密码：

```sh
passwd
```

PC 侧通过 USB NCM 连接：

```sh
ssh lordos@192.168.42.1
```

PC 侧接口需要处于 `192.168.42.0/24` 网段，板端地址固定为 `192.168.42.1`。

## 初始语言

除非安装时传入 `--language en-US`，默认界面语言为 `zh-CN`。镜像同时安装两种语言，
之后可以直接切换，不需要重新写卡。详见
[前端、输入、电源与语言](04-ui-input-power.md)。
