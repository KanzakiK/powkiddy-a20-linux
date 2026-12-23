# RetroArch A20 patch

- 上游：`https://github.com/libretro/RetroArch.git`
- 基线：`f726f0955afe9a7dd56977fd43a67c05c09e7512`
- 许可证：GPL-3.0
- 补丁：`0001-a20-sdl2-gles-context.patch`

板端只修改 `gfx/drivers_context/sdl2_gl_ctx.c`，增加 12 行 GLES 上下文处理。补丁在固定上游上通过 `git apply --check`。

板端 `config.log` 保存的精确配置为：

```text
./configure --prefix=/opt/a20/retroarch-gles3 --enable-sdl2 --disable-sdl3 \
  --disable-opengl1 --disable-opengl --enable-opengles --enable-opengles3 \
  --enable-opengles3_1 --disable-vulkan --disable-x11 --disable-wayland \
  --disable-kms --enable-alsa --disable-pulse --enable-udev --disable-qt \
  --disable-discord --disable-vg --disable-ffmpeg --enable-freetype --enable-zlib
```
