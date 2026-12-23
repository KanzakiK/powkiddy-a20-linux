# a20-axp209-psy

为没有 PMIC 中断线的 Powkiddy A20 AXP209 注册标准 `power_supply` battery
和 AC 设备，并在启动早期按 3 秒间隔重试 `REG30` 输入限流初始化。

- 源码许可证：`GPL-2.0-only`
- 目标内核：`6.18.66-ophub`
- 构建：`make -C <kernel-tree> M=<staged-dir> KBUILD_MODPOST_WARN=1 modules`
- 安装：`/lib/modules/6.18.66-ophub/updates/a20-axp209-psy.ko`
- 自启：`/etc/modules-load.d/a20-axp.conf`
- 依赖顺序：`/etc/modprobe.d/a20-axp.conf` 中 `softdep a20_axp209_psy pre: axp20x_i2c`

当前板端模块 SHA-256 为 `c4a831654ef116e9ca7197085aead10ad5ba0cd4f155afe1cf9a0c22253c82ed`。

从本仓库源码在 WSL 使用 GCC 15.2 交叉重编通过，输出的 vermagic 为
`6.18.66-ophub SMP preempt mod_unload aarch64`。重编文件 SHA-256 与板端不同，是因为板端原模块由 Debian GCC 14.2 构建；源码和 vermagic 已核对。
