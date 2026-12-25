# 前端、输入、电源与语言

[目录](README.md) | [上一章：硬件适配矩阵](03-hardware-matrix.md) | [下一章：游戏与核心](05-games-and-cores.md)

## ES-DE 与 LordOS

`a20-stated` 同时管理两个前端，切换前会先完整停止当前会话，再启动目标会话。
不要手动同时启动 Cage、ES-DE 和 LordOS。

可用以下入口切换：

- ES-DE：进入“A20 系统”，选择 `switch-to-lordos.sh`。
- LordOS：点击桌面的“切换到 ES-DE”图标。
- 终端：

```sh
sudo a20-state ui-switch lordos
sudo a20-state ui-switch es
```

默认前台是 ES-DE。LordOS Flow 会跳过首次主题风格选择，桌面保留 ES-DE 与
WiliWili 入口。

![LordOS Flow 桌面](../assets/images/lordos-flow.zh-CN.jpg)

*HDMI 输出下的 LordOS Flow 桌面，左侧有直接切换到 ES-DE 的图标。*

## 语言切换

界面支持简体中文（`zh-CN`）和英文（`en-US`）。同一受管状态会同步更新：

- 系统消息语言和 LordOS。
- ES-DE 应用/主题语言、抓取器语言和自定义系统显示名。
- RetroArch 的 `user_language`，包括 RGUI 中文字库。
- Wiliwili 语言。
- 手柄虚拟鼠标与策略通知文字。

可以使用任一可见入口：

- LordOS 启动器：“切换语言”。
- ES-DE：“A20 系统”中的 `toggle-language.sh`。
- 终端：`sudo a20-state locale zh-CN` 或 `sudo a20-state locale en-US`。

语言切换通过 supervisor 排队执行。游戏运行时不会切换，应先退出游戏。
supervisor 会停止当前前端、更新所有受管配置，再以新语言重新启动同一前端。

![英文 ES-DE 系统浏览页](../assets/images/es-de-system-browser.en-US.png)

*切换到英文后的同一 ES-DE 界面。*

## 物理按键与标准手柄

物理输入会合成一个标准虚拟 `Microsoft X-Box 360 pad`，使 SDL、RetroArch、
Flycast、PPSSPP、ES-DE 和 Wiliwili 将其识别为普通手柄：

- 正面按键映射为 A/B/X/Y。
- L1/R1 映射为 LB/RB。
- L2/R2 映射为模拟扳机轴。
- 方向键映射为 HAT 轴。
- Start、Select、Mode 保持标准含义。
- 单个摇杆映射为左摇杆。

音量、静音和电源保留在独立的 `A20 System Keys` 设备中，不会作为手柄按键送进
游戏。

## 虚拟鼠标

LordOS 中长按 `START` 约 1 秒进入虚拟鼠标模式，再次长按约 1 秒退出。只要屏幕
实际点亮，登录页和锁屏页也可以启用。ES-DE 或游戏中长按 `START` 仍是普通 Start。

| 操作 | 鼠标模式行为 |
|---|---|
| 左摇杆 | 移动指针 |
| A | 左键 |
| B | 右键 |
| Y | 中键 |
| 按住 X | 降速精准移动 |
| LB / RB | 滚轮上 / 下，支持重复 |
| LT / RT | Esc / Enter |
| 方向键 | 方向键 |
| 长按 START | 进入或退出鼠标模式 |

切换前端或打开电源菜单时，鼠标模式会自动释放。

## 电源键与电源菜单

- 短按（约 1.2 秒以内）：切换熄屏覆盖层。
- 长按（约 1.2 秒）：打开统一电源菜单。
- 菜单中：方向键选择，A 确认，B 取消。
- 菜单项：继续使用、重启、关机。

在 LordOS 登录页或锁屏页，如果 LordOS 自己已经熄屏，短按电源键会先唤醒 LordOS。
物理电源键若持续按住约 6 秒，AXP209 会执行软件无法撤销的硬件断电；看到菜单后
应立即松开。

![A20 电源菜单](../assets/images/power-menu.zh-CN.png)

*LordOS 与 Cage 共用的电源菜单。*

## 远程 uinput 服务

`a20-uinput.service` 监听 TCP `24801`，接受简单的逐行键盘/鼠标注入协议。
它没有认证，也没有加密。只在可信网络或开发时启用，不需要时可以关闭：

```sh
sudo systemctl disable --now a20-uinput.service
```

## 内置应用

Wiliwili 是当前镜像唯一专门为用户保留的通用应用，从 LordOS 桌面启动，使用虚拟
手柄和 supervisor 的音频路由。MusicBox 与 YesPlayMusic 不在当前干净发行包中。
