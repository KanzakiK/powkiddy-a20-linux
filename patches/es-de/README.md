# ES-DE 3.5.0 A20 patch

- 上游：`https://git.es-de.org/application/es-de-frontend.git`
- 标签：`v3.5.0`
- 基线提交：`50e4b600ae533d772bae3ff880d11a09b05dbe84`
- 许可证：MIT
- 补丁：`0001-a20-es-de-port.patch`

补丁汇总 `dtb-work/es-de-v3.5.0` 当前相对上游的 11 个修改文件，`283 insertions, 7 deletions`，覆盖 Wayland/KMSDRM 尺寸协调、热插拔、返回刷新、预加载、系统动作以及电源菜单接线。

补丁在固定上游上通过 `git apply --check`。板端 CMake 配置为 `CMAKE_BUILD_TYPE=Release`、`GLES=ON`；后续统一构建入口在 Linux 环境重编并核对。
