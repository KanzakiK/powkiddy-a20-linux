# 构建层

总仓库的构建入口将放在本目录。设计约束：

- 标准构建环境为 WSL/Linux；Windows 只做调用入口，板端不承担内核构建。
- 每个被修改的开源组件使用独立 A20 私有子仓库；总仓库 submodule 直接固定其 A20 提交，
  构建时从 `git archive HEAD` 导出，不再维护或顺序应用补丁队列。
- 内核必须保持 `LOCALVERSION=-ophub`，并核对 release、utsrelease、Image 字符串和模块 vermagic。
- 所有产物写入被忽略的 `out/`，同时生成源码提交、组件清单、工具链和 SHA-256 清单。
- 构建与部署分离；写 TF/eMMC 必须使用独立命令并经过现有备份和启动门禁。

已提供的入口：

- `build/check-components.sh`：核对所有子仓库锁定提交（A20 子仓库提交或未改动上游提交）。
- `build/verify-change.py`：按 `git diff` 的改动路径选择最小验证闭包；默认只打印计划，
  显式 `--run` 才执行。未改动核心只拉预构建件，单个组件只触发对应构建，公共 ABI/工具链锁
  才会升级为全量构建；未知路径直接拒绝自动通过。
- `build/build-uboot.sh`：从干净 U-Boot 源码构建并核对 v13 padded MD5。
- `build/build-linux.sh`：构建内核 Image、模块元数据和活动 DTB。
- `build/build-kernel-modules.sh`：构建两个 A20 模块与 codec 模块。
- `build/make-boot-files.sh`：生成带 rootfs UUID 的 `uEnv.txt` 和固定时间戳 `boot.scr`。
- `build/fetch-prebuilt-cores.sh`：按 `manifests/prebuilt-libretro-cores.tsv` 校验并装配
  未改动的上游 aarch64 libretro 核心，不在默认构建中重编这些第三方成品。
- `build/build-rootfs.sh` / `build/assemble-rootfs.sh` / `build/make-sdcard-image.sh`：
  从固定包源构建最小 arm64 rootfs，装配 A20 产物并生成 16 GiB 镜像。构建 rootfs 时至少提供
  `A20_AUTHORIZED_KEYS_FILE` 或 `A20_ROOT_PASSWORD_HASH_FILE`，避免生成无法登录的镜像；
  `assemble-rootfs.sh` 打包前会自动运行 `tests/verify-runtime-deps.sh` 检查 A20 ELF 缺库。
- `build/write-sdcard.sh`：面向 16 GB 以上空白 TF 的直接写卡工具；默认 dry-run，`--apply` 才分区/格式化，
  在大容量卡上建立与板端同形的 `/roms` + rootfs 布局（128 GB 默认约 87 GiB + 32 GiB）。
- `build/init-submodules.sh`：检出所有顶层子模块，以及 Flycast、PPSSPP 和 Wiliwili 必要嵌套依赖。
- `build/build-wiliwili.sh`：从固定 `v1.6.0` 子模块交叉构建 Wiliwili SDL2/GLES3 运行时。
- 端到端构建和原厂 Android + 空白 TF 的完整操作顺序见 `docs/repository/完整重建流程.md`。
- 所有构建使用 `git archive HEAD` 解出干净源树到 WSL 原生 `$HOME/.cache/a20-build`，不修改子模块；
  产物集中写入被忽略的 `out/`。Linux 构建默认产出完整 `Image + modules` 和 `Module.symvers`。
- `run_chroot` 对 WSL 悬空 `/etc/resolv.conf` 自动回退到 `/run/systemd/resolve/resolv.conf`，
  临时替换后恢复 rootfs 的 systemd 符号链接。
- rootfs 的 `99a20-fast-indexes.conf` 禁用 apt Contents/翻译索引，组件构建不再重复下载大索引。
