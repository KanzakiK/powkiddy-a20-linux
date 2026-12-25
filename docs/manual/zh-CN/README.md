# Powkiddy A20 Linux 使用手册

[手册语言](../README.md) | [English version](../en/README.md)

本手册面向公开的 A20 Linux 预构建运行包，以及
`KanzakiK/powkiddy-a20-linux` 中维护的板级工具。

1. [系统概览与功能特色](01-overview.md)
2. [安装、启动与默认登录](02-install-and-first-boot.md)
3. [硬件适配矩阵与限制](03-hardware-matrix.md)
4. [前端、输入、电源与语言](04-ui-input-power.md)
5. [游戏添加、模拟器核心与存档](05-games-and-cores.md)
6. [统一 ROM 元数据管理](06-rom-metadata.md)
7. [维护、诊断与工具盘点](07-maintenance-and-tools.md)

从源码重建、干净装配、静态对比和发布包生成请看
[仓库工作文档](../../repository/README.md)。

## 快速信息

| 项目 | 默认值 |
|---|---|
| 系统账号 | `lordos` / `1234` |
| root 密码 | 默认锁定 |
| `sudo` 密码 | 使用 `lordos` 的密码 |
| 默认前端 | Cage 下的 ES-DE |
| 第二桌面 | LordOS 0.8.10，Flow 主题 |
| 界面语言 | `zh-CN` 与 `en-US` |
| ROM 根目录 | `/roms/games/download` |
| USB NCM 地址 | `192.168.42.1` |
| 虚拟鼠标 | LordOS 中长按 `START` 约 1 秒 |
| 电源菜单 | 长按电源键约 1.2 秒 |

![LordOS Flow 桌面](../assets/images/lordos-flow.zh-CN.jpg)

*LordOS Flow 桌面，左侧保留切换到 ES-DE 与 WiliWili 的入口。*
