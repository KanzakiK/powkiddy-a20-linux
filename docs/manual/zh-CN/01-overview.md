# 系统概览与功能特色

[目录](README.md) | [下一章：安装、启动与默认登录](02-install-and-first-boot.md)

Powkiddy A20 Linux 保留 eMMC 上的原厂 Android，并从 TF 卡运行主线 Linux。
TF 卡由 FAT32 的 `/roms` 分区和 ext4 根文件系统组成。主线 U-Boot 以链式方式
加载，不替换原厂 BL2/BL31 启动阶段。

![ES-DE 系统浏览页](../assets/images/es-de-system-browser.zh-CN.png)

*A20 通过 HDMI 输出时，由 Cage 启动的 ES-DE 实机画面。*

## 产品范围

公开运行包整合了以下内容：

- 主线 U-Boot v13：A20 启动菜单、输入、AXP209 初始化，以及 Android/USB 烧录
  一次性分流标志。
- 主线 Linux `6.18.66-ophub`：A20 DTB、七档 CPU 频点、ST7701S DSI、HDMI、
  OSD2 硬件光标、AXP209 电量、Wi-Fi、Bluetooth 和可用的媒体模块。
- Debian Trixie/Armbian rootfs：约 1 GiB 的 zstd zram、2 GiB swapfile、
  USB NCM、NetworkManager、OpenSSH 和诊断工具。
- LordOS 0.8.10 与 Cage 下的 ES-DE 3.5。`a20-stated` 是显示、音频和前端切换的
  唯一状态管理者。
- RetroArch、13 个 libretro 核心、独立版 Flycast/PPSSPP，以及专门构建的
  Wiliwili SDL2 版本。
- 统一语言状态：一次切换会同步系统消息、LordOS、ES-DE、RetroArch RGUI、
  Wiliwili、ES-DE 系统显示名和手柄通知。
- 标准 Xbox 360 虚拟手柄、虚拟鼠标模式、TCP uinput 远程键鼠注入，以及
  LordOS/Cage 共用的 Wayland 电源菜单。
- 原厂 Android 侧的环境生成、`/vendor` 启动保护和链式环境工具，同时保留
  原厂 Android 启动路径。

## 界面结构

ES-DE 是默认前台。自定义的“A20 系统”分类里放着切回 LordOS 和切换语言的脚本；
游戏库则按 `/roms/games/download` 下的平台目录分类。

LordOS 是第二套完整桌面。默认 Flow 主题会跳过首次运行的主机风格选择。桌面保留
“切换到 ES-DE”和 WiliWili 图标，启动器里提供“切换语言”。

![简体中文 RetroArch RGUI](../assets/images/retroarch-rgui.zh-CN.jpg)

*RetroArch 使用 RGUI 菜单，并安装简体中文位图字体。*

## 包含与不包含

最新运行包包含预构建 rootfs、启动文件、U-Boot、TF 安装器和 Android 引导准备
工具。

运行包不包含 ROM、BIOS/固件转储、存档、私钥、Wi-Fi 凭据、个人配置或 Android
分区镜像。当前干净镜像也不默认包含 MusicBox、YesPlayMusic 或开发期使用的完整
Windows Android 修复工具箱；它们属于验证、备用或维护工具，不是默认发行应用。

## 发布方式

普通用户可以直接安装已发布的运行包，无需编译。总仓库和被修改的上游组件仓库
继续公开，用于可复现构建和按需维护。

`build/verify-change.py` 会按改动路径选择较小的构建与验证集合。完整组件重建只用于
发版或共享工具链变化。构建和发布流程见[仓库工作文档](../../repository/README.md)。
