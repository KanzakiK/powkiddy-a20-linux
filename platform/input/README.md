# A20 input services

- `a20-gamepad-std.py`：把 gpio-keys/adc-keys 与摇杆合成为标准虚拟手柄；LordOS 下提供鼠标模式切换。此文件由板端正在运行版本回收，是当前权威源码。
- `a20-gamepad-daemon.py`：保留的旧版/诊断输入守护，不是当前 `a20-gamepad.service` 的启动入口。
- `a20-uinput-server.py`：TCP 24801 远程键盘/鼠标注入服务。

板端安装位置为 `/usr/local/sbin/`。对应 service 和 udev 规则分别位于
`platform/services/` 与 `platform/rootfs-overlay/etc/udev/rules.d/`。
