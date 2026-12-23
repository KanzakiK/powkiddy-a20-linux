# A20 rootfs overlay

本目录保存 A20 相对 Armbian/LordOS 安装结果必须覆盖的配置，按目标根路径组织。

当前包含：

- ALSA dmix + softvol 基础配置和 PipeWire 两个静态 sink
- WirePlumber 禁用物理声卡枚举
- A20 AXP209/编解码/扬声器模块加载与依赖顺序
- Broadcom WiFi 参数
- 屏蔽不存在的 `drivetemp`、启用 zram
- A20 输入设备 udev 规则
- LordOS 的 A20 自动登录、cgroup、GPU/PanVK drop-in
- 板端保留的 etnaviv/KVM udev 调整
- RetroArch 启动、GLES、静态音频配置和手柄自动映射
- Flycast standalone 配置及 Flycast/Mupen64Plus-Next/PPSSPP 三份基础核心优化选项

个人存档、即时存档、历史记录、金手指、截图、BIOS/ROM、Per-game `.opt` 和
RetroArch keychain 文件不属于基础系统镜像。

ES-DE 层只保留 A20 系统定义、界面设置和“切换回 LordOS”脚本；游戏列表、
下载媒体、个人收藏、日志和存档由用户数据层生成，不进入系统基础配置。

`lordos.service`、PipeWire/WirePlumber 的 `lordos-*` 配置由 LordOS 上游包提供，不在本层重复维护。
