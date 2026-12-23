# 构建层

总仓库的构建入口将放在本目录。设计约束：

- 标准构建环境为 WSL/Linux；Windows 只做调用入口，板端不承担内核构建。
- 源树先检出到临时 worktree，再应用 `patches/`，保持 `components/` 子模块干净。
- 内核必须保持 `LOCALVERSION=-ophub`，并核对 release、utsrelease、Image 字符串和模块 vermagic。
- 所有产物写入被忽略的 `out/`，同时生成源码提交、补丁、工具链和 SHA-256 清单。
- 构建与部署分离；写 TF/eMMC 必须使用独立命令并经过现有备份和启动门禁。
