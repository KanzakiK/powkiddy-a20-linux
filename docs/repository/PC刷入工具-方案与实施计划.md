# A20 PC 一键刷入工具方案与实施计划

> 状态：方案待实施。本文记录已经确认的产品目标、磁盘布局、Windows/Android
> 职责边界、备份与清空门禁、Release 资产要求、实施阶段和验收矩阵。
> 本阶段只做设计与后续实现计划，不修改现有安装器、镜像布局或发布资产。

## 1. 目标

为 Powkiddy A20 提供一个普通 Windows 用户可以使用的 PC 工具，使以下流程不再依赖
WSL、Rufus 或手工命令：

1. A20 启动在原厂 Android，TF 卡插在掌机内，USB 连接 PC。
2. PC 工具检测设备和 TF 卡身份。
3. 自动查询 GitHub 最新 Release，下载并校验刷入资产。
4. 备份当前 Android 引导链。
5. 在明确确认后清空 TF，建立与当前系统一致的两分区布局。
6. 写入启动文件、预构建 rootfs 和 A20 启动链。
7. 回读校验，重启进入 Linux，并在首次启动时把 ext4 扩到最终分区大小。

同时保留“TF 卡插 PC 读卡器”作为备用模式，以及现有 Linux/WSL 安装器作为 CI、
高级用户和故障对照路径。

## 2. 已确定的硬约束

### 2.1 保持两分区，不能用 p3 放 ROM

- p1 必须是第一个 FAT32 分区，卷标 `TF`，同时保存 U-Boot 启动文件和
  `/roms/games/download` 游戏库。
- p2 是最后一个 ext4 分区，卷标 `armbian-rootfs`，保存 Linux rootfs。
- 原厂 Android 的 vold 和原厂前端必须能继续直接识别 p1 上的 ROM、封面、视频和
  `metadata.pegasus.txt`。不能假设 Android 会挂载额外 FAT 分区。
- 明确不采用“p1 单独启动 + p3 放 ROM”的三分区方案。

### 2.2 用户端不依赖 WSL，构建端仍可使用 Linux

- Windows 工具负责分区表、p1 FAT32 结构和目标选择。
- p2 的 ext4 文件系统由发布构建阶段在 Linux 中生成。用户 PC 只写预构建的原始块，
  不在 Windows 上现场解包或构造 Linux rootfs。
- Release 构建、静态审计和自动测试继续在 WSL/Linux CI 中执行，不要求终端用户安装
  WSL。

### 2.3 不把本工具做成全量重编任务

该功能主要涉及 Release 资产、PC 工具、rootfs 首次启动扩容服务和安装/验收脚本。
不应因为开发刷入工具而重编内核、DTB、U-Boot 或模拟器核心。

## 3. 使用模式

### 3.1 主模式：A20 在 Android，TF 卡插在掌机内

这是默认和最省事的一键模式：

- PC 只需一条 USB 数据线，不要求 TF 读卡器。
- ADB 已由工具内置。
- 工具通过 Android root `su` 访问 TF 块设备。
- 写卡和 Android 启动链准备可在同一个向导内完成。
- 写完可直接重启到 Linux。

### 3.2 备用模式：TF 卡插 PC 读卡器

- 使用 Windows 原始磁盘 API 锁定并卸载卷，再写入同一份 Release 资产。
- 需要管理员权限。
- 如果 A20 的 Android 启动链尚未准备，写完卡后仍需把卡插回 A20、启动 Android，
  再让工具完成引导准备。

### 3.3 保留模式：Linux/WSL 安装器

`release/install-a20-tf.sh` 和 `build/write-sdcard.sh` 继续保留，作为：

- CI 构建和循环设备测试基线；
- Linux 用户安装方式；
- 故障排查时的对照实现。

PC 工具与 Linux 安装器必须生成同一种最终磁盘布局。

## 4. 最终磁盘布局

目标 TF 卡使用 MBR、512 字节扇区和 1 MiB 对齐，只有两个分区：

