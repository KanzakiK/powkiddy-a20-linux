# 维护、诊断与工具盘点

[目录](README.md) | [上一章：统一 ROM 元数据](06-rom-metadata.md)

## 状态与控制

`a20-stated` 提供正常控制接口。由于控制 socket 有权限限制，大多数命令需要
`sudo`：

```sh
sudo a20-state status
sudo a20-state status --json
sudo a20-state ui-switch es
sudo a20-state ui-switch lordos
sudo a20-state locale zh-CN
sudo a20-state locale en-US
sudo a20-state power-menu open
sudo a20-state power-menu close
```

`a20-locale status` 只读。安装器在离线 rootfs 上使用 `a20-locale set`；运行中的
系统应使用 `a20-state locale`，由 supervisor 安全停止并重启前端。

当前常驻与按需单元：

| 单元 | 作用 |
|---|---|
| `a20-stated.service` | 显示、音频、电源和前端状态机 |
| `a20-gamepad.service` | 标准手柄、系统键、虚拟鼠标和电源手势 |
| `a20-uinput.service` | TCP 24801 键鼠注入 |
| `a20-cpufreq-schedutil.service` | 设置 100 ms `schedutil` 限速 |
| `a20-zram.service` | 配置 zram |
| `a20-wifi-rebind.service` | 恢复首启 SDIO Wi-Fi 探测 |
| `a20-cage.service` | Cage + ES-DE 会话，按需启动 |
| `lordos.service` | LordOS 会话，按需启动 |

`a20-es-de.service`、`a20-cpufreq-axp209.service` 和 `a20-battery.service`
是保留的回退路径，默认 disabled；`a20-keytest.service` 是诊断单元，默认 disabled。

## 网络与安全

USB NCM 地址为 `192.168.42.1`。Wi-Fi 由 NetworkManager 管理，可在桌面配置或使用
`nmcli`；Bluetooth 由 BlueZ 管理，可用 `bluetoothctl`。

接入不可信网络前先修改默认 `lordos` 密码：

```sh
passwd
```

root 密码默认锁定。不要为了复制游戏而解锁 root SSH；按游戏章节使用 `scp` 上传到
`/tmp` 再用 `sudo mv`，或者直接拔卡在 PC 上复制。

TCP 24801 注入服务没有认证。不需要远程输入时应关闭：

```sh
sudo systemctl disable --now a20-uinput.service
```

## 日志与健康检查

常用检查命令：

```sh
sudo a20-state status
sudo journalctl -u a20-stated -b --no-pager
sudo journalctl -u a20-gamepad -b --no-pager
sudo journalctl -u a20-uinput -b --no-pager
sudo journalctl -u a20-wifi-rebind -b --no-pager
```

应用日志：

| 程序 | 日志 |
|---|---|
| ES-DE | `/home/lordos/ES-DE/logs/es_log.txt` |
| RetroArch | `/home/lordos/.config/retroarch/logs/retroarch.log` |
| supervisor | `/run/a20/a20-stated.log` 及 systemd journal |

先看 supervisor 状态，可以最快确认显示路由、音频路由、前台和电源状态的实际归属。
正常桌面应出现 `frontend=es` 或 `frontend=lordos`、与之匹配的 `route`，以及
`desktop_ready=True`。

## 备份与更新

当前没有原地 OTA 更新器。受支持的更新方式是：

1. 把经过校验的运行包写到备用 TF 卡并先测试。
2. 备份当前卡或 p2 rootfs 与启动配置，再换卡。
3. 修改源码时走仓库的验证与发布流程。

不要在未保存旧启动文件和回滚路径的情况下，直接把新内核、DTB 或 U-Boot 覆盖到
工作卡。源码改动可先用
[`build/verify-change.py`](../../../build/verify-change.py) 选择最小构建集合；完整
重建流程见[完整重建流程](../../repository/完整重建流程.md)，并非每次修改都要重编
所有组件。

## Android 启动保护

`platform/android-boot/` 下的工具负责防止后续 Android 启动覆盖链式 `bootcmd`。
它与 Linux rootfs 分开：

- `build-env.py`：从真实设备备份生成 64 KiB 链式环境。
- `provision-a20-android.py`：默认 dry-run，备份 env，只有 `--apply` 才写入，并在
  写入后逐字节回读。
- `a20-env-guard.sh` 与 `a20_env_guard.rc`：由 `--install-guard` 安装到 `/vendor`。
- `--guard-only`：只更新保护资产，不改写 env 或 U-Boot 区域。

这些工具不会把 Android 镜像或完整 eMMC 备份写进 Git。设备专属备份应留在仓库之外。

## 工具盘点

| 工具 | 位置 | 作用 | 是否在运行镜像中 |
|---|---|---|---|
| `a20-stated` | `platform/supervisor/` | 视频/音频/UI/电源与安全切换的唯一状态机 | 是 |
| `a20-state` | `platform/supervisor/` | supervisor 状态查询与控制 CLI | 是 |
| `a20-frontend-switch` | `platform/wrappers/` | 桌面图标调用的前端切换包装器 | 是 |
| `a20-locale-switch` | `platform/wrappers/` | 安全语言切换请求包装器 | 是 |
| `a20-system-action` | `platform/wrappers/` | 固定 reboot/poweroff 请求包装器 | 是 |
| `a20-retroarch` / `retroarch` | `platform/wrappers/` | 选择 A20 RetroArch 配置、音频与核心层 | 是 |
| `a20-flycast` / `a20-ppsspp` | `platform/wrappers/` | 在 Wayland 会话中启动独立版模拟器 | 是 |
| `a20-locale` | `platform/scripts/` | supervisor 与安装器共用的原子语言状态后端 | 是 |
| `a20-gamepad-std.py` | `platform/input/` | 标准 Xbox 360 手柄、虚拟鼠标与策略按键处理 | 是 |
| `a20-uinput-server.py` | `platform/input/` | TCP 24801 键盘/鼠标注入 | 是 |
| `a20-power-overlay` | `platform/power-overlay/` | LordOS/Cage 共用的继续/重启/关机菜单 | 是 |
| `a20-wifi-rebind` | `platform/scripts/` | 首启 SDIO Wi-Fi 恢复 | 是 |
| `a20-zram-setup.sh` | `platform/scripts/` | zram 初始化 | 是 |
| `a20-cpufreq-schedutil` | `platform/scripts/` | 限制 CPU 调频速率 | 是 |
| `a20-gadget-init.sh` | `platform/scripts/` | 早期 USB ACM/NCM 与 SSH 通道 | 是 |
| `a20-drm-switch` / `a20-kms-splash` | `platform/display/` | KMS 路由和启动画面辅助程序 | 是 |
| `a20-usb-mode` | `platform/scripts/` | USB role 实验诊断 | 是，但不支持 Host 模式 |
| `provision-a20-android.py` | `platform/android-boot/` | 预览/执行 Android 引导准备 | Android 侧工具 |
| `install-a20-tf.sh` | `release/` | 生成运行卡 FAT32/ext4 布局 | 发布包安装器 |
| `sync-pegasus-to-esde.py` | `docs/manual/tools/` | Pegasus 元数据转换为 ES-DE gamelist 和媒体链接 | 手册工具，不自动进 rootfs |
| `verify-change.py` | `build/` | 按源码改动选择最小构建与验证集合 | 开发工具 |

MusicBox 与 YesPlayMusic 脚本、完整 Windows Android 工具箱、Magisk 修复脚本和一次性
诊断脚本属于开发或维护资料，不在当前干净运行包中，也不应视为默认用户功能。
