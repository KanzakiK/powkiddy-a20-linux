# A20 supervisor

- `a20-stated`：唯一视频/音频/UI 状态机，管理 DRM 路由、前端切换、音频拓扑、电源菜单和 Unix 控制接口。
- `a20-state`：通过 `/run/a20/control.sock` 查询和操作状态的 CLI。
- 语言切换：`a20-stated` 只在没有运行游戏和转场时停止当前前端，调用
  `/usr/local/sbin/a20-locale`，再按原前端目标重新启动；LordOS 用户通过
  `/run/a20/ui.sock` 的受控 `LOCALE` 请求接入。

板端安装位置：

- `/usr/local/sbin/a20-stated`
- `/usr/local/bin/a20-state`

当前板端安装文件与仓库源文件 SHA-256 一致：

- `a20-stated`：`c80274a1cb44701ce99c26f1372c27fd9432f427c0a79a2f60bcbc9ba6246abd`
- `a20-state`：`89185ca4cb4ee5cf35ca7ad6d90552799fb3f1c63641aa54bc3548a1af47b0e3`

这两个文件是板端运行语言的权威源码。构建/打包时必须保留可执行权限，并在 Linux/Python 3 环境中做语法检查。
