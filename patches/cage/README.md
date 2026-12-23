# Cage 0.2.0 A20 patch

- 上游：`https://github.com/cage-kiosk/cage.git`
- 基线：`e128a9f2511644529fa47701a7147d65d9920488`（`v0.2.0`）
- 许可证：MIT
- 补丁：`0001-a20-cage-port.patch`

补丁从板端当前工作树以 `git diff --ignore-space-at-eol` 导出，排除了整树换行噪声。实际修改 6 个文件，`156 insertions, 21 deletions`：初始输出选择、热插拔/尺寸协调、返回尺寸、视图和电源覆盖层提升相关逻辑。

补丁在固定上游上通过 `git apply --check`。板端构建配置为 Meson `buildtype=release`、`optimization=3`、`werror=true`，产物为 `/usr/local/bin/cage-a20`。
