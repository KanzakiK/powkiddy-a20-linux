# 测试与验收

这里放不直接写板端的目标：

- 子模块提交与补丁应用检查
- 内核 release/vermagic/配置检查
- DTS 到 DTB 的构建与哈希比对
- U-Boot 镜像大小、填充和分区规则检查
- rootfs 清单和服务静态检查
- rootfs 登录路径检查（`verify-rootfs-base.sh` / `check-rootfs-login.sh`）
- A20 运行时 ELF 动态库闭包检查（`verify-runtime-deps.sh`）
- A20 实机运行契约只读取证（`capture_board_runtime.py` /
  `board_runtime_probe.py`）与离线自动断言/分类（`audit_runtime_contract.py`）
- A20 统一界面语言状态与各组件离线往返测试（`test_a20_locale.py`）
- supervisor 安全语言切换顺序和用户侧 socket 协议测试
  （`test_supervisor_locale.py`，POSIX）
- rootfs-to-rootfs 静态基线对比（`compare_rootfs_static.py`，包含普通文件、
  符号链接类型与链接目标）
- 输出产物清单完整性检查
- 发布包强制第三方许可证文本检查（`test_release_licenses.py`）
- 公开分发暴露面扫描（`audit_public_exposure.py`）
- 改动路径到增量构建/验证闭包的映射检查（`test_verification_gates.py`）
- 发布包在 15 GiB/64 GiB 稀疏 loop 上的默认凭据、布局和扩容检查
  （`verify-release-install-loop.sh`，需要 root 与 loop 设备）

热重启、冷启动、显示和音频验收继续在实体 A20 上按项目启动门禁执行。
