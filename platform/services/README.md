# A20 systemd units

当前基线：

- 主要运行服务：`a20-stated`、`a20-gamepad`、`a20-uinput`、`a20-cpufreq-schedutil`、`a20-zram`、
  `a20-wifi-rebind`。
- 由 supervisor 按需启动：`a20-cage`。
- 保留的回退/备选：`a20-es-de`、`a20-cpufreq-axp209`、`a20-battery`。
- 仅诊断：`a20-keytest`。

`lordos.service` 及其上游同目录文件由 LordOS 包提供；A20 只增加 `lordos.service.d/` drop-in。
