# Mupen64Plus-Next A20 patch

- 上游：`https://github.com/libretro/mupen64plus-libretro-nx.git`
- 基线：`8623e490a8773fcb6c10f424cebbdb0ac44e88ea`
- 许可证：GPL-2.0
- 补丁：`0001-a20-mupen64plus-next.patch`

板端只修改 `mupen64plus-rsp-paraLLEl/rsp_disasm.hpp` 一行；补丁在固定上游上通过 `git apply --check`。板端核心二进制内嵌版本串为 `3.0-GLES3 8623e49`，说明使用 GLES3 构建；后续统一构建入口将固化 Makefile 参数并核对产出的 GLES 配置。
