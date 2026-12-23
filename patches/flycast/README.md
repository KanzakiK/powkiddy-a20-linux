# Flycast A20 patches

- 上游：`https://github.com/flyinghead/flycast.git`
- 基线：`ec8e7148994762bc5f6778add4f460558a19c96a`
- 许可证：GPL-2.0
- 补丁：`0001-a20-flycast-gles.patch`

补丁完整保存板端当前相对上游的两处修改：`glsm.c` 的 GLES 上下文选择与
`sdl_gamepad.cpp` 的手柄适配。补丁在固定上游上通过 `git apply --check`。

板端构建均为 Release，并启用 `USE_GLES=ON`、`USE_OPENGL=ON`、禁用
`USE_GLES2` 和 Vulkan；libretro 构建设 `LIBRETRO=ON`，standalone 构建设
`LIBRETRO=OFF`。后续统一构建入口重编后核对两个产物。