```text
LBA 0                  MBR
LBA 2048               p1  FAT32  TF
                         U-Boot 启动文件
                         games/download/<PLATFORM>/
                         ROM、媒体和 Pegasus 元数据
最后 1 MiB 之前         p2  ext4  armbian-rootfs
                         Linux rootfs
```

### 4.1 p1：FAT32 启动与 ROM 分区

- 起点固定为 LBA 2048。
- 终点紧邻 p2，使用剩余全部容量。
- 类型码 `0x0c`，卷标 `TF`。
- 必须包含：
  - `uEnv.txt`
  - `boot.scr`
  - 当前内核镜像
  - `uInitrd-6.18.66`
  - `dtb/amlogic/meson-sm1-a20-min.dtb`
  - 空目录 `games/download/<PLATFORM>/`
- 不包含 ROM、BIOS、用户存档、封面数据库或个人信息。

Windows 资源管理器和 `format.com` 对大于 32 GB 的 FAT32 支持不可靠，因此不能把
64/128 GB 卡的 p1 交给系统自带格式化功能。工具需要直接写 FAT32 的 BPB、FAT 表、
根目录和启动文件数据簇，或内嵌经过审计的大容量 FAT32 格式化库。

实现前必须用 `fsck.vfat -n`、Linux `mount` 和 A20 Android vold 三个入口验证生成结果。

### 4.2 p2：ext4 rootfs

- 位于卡的末尾，类型码 `0x83`，卷标 `armbian-rootfs`。
- 继续使用固定 UUID `0384276f-e8fd-460b-b463-681300d87660`，与 `uEnv.txt` 一致。
- Release 携带预构建的最小 ext4 基础镜像或分块数据，不在 Windows 上调用
  `mkfs.ext4`。
- 最终 MBR 可以把 p2 分区定义得比基础文件系统更大；PC 工具只写基础 ext4 的有效块。
- A20 首次进入 Linux 时由一次性服务对已挂载的 ext4 执行在线 `resize2fs`，扩到 MBR
  中 p2 的实际大小。
- 不需要创建新分区，不需要首次启动格式化 `/roms`。

### 4.3 容量选择策略

PC 工具根据实际卡容量和用户选择确定 p2 大小，其余空间全部给 p1。建议初始策略：

| 标称容量 | p2 默认大小 | 说明 |
|---|---:|---|
| 16 GB | 8 GiB | 保证仍有一定 `/roms` 空间；最小可用容量另行实测定稿 |
| 32 GB | 12 GiB | 兼顾 rootfs 和游戏 |
| 64 GB 及以上 | 32 GiB | 与当前参考卡的大容量布局一致 |

最终阈值需用真实 16/32/64/128 GB 卡和分区工具验证；p2 起点和大小必须按 1 MiB 对齐。

## 5. Release 资产设计

现有 `a20-runtime-*.tar.zst` 是给 Linux 安装器展开 rootfs 的归档，不适合 PC 工具在
Windows 上直接重建 ext4。需要增加一种卡片基础资产：

- 启动文件和空的目录模板；
- 预构建 ext4 基础文件系统和分块偏移；
- `manifest.json`：Release 版本、superproject 提交、文件大小、固定 rootfs UUID、
  每块偏移/压缩大小/解压大小/SHA-256、最低工具版本；
- 独立的总 `.sha256`；
- 可选离线包，内容与 GitHub 资产一致。

PC 工具优先请求：

```text
https://api.github.com/repos/KanzakiK/powkiddy-a20-linux/releases/latest
```

要求：

- 默认只接受正式 Release，不自动选择 prerelease。
- 下载前显示版本、发布日期、更新说明、所需卡容量和资产大小。
- 下载支持断点续传、缓存和离线选择本地文件。
- 所有校验失败时立即停止，不得进入写卡阶段。
- 注意：ext4 基础资产的压缩后体积尚未实测。实施时必须先做压缩体积测量门禁；如果
  单个资产接近或超过 GitHub Release 的 2 GB 限制，改为多个分卷资产并记录在 manifest
  中，不能假设当前 tar 包体量可以直接复用。

## 6. PC 工具流程

### 6.1 设备与目标检测

