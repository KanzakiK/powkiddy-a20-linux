# a20-kms-splash

在茶色显示交接窗口绘制简单 KMS framebuffer 启动画面的小程序，由 `a20-stated` 在启动/切屏期间调用。

- 源码：`a20-kms-splash.c`
- 板端路径：`/usr/local/sbin/a20-kms-splash`
- 板端 SHA-256：`8b02ac96150920dee6feeda325c470a08032b16ad0c7726b93387e3d0110c1e6`

构建：

```sh
OUT_DIR=out/kms-splash \
CC=aarch64-linux-gnu-gcc \
PKG_CONFIG=aarch64-linux-gnu-pkg-config \
platform/display/kms-splash/build.sh
```

仓库源码补上了 `ready` 标记 `write()` 返回值检查，避免 GCC 15 的
`warn_unused_result` 构建失败。WSL 交叉重建成功，产出 aarch64 PIE，SHA-256
为 `21445deba988d0dce6fd1085ff0a762f6e6ea3bd8f805dc52d85283fa28c7c18`；该返回值处理改动尚待在实体 A20 上回归。
