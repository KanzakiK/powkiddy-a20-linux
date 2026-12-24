# Powkiddy A20 Linux

面向 Powkiddy A20（Amlogic S905D3/SM1，2 GB RAM）的可重建 Linux 集成仓库。目标是从
“仍有原厂 Android 的 A20 + 空白 TF 卡”出发，重建主线 U-Boot、Armbian/Debian、LordOS、
ES-DE/Cage、Wiliwili、模拟器和 A20 板级适配。

## 当前覆盖

- 主线 U-Boot v13：A20 启动菜单、输入和 AXP209 适配。
- 主线 Linux `6.18.66-ophub`：ST7701S DSI、HDMI/OSD2、CPU OPP、GPIO/AXP209、Wi-Fi/Bluetooth
  和媒体模块适配。
- Armbian/Debian Trixie rootfs：固件、服务、账号组、串口/USB gadget 和首次登录路径。
- LordOS、Cage、ES-DE、RetroArch、Wiliwili。
- 源码固定的 Flycast、Mupen64Plus-Next、PPSSPP 核心；未改动的 libretro 核心直接使用固定上游
  buildbot 二进制，不在默认构建中重编。
- A20 电源/视频/音频/UI supervisor、手柄输入、前端切换、Wi-Fi 首启恢复和系统维护脚本。
- 原厂 Android 侧 eMMC env 链式启动配置工具与 `/vendor` 启动保护守卫。

## 仓库结构

- `platform/`：A20 自有脚本、服务、rootfs overlay、固件、输入/电源/显示适配和 Android 启动工具。
- `build/`：固定源码构建、rootfs 装配、镜像生成、写卡和组件校验。
- `components/`：固定提交的子模块。被修改的 9 个开源组件各有独立 A20 私有子仓库，总仓库直接锁定
  A20 提交；构建时由 `git archive HEAD` 导出，不维护顺序补丁队列。
- `configs/`、`manifests/`：内核/DTS/rootfs 配置和组件、工具及预编译核心锁定。
- `tests/`：rootfs、运行时动态库、Wiliwili、Android 引导和镜像静态检查。
- `docs/repository/`：建仓状态、完整重建流程和静态对比报告。

## 构建

在 WSL 中执行：

```sh
git clone https://github.com/KanzakiK/powkiddy-a20-linux.git
cd powkiddy-a20-linux
git submodule update --init --depth 1
sh build/init-submodules.sh
sh build/check-components.sh

sudo env A20_BUILD_ROOT=/home/liufe/.cache/a20-build \
  A20_ARTIFACT_ROOT="$PWD/out" \
  A20_AUTHORIZED_KEYS_FILE=/mnt/c/Users/liufe/.ssh/id_ed25519.pub \
  build/build-all.sh
```

`A20_AUTHORIZED_KEYS_FILE` 必须是公钥文件，用于写入 root 和 lordos 的 `authorized_keys`。也可用
`A20_ROOT_PASSWORD_HASH_FILE` 提供 crypt(3) 密码哈希。不要把私钥、明文密码或设备专属 env 备份提交
到 Git。

详细环境、组件构建和校验步骤见 [完整重建流程](docs/repository/完整重建流程.md)。

## 写入空白 TF 卡

`build/write-sdcard.sh` 默认只打印计划，不写设备。先确认目标块设备，再单独授权并使用 `--apply`：

```sh
sudo sh build/write-sdcard.sh --target /dev/sdX --root-gb 32
sudo sh build/write-sdcard.sh --target /dev/sdX --root-gb 32 --apply
```

也可以在原厂 Android 上运行 `platform/android-boot/provision-a20-android.py` 准备链式启动 env；
该工具默认 dry-run，`--apply --install-guard` 会写 eMMC env 并安装 `/vendor` 守卫，必须在确认设备、
备份和授权后单独执行。不要覆盖 eMMC 中的原厂 BL2/BL31 和无关分区。

## 验证与状态

- [建仓与重建状态](docs/repository/建仓状态-20261223.md)
- [板端与镜像静态对比报告](docs/repository/静态对比报告-20261224.md)
- [完整重建流程](docs/repository/完整重建流程.md)
- [组件账本](inventory/A20-Git建仓组件账本-20261223.md)

当前仓库仍处于私有备份阶段。公开前需要确定根项目和各子仓库许可证，完成密钥、个人信息、厂商资产和
Release 再分发审计，并把私有子模块引用改成适合公开访问的形式。原厂分区备份、ROM/BIOS、个人配置、
完整设备日志和设备专属 env 不进入普通 Git。
