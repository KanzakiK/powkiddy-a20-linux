# A20 supervisor

- `a20-stated`：唯一视频/音频/UI 状态机，管理 DRM 路由、前端切换、音频拓扑、电源菜单和 Unix 控制接口。
- `a20-state`：通过 `/run/a20/control.sock` 查询和操作状态的 CLI。

板端安装位置：

- `/usr/local/sbin/a20-stated`
- `/usr/local/bin/a20-state`

当前板端安装文件与仓库源文件 SHA-256 一致：

- `a20-stated`：`7018460c2807cfcfdaa24ab0cabce25dba58b543d50b60cf5ea3d0d98b8b0f5f`
- `a20-state`：`8ec6d529878e5b3f85b3db81e7888adea1f20a4b1e6a5c6cd4fe0b37a156b0a5`

这两个文件是板端运行语言的权威源码。构建/打包时必须保留可执行权限，并在 Linux/Python 3 环境中做语法检查。
