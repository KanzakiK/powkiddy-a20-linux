# a20-spk-ctl

按 TDM_B PCM 生命周期控制 A20 扬声器使能脚 AO2，并在耳机检测脚 AO4
有效时阻止扬声器输出。

- 源码许可证：`GPL-2.0`
- 目标内核：`6.18.66-ophub`
- 构建：`make -C <kernel-tree> M=<staged-dir> ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- KBUILD_MODPOST_WARN=1 modules`
- 安装：`/lib/modules/6.18.66-ophub/updates/a20-spk-ctl.ko`
- 自启：`/etc/modules-load.d/a20-spk-ctl.conf`
- 设备树 compatible：`powkiddy,a20-spk-ctl`

当前板端模块 SHA-256 为 `808a808da2b1596cbf1341e1e0780d28876ae49439c2a77a2c4c913c80bd131f`。

从本仓库源码在 WSL 使用 GCC 15.2 交叉重编通过，输出的 vermagic 为
`6.18.66-ophub SMP preempt mod_unload aarch64`。重编 SHA-256 与板端 Debian GCC 14.2
构建结果不同，模块名称、compatible 和 vermagic 已核对。
