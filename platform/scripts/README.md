# A20 runtime scripts

这里保存板端 `/usr/local/sbin` 与根目录启动脚本的权威版本，文件哈希均与当前板端一致：

- `a20-gadget-init.sh`：早期 USB ACM/NCM gadget 初始化；板端同时安装在 `/` 与 `/usr/local/sbin/`。
- `a20-cage-session`、`a20-cage-es-child`：Cage + ES-DE 会话入口。
- `a20-cpufreq-schedutil`：固定 schedutil 100 ms。
- `a20-cpufreq-axp209-init`：AXP209 旧回退路径，当前服务 disabled。
- `a20-battery-link.sh`：旧 sysfs 电池镜像路径，当前服务 disabled。
- `a20-zram-setup.sh`：1 GiB zstd zram。
- `a20-wifi-rebind.sh`：首启 SDIO WiFi 探测失败时对 `ffe03000.mmc` 做有限重探测，成功见到 `wlan0` 即退出。
- `a20-locale`：A20 统一界面语言后端；原子更新系统消息环境、LordOS、ES-DE、
  RetroArch、Wiliwili 和 `/etc/a20-locale.conf`，保留地区格式。
- `a20-usb-mode`：USB role 切换实验工具；当前 Host 枚举仍未打通，默认必须保持 device/NCM。

全部脚本已通过对应 shell 的 `-n` 语法检查。
