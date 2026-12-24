# A20 wrappers

当前板端 `/usr/local/bin` 包装器的权威源码：

- `a20-es-de`：ES-DE KMSDRM 直接启动环境，备用路径。
- `a20-flycast`、`a20-ppsspp`、`a20-retroarch`：模拟器运行环境、音频与配置选择。
- `a20-frontend-switch`：向 `a20-stated` UI socket 请求 ES/LordOS 切换。
- `a20-system-action`：向 `a20-stated` 请求固定 reboot/poweroff。
- `a20-locale-switch`：向 `a20-stated` UI socket 请求在安全切屏点切换
  `zh-CN` / `en-US`；无参数时在两个受支持语言间切换。

所有包装器均从板端逐文件回收，哈希已固定，并通过 shell/Python 语法检查。
