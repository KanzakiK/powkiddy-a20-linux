# meson-sm1-codecs

- 上游：`https://github.com/ray38080289/meson-sm1-codecs.git`
- 基线：`eb7a44464af1c7793f793698e309abe4e6ad82da`
- 补丁：`0001-a20-file-to-v4l2-fh-compat.patch`

补丁保存板端 `/root/codecs` 当前相对上游的三处源码差异，为
`file_to_v4l2_fh()` 提供 6.12 兼容回退；在 6.18 上该宏已存在，因此桥接内容不会覆盖内核定义。

板端未跟踪的 `patch612.py`、`patch612b.py` 是一次性改源脚本，其结果已经包含在正式补丁中；`link-ko.sh` 使用板端绝对路径和原生工具链手工重链，不是可重复交叉构建步骤，三者均不进入构建链。

模块许可证为 GPL-2.0。固件由上游 `get-firmware.py` 按固定来源和 MD5
获取，不进入本仓库。

已在 WSL 从固定上游加补丁的干净 worktree 完成交叉构建，`meson_vdec`、
`amvenc_avc`、`amvenc_hevc` 的 vermagic 均为
`6.18.66-ophub SMP preempt mod_unload aarch64`，`venc` 为 aarch64 ELF。
构建只解决模块和 CLI；固件仍需通过上游脚本下载，HEVC 编码模块保持不自动加载。
