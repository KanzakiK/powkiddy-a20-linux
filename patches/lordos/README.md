# LordOS 0.8.10 A20 patches

- 上游：`https://github.com/lordbasex/LordOS.git`
- 标签：`v0.8.10-beta`
- 基线提交：`96d909e027ed36c45cd8da791a46e0db82fde1e8`
- 许可证：主项目 MIT，第三方组件保留各自许可证

三个补丁均在准确标签上通过 `git apply --check`：

1. `0001-a20-autologin-ui.patch`：修复 `AUTOLOGIN=` 解析命中注释。
2. `0002-a20-volume-supervisor.patch`：A20 音量/静音控制转交 `a20-stated`。
3. `0003-a20-hot-display-head.patch`：单 CRTC 热切换时修正主输出。
4. `0004-a20-remove-udev-settle.patch`：移除 blocking 的
   `systemd-udev-settle.service`，改用 `systemd-udev-trigger.service` 缩短启动等待。

板端构建参数为 `RELEASE=1 SESSIOND=0 GPU=1`。完整桌面还包含上游的
`npm install && npm run build` 资源构建步骤；后续在统一构建入口中固化。
