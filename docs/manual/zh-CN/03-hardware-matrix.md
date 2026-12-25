# 硬件适配矩阵与限制

[目录](README.md) | [上一章：安装与启动](02-install-and-first-boot.md) | [下一章：前端与输入](04-ui-input-power.md)

本矩阵对应当前干净运行包，列出已验证能力和仍存在的限制，不代表支持其他
未列出的板卡，也不代表已经替代原厂 Android。

| 子系统 | 状态 | 当前说明与限制 |
|---|---|---|
| 目标板卡 | 支持 | Powkiddy A20，Amlogic S905D3/SM1，2 GB RAM；原厂 Android 保留在 eMMC，Linux 从 TF 卡运行。 |
| 启动链 | 支持 | 原厂 env 和一次性标志从 eMMC 预留区链式加载主线 U-Boot v13。`/roms/uEnv.txt` 选择 Linux 镜像和 DTB。 |
| U-Boot 显示 | 有限 | 主线启动菜单可通过 HDMI 和 UART 串口操作；内置 DSI 没有图形 U-Boot 菜单。 |
| CPU | 支持 | 四核 Cortex-A55，保留 1.0 至 1.8 GHz 七档 OPP；不稳定的 1.908 GHz 已移除。`schedutil` 限速为 100 ms。 |
| GPU | 支持 | Mali-G31 通过 Panfrost 提供 EGL/OpenGL ES 合成；PanVK 通过环境变量启用，仅供能够使用实验性 Mali Vulkan 路径的程序。 |
| 内存与交换 | 支持 | 2 GB RAM，约 1 GiB zstd zram 和 2 GiB swapfile。 |
| 内置屏 | 支持 | ST7701S DSI，640x480，PWM 背光。启用阶段先走稳定 RGB666，再在末尾切到 24-bit。 |
| HDMI | 支持 | 按 EDID 选择模式，最高 1080p；HDMI 音频使用 ELD；OSD2 硬件光标由 supervisor 管理。 |
| DSI/HDMI 切换 | 支持 | DSI 与 HDMI 共享唯一 CRTC，互斥显示。热插拔和软件 connector 重探由 supervisor 处理。 |
| HDMI 熄屏 | 有限 | 当前用全屏黑色 Wayland 覆盖层并临时静音，不等同于物理 HDMI connector 的真正 DPMS 关断。 |
| 音频 | 支持 | 每一路物理 PCM 由唯一的 ALSA dmix 持有；PipeWire 提供静态 `a20-hdmi-dmix` 和 `a20-analog-dmix` sink。路由优先级为耳机、有效 ELD 的 HDMI、扬声器。 |
| 音量 | 支持 | 物理音量/静音键经 supervisor 控制当前路由，并保存各路音量与静音状态。另加 +3 dB 软件前级，过高电平素材可能削波。 |
| Wi-Fi | 支持，偶有日志噪声 | Broadcom BCM4345，已验证 5 GHz 扫描和连接。`a20-wifi-rebind.service` 会恢复首启偶发的 SDIO 探测失败；接口恢复前内核可能仍打印 `-84`。 |
| Bluetooth | 支持 | Broadcom BCM4345C5 的 `hci0` 可进入 `UP RUNNING`；具体音频/输入协议仍取决于所选 BlueZ/PipeWire 软件栈。 |
| USB NCM 与 SSH | 支持 | CDC-ACM/NCM gadget 提供固定 USB 网卡地址 `192.168.42.1`。 |
| USB OTG Host | 未打通 | 主线 Host 枚举仍不可用。USB role 应保持 device/NCM；`a20-usb-mode` 只是实验诊断工具，不是受支持的 Host 开关。 |
| 电源与电池 | 支持 | AXP209 电量/充电状态、输入限流初始化、充电显示和电源键手势均已接入。 |
| 休眠 | 不支持 | 内核 suspend/hibernate 目标已被屏蔽；熄屏和低功耗主要依赖用户态覆盖层及可用的 DPMS 路径。 |
| 存储 | 支持 | p1 为 FAT32 `TF`，挂载 `/roms`；p2 为 ext4 `armbian-rootfs`，挂载 `/`。 |
| 输入 | 支持 | 13 个 GPIO 键、5 个 ADC 键和一个 SARADC 摇杆。物理输入合成一个标准虚拟 Xbox 360 手柄；音量、静音和电源保留在系统键设备。 |
| H.264/HEVC 解码 | 支持 | 安装 `meson-vdec` 固件和模块，FFmpeg 的 H.264/HEVC 硬件解码已验证。 |
| H.264 编码 | 支持 | `amvenc_avc` 已验证。 |
| HEVC 编码 | 默认停用 | `amvenc_hevc` 有已知内核 oops/卡死，模块保留但不默认加载。 |
| 扬声器路径 | 支持 | 当前 A20 mixer 与 `a20-spk-ctl` 路径可驱动扬声器和耳机；AD82584F 未确认，也不是当前路径的前提。 |
| Fastboot 刷写 | 不支持 | U-Boot 保留诊断用 fastboot 选项，但 bulk-out 刷写不是受支持路径；救援仍走原厂 Android/Amlogic 流程。 |

## 重要限制

HDMI 插着时通过，不等于完成显示验证。修改内核或 DTB 时，仍需要同时验证无 HDMI
的 DSI-only 热重启和无 HDMI 物理断电冷启动；单 CRTC 和面板上电时序对这两个场景
很敏感。

当前镜像针对单一板卡和单一输入组合调校。增加 USB Hub、更换面板、改 PMIC 路径或
调整内核配置都可能需要重新做板级适配，应按仓库文档中的备份、回滚和证据规则验证。
