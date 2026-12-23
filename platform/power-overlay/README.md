# A20 power overlay

LordOS 和 Cage 共用的 Wayland 电源菜单覆盖层，由 `a20-stated` 按需启动。

- 源码：`a20-power-overlay.c`
- 菜单素材：`assets/*.rgb565`，包含 960x720 与原生 640x480 两组
- 资源生成器：`tools/generate_assets.py`，仅作素材来源留档；构建不依赖 Windows 字体
- 输出构建：`build.sh` 在 `OUT_DIR` 生成 Wayland 协议文件和可执行文件

板端安装：

- `/usr/local/bin/a20-power-overlay`
- `/usr/local/share/a20-power-overlay/`

板端二进制 SHA-256 为 `9ef5e7c8c67c345d87de2ad1aa0a9a91075fc3e88cb52ceeaa0e1b13b47811ac`。
统一 Linux 构建应传入交叉编译器和目标 `pkg-config`，例如：

```sh
OUT_DIR=out/power-overlay \
CC=aarch64-linux-gnu-gcc \
PKG_CONFIG=aarch64-linux-gnu-pkg-config \
platform/power-overlay/build.sh
```

已在 WSL 用 GCC 15.2 交叉构建成功，产物为 aarch64 PIE；重编 SHA-256
`4ac00cbefdfc0f256e7d9d94efaf4913a45502e29c885eb71d7b2dcd1c8bae24` 与板端 GCC 14.2
构建结果不同，但源码、Wayland 协议输入和目标架构已核对。
