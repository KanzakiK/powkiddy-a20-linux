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

`lordos.service`、PipeWire/WirePlumber 的 `lordos-*` 配置由 LordOS 上游包提供，不在本层重复维护。