- 通过 ADB 确认设备是 A20 原厂 Android，并检查 root `su`。
- 检查 Android 版本、构建指纹、设备序列号。
- 从 `/sys/block/*/device/type`、`/proc/partitions`、可移动属性、容量、CID 和当前
  分区识别 TF，不能只依赖固定 `/dev/block/mmcblk1` 名称。
- 明确拒绝把 eMMC、内置存储或任何非可移动块设备选作目标。
- 多台 ADB 设备同时存在时必须让用户选择序列号，不能自动写第一台。

### 6.2 Android 引导链备份

在写入任何 eMMC 区域前强制完成：

- 完整 8 MiB `/dev/block/env`；
- `boot` 分区；
- 现有 `/vendor` guard 脚本、rc 和链式 env（如果存在）；
- 分区表、设备属性和当前启动链信息；
- 备份 manifest 和每个文件的 SHA-256。

默认保存在：

```text
%LOCALAPPDATA%\A20Flasher\backups\<timestamp>-<serial>\
```

完整 eMMC 原始备份作为单独可选项，不强制每次执行。恢复入口只能选择相同设备型号、
序列号和容量范围的备份，不能把其他设备的 env 写回当前板卡。

### 6.3 清空警告与确认

TF 写卡前必须显示：

- TF 型号、CID、容量、当前分区表和挂载状态；
- “将清空 TF 上所有分区、`/roms` 游戏、RetroArch 存档和个人配置”；
- 写卡是逻辑覆盖，不等同于全卡安全擦除。

必须完成两步确认：

1. 勾选已理解 TF 数据会丢失；
2. 手工输入工具显示的确认词或 TF CID 后 4 位。

CLI 同样要求 `--apply --serial ... --tf-cid ...`；不提供绕过身份和确认的 `--force`。

### 6.4 TF 写入顺序

A20 Android 直写模式：

1. 停止 `vold` 并卸载 TF 当前分区。
2. 通过 ADB 把压缩后的数据分块推到 Android 临时目录。
3. Android 侧校验临时文件字节数，再 `dd` 到 TF 对应偏移并 `fsync`。
4. 分块大小沿用已验证的 512 MiB 级别，避免使用会早断的 adb stdin 管道。
5. 先写 p2 ext4 有效块和 p1 启动文件，最后写最终 MBR。
6. 失败时删除临时文件、恢复 `vold`、不自动重启。

读卡器模式使用相同的块清单和偏移，写入目标换成 Windows 原始磁盘句柄，并在写入前
执行卷锁定/卸载。

### 6.5 回读与验收

默认快速回读：

- MBR 和关键分区表项；
- p1 的 BPB、根目录和启动文件；
- p2 的 ext4 superblock、卷标和 UUID；
- 关键数据块 SHA-256；
- Android 启动链 env/U-Boot/guard 回读逐字节一致。

完整全卡回读作为高级选项，不成为默认一键流程的必要等待时间。

### 6.6 Android 启动链准备

如果检测到设备尚未配置链式启动：

- 复用 `platform/android-boot/provision-a20-android.py` 的备份、生成、写入和回读逻辑；
- 只写 env 区域和预留主线 U-Boot 区域；
- 不覆盖 BL2、BL31 和无关 Android 分区；
- 需要时安装 `/vendor` guard；
- 写完后才提示重启进入 Linux。

如果检测到启动链已经正确，显示“无需修改”并跳过 eMMC 写入，不重复刷写。

## 7. 工具形态与实现顺序

先用 Python 核心和 CLI 收敛流程，复用已经验证过的 ADB 分块写入原型：

- GitHub Release 查询与下载；
- 设备/TF 识别；
- 备份与恢复；
- MBR 和 FAT32 生成；
- ext4 原始块写入；
- 进度、日志、断点重试和错误恢复。

CLI 在循环设备/模拟 ADB 和真实 A20 上通过验证后，再封装 Windows GUI。GUI 只展示
同一核心状态，不复制一套写卡逻辑。发布包内置 `adb.exe`，并为工具和文档提供
SHA-256；如条件允许，后续再做 Windows 代码签名。

## 8. 实施阶段

### 阶段 0：决策与体积实测

