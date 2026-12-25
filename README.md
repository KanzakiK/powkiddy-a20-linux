# Powkiddy A20 Linux

[English](#english) | [中文](#中文)

## English

Reproducible Linux integration for the Powkiddy A20 (Amlogic S905D3/SM1,
2 GB RAM). Starting with the original Android installation and a blank TF card,
it rebuilds a bootable mainline U-Boot, Linux, Armbian/Debian, LordOS,
ES-DE/Cage, RetroArch/Wiliwili, emulator cores, and the A20 board integration.

### What It Provides

- Mainline U-Boot v13 with the A20 boot menu, input, and AXP209 integration.
- Mainline Linux `6.18.66-ophub` with ST7701S DSI, HDMI/OSD2, CPU OPP tables,
  GPIO, AXP209, Wi-Fi/Bluetooth, and media modules.
- An Armbian/Debian Trixie rootfs with firmware, services, account groups,
  USB NCM, and first-boot setup.
- LordOS, Cage, ES-DE, RetroArch, Wiliwili, and the A20 video/audio/UI
  supervisor.
- A single language state that updates LordOS, ES-DE, RetroArch, Wiliwili,
  ES-DE system names, and gamepad notifications.
- Reproducible U-Boot, kernel, rootfs, release-bundle, and TF-card installers.
- An Android-side utility to prepare the original eMMC boot environment and
  install the `/vendor` boot guard without replacing BL2/BL31 or unrelated
  Android partitions.

### Install Without Compiling

Download the latest prebuilt runtime bundle and its `.sha256` from
<https://github.com/KanzakiK/powkiddy-a20-linux/releases/latest>.

The archive contains a prebuilt rootfs, boot files, U-Boot, Android boot
preparation tools, and `install-a20-tf.sh`. It does not contain ROMs, BIOS
files, user saves, private keys, or Android partition images.

Default login is `lordos` / `1234`; the root password stays locked. Change the
default password before enabling Wi-Fi on an untrusted network. The installer
supports `--language en-US`, or `zh-CN` by default, and optionally `--ssh-key`
or `--root-password-hash-file`. `--root-gb` selects the ext4 rootfs size on
larger cards; small nominal 16 GB cards use the automatic fallback layout.
Writing a card is destructive and requires `--apply`.

See [docs/repository/完整重建流程.md](docs/repository/完整重建流程.md) and the
bundle `README.md` for Android boot preparation, installation, first login,
language selection, expansion, and recovery.

### Repository Layout

- `platform/`: A20 platform code, services, rootfs overlay, input/power/display
  adaptation, firmware, and Android boot tools.
- `build/`: pinned-source builds, rootfs assembly, release packaging, card
  imaging, and component checks.
- `components/`: pinned submodules. The nine modified upstream projects use
  separate public `KanzakiK/a20-*` repositories pinned directly by commit.
- `configs/`, `manifests/`, `inventory/`: kernel/DTS/rootfs configuration,
  upstream locks, and the component ledger.
- `tests/`, `docs/repository/`: offline checks, reversible live acceptance,
  static comparisons, reconstruction instructions, and validation records.
- `release/`, `LICENSES/`: distributor script, documentation, and license
  texts/scope.

### Build From Source

Run in WSL/Linux:

```sh
git clone https://github.com/KanzakiK/powkiddy-a20-linux.git
cd powkiddy-a20-linux
git submodule update --init --depth 1
sh build/init-submodules.sh
sh build/check-components.sh

sudo env A20_BUILD_ROOT="$HOME/.cache/a20-build" \
  A20_ARTIFACT_ROOT="$PWD/out" \
  A20_AUTHORIZED_KEYS_FILE=/path/to/id_ed25519.pub \
  build/build-all.sh
```

Set either `A20_AUTHORIZED_KEYS_FILE` or `A20_ROOT_PASSWORD_HASH_FILE`; never
commit private keys, plaintext passwords, ROMs, or device-specific env dumps.
For development, `python3 build/verify-change.py` selects the smallest build
and validation closure for changed paths. Full component rebuilds are reserved
for release or shared toolchain changes.

See [docs/repository/完整重建流程.md](docs/repository/完整重建流程.md) for the
complete cross-compilation, assembly, verification, and card-writing procedure.

### Verification

- [Build and reconstruction status](docs/repository/建仓状态-20261223.md)
- [Complete reconstruction guide](docs/repository/完整重建流程.md)
- [Static comparison and runtime evidence](docs/repository/静态对比报告-20261224.md)
- [Automated scenario matrix](docs/repository/自动化场景矩阵-20261225.md)
- [Component ledger](inventory/A20-Git建仓组件账本-20261223.md)

### License

A20-original scripts, platform userspace code, build/test tooling, and
documentation are MIT licensed. Modified upstream components retain their
upstream licenses. A20 kernel modules use GPL-compatible licenses. FBNeo is
distributed under its separate non-commercial license and requires its complete
license text and public source changes. See [LICENSES/README.md](LICENSES/README.md).

## 中文

面向 Powkiddy A20（Amlogic S905D3/SM1、2 GB RAM）的可重建 Linux 集成仓库。
从仍保留原厂 Android 的 A20 和空白 TF 卡出发，可重建主线 U-Boot、主线
Linux、Armbian/Debian、LordOS、ES-DE/Cage、RetroArch/Wiliwili、模拟器核心与
A20 板级适配。

### 当前覆盖

- 主线 U-Boot v13：A20 启动菜单、输入和 AXP209 适配。
- 主线 Linux `6.18.66-ophub`：ST7701S DSI、HDMI/OSD2、CPU OPP、GPIO、
  AXP209、Wi-Fi/Bluetooth 和媒体模块适配。
- Armbian/Debian Trixie rootfs：固件、服务、账号组、USB NCM 和首次启动配置。
- LordOS、Cage、ES-DE、RetroArch、Wiliwili，以及 A20 视频/音频/UI supervisor。
- 统一语言入口会同步 LordOS、ES-DE、RetroArch、Wiliwili、ES-DE 系统显示名和
  手柄通知。
- 可复现的 U-Boot、内核、rootfs、Release 运行包和 TF 卡安装工具。
- 原厂 Android 侧 eMMC 启动环境工具与 `/vendor` 启动保护守卫；不覆盖
  BL2/BL31 和无关 Android 分区。

### 无需编译直接安装

从 <https://github.com/KanzakiK/powkiddy-a20-linux/releases/latest> 下载最新预构建
运行包及同名 `.sha256`。

压缩包包含预构建 rootfs、启动文件、U-Boot、Android 引导准备工具和
`install-a20-tf.sh`，不包含 ROM、BIOS、用户存档、私钥或 Android 分区镜像。

默认登录为 `lordos` / `1234`，root 密码保持锁定；在不可信网络启用 Wi-Fi 前应先
修改默认密码。安装器默认语言为 `zh-CN`，可用 `--language en-US` 切换，也可提供
`--ssh-key` 或 `--root-password-hash-file`。大容量卡用 `--root-gb` 选择 ext4
rootfs 大小；标称 16 GB 小卡自动使用回退布局。写卡是破坏性操作，必须显式传入
`--apply`。

Android 引导准备、安装、首次登录、语言选择、扩容和恢复步骤见
[docs/repository/完整重建流程.md](docs/repository/完整重建流程.md) 与包内 `README.md`。

### 仓库结构

- `platform/`：A20 平台代码、服务、rootfs overlay、输入/电源/显示适配、固件和
  Android 启动工具。
- `build/`：固定源码构建、rootfs 装配、发布打包、写卡和组件检查。
- `components/`：固定提交的子模块。9 个被修改的上游项目各自保存在公开的
  `KanzakiK/a20-*` 仓库中，总仓库按提交直接锁定。
- `configs/`、`manifests/`、`inventory/`：内核、DTS、rootfs 配置、上游锁定和组件账本。
- `tests/`、`docs/repository/`：离线测试、可恢复实机验收、静态对比、重建说明和验证记录。
- `release/`、`LICENSES/`：安装脚本文档、许可证文本与适用范围。

### 从源码构建

在 WSL/Linux 中执行：

```sh
git clone https://github.com/KanzakiK/powkiddy-a20-linux.git
cd powkiddy-a20-linux
git submodule update --init --depth 1
sh build/init-submodules.sh
sh build/check-components.sh

sudo env A20_BUILD_ROOT="$HOME/.cache/a20-build" \
  A20_ARTIFACT_ROOT="$PWD/out" \
  A20_AUTHORIZED_KEYS_FILE=/path/to/id_ed25519.pub \
  build/build-all.sh
```

必须设置 `A20_AUTHORIZED_KEYS_FILE` 或 `A20_ROOT_PASSWORD_HASH_FILE` 之一；不要提交
私钥、明文密码、ROM 或设备专属 env 备份。日常开发运行
`python3 build/verify-change.py` 按改动路径选择最小构建与验证闭包；完整组件重编只用于
发布或共享工具链变化。

交叉编译、装配、验证和写卡全流程见
[docs/repository/完整重建流程.md](docs/repository/完整重建流程.md)。

### 验证资料

- [建仓与重建状态](docs/repository/建仓状态-20261223.md)
- [完整重建流程](docs/repository/完整重建流程.md)
- [静态对比与运行证据](docs/repository/静态对比报告-20261224.md)
- [自动化场景矩阵](docs/repository/自动化场景矩阵-20261225.md)
- [组件账本](inventory/A20-Git建仓组件账本-20261223.md)

### 许可证

A20 原创脚本、平台 userspace 源码、构建/测试工具和文档使用 MIT；修改过的上游组件保留
各自上游许可证；A20 自研内核模块使用 GPL 兼容许可证。FBNeo 使用单独的非商业许可证，
分发时必须附带完整许可证文本并公开源码修改。详见 [LICENSES/README.md](LICENSES/README.md)。
