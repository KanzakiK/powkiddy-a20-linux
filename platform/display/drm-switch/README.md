# a20-drm-switch

在只有单 CRTC 的 Meson DRM 上切换 HDMI/DSI，直接使用 DRM ioctl，不依赖 libdrm 运行库。

源码来自工作区保留的完整 845 行实现，按文件头记录的静态交叉编译方式构建。板端文件为 ARM aarch64 静态 ELF，SHA-256：
`9358c37274e6a9e14b630f36f989583ec9c67f3b6cafeac1d9e3de78641c0da6`。

在 WSL 使用 GCC 15.2 从本仓库源码静态重编后，产物 SHA-256 与板端**完全相同**，确认该源码就是当前运行版本。

构建：

```sh
OUT_DIR=out/drm-switch CC=aarch64-linux-gnu-gcc platform/display/drm-switch/build.sh
```

`uapi/` 只提供编译所需的 DRM UAPI 头文件，保留各自原始许可证。