- 确定 p1 FAT32 生成方案：自有实现或审计过的第三方库。
- 构建最小 ext4 基础资产，测出压缩后大小和分块数量。
- 定稿 16/32/64/128 GB 的 p2 容量策略。
- 确定是否在 v1 同时提供读卡器模式。

### 阶段 1：镜像与首次启动扩容

- 保持 p1/p2 两分区不变，生成最终可写资产和 manifest。
- 在 rootfs 中增加首次启动 `resize2fs` 服务及状态标记。
- 验证 p2 比基础文件系统大时能安全扩容，扩容失败时可回滚到当前基线。
- 更新 Release 生成器，保留现有 Linux 安装产物作为对照。

### 阶段 2：核心 CLI 与 Android 直写

- 实现 GitHub 最新版下载和校验。
- 实现 A20 检测、TF 身份锁、备份和恢复。
- 实现 Windows 侧 MBR/FAT32 生成和 ADB 分块写入。
- 复用并整合 Android boot guard 准备逻辑。
- 实现快速校验、完整日志和失败清理。

### 阶段 3：Windows GUI

- 向导式显示“检测设备 → 下载版本 → 备份 → 确认清空 → 写入 → 验收 → 重启”。
- 显示预计时间、已写数据、校验状态和断线提示。
- 提供恢复 Android 引导备份的独立页面。
- 禁止任何“跳过备份”或“忽略目标不匹配”的隐藏开关。

### 阶段 4：读卡器备用模式与正式发布

- 使用同一资产实现 Windows 原始磁盘写入。
- 更新中英文使用手册和 Release 说明。
- 打包工具、哈希和离线资产检查。

## 9. 验收矩阵

至少覆盖以下场景：

| 场景 | 验收结果 |
|---|---|
| 干净原厂 Android + 64 GB 空白 TF | 无 WSL，一次完成下载、备份、写入、引导准备和启动 Linux |
| 干净原厂 Android + 128 GB TF | p2 扩到目标大小，p1 容量正确，Android 可识别 p1 |
| 16 GB 卡 | 不低于最小可用容量门限，布局、FAT32 和 ext4 均通过 |
| 已配置启动链的 Android | 只备份和写 TF，不重复写 eMMC |
| TF 含旧 ROM/存档 | 确认前提示明确，确认后旧分区和文件不可见 |
| 错误块设备或多台 ADB | 拒绝写入，零字节写操作 |
| 卡容量不足或分区表异常 | 写入前拒绝，给出具体原因 |
| 下载校验失败 | 不写卡，不执行引导修改 |
| USB 断开 | 保留已写进度和日志，不自动重启；Android 可恢复 |
| 写入后首次启动 | p2 在线扩容成功，`/roms` 挂载正常，ES-DE 可扫描 ROM |
| 切回原厂 Android | vold 挂载 p1，原厂前端读取同一 ROM 和元数据 |
| 恢复备份 | env、boot 和 `/vendor` guard 恢复到备份状态并可进入 Android |

## 10. 当前待定项

以下内容等实施阶段开始后再定稿，不在本次文档中擅自确定：

- ext4 基础镜像压缩后体积，以及是否需要分卷。
- FAT32 大容量格式化继续自研还是复用经审计的库。
- 16/32 GB 卡的默认 rootfs 大小阈值。
- Windows GUI 技术栈和安装包形式。
- 读卡器模式是否进入首版，还是只保留设计接口。
- 是否需要 Windows 代码签名；没有签名时必须明确提示 SmartScreen。

## 11. 与现有工具的关系

| 现有文件 | 后续角色 |
|---|---|
| `release/install-a20-tf.sh` | Linux/WSL 参考安装器，最终布局保持一致 |
| `build/write-sdcard.sh` | 构建和循环设备测试辅助 |
| `platform/android-boot/provision-a20-android.py` | PC 工具复用 Android 引导准备逻辑 |
| `dtb-work/tmp/20261225/write-release-*.py` | 已验证的 ADB 分块原型，只作实现参考，不作公开入口 |
| `docs/manual/` | 工具发布后补充中英文安装手册 |
