# Linux 6.18.66 A20 port

- 上游：`https://github.com/unifreq/linux-6.18.y.git`
- 基线：`dbd1e250eb6e6ed0b6bf6c257533c746208b7898`（v6.18.66）
- 补丁：`0001-a20-linux-6.18.66-port.patch`
- 补丁 SHA-256：`ba1e414ad02b2fc54b50112d1440955204e304dbb98d454444172f6f7d9e34ea`
- 生成来源：WSL 主构建树相对固定上游的完整跟踪文件差异

补丁包含 14 个文件，`786 insertions, 33 deletions`：

- `LOCALVERSION=-ophub`
- ST7701S 面板与 DSI RGB666→RGB888
- HDMI HPD bit0 判定
- DRM GEM 映射引用泄漏修复
- OSD2 cursor plane、vblank 引用与 G12A/SM1 RGB→YUV 矩阵

补丁在固定上游上通过 `git apply --check`。由于 Linux 源码包含 Windows 大小写不敏感文件系统无法同时容纳的文件名，补丁检查、编译和产物核对必须在 WSL/Linux 文件系统执行。

活动 DTS 已规范化为 `configs/dts/meson-sm1-a20-min.dts`，内核配置已保存为 `configs/linux/config-6.18.66-ophub`。当前板端 `#12` Image SHA-256 为 `066686ddb52c0871155af32bca0b28c59f359d2d7493becc89706bb0d6bbb840`。
