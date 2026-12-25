# 统一 ROM 元数据管理

[目录](README.md) | [上一章：游戏与核心](05-games-and-cores.md) | [下一章：维护与工具](07-maintenance-and-tools.md)

A20 游戏库以原厂前端的 Pegasus 风格元数据作为统一描述，ES-DE 再从同一批 ROM
生成自己的显示数据。可移植的数据布局让每个平台目录保持自包含：

```text
/roms/games/download/GBA/
  俄罗斯方块.zip
  俄罗斯方块.png
  俄罗斯方块.mp4
  metadata.pegasus.txt
```

ROM、封面和视频保持相同文件名主体；`metadata.pegasus.txt` 内使用相对平台目录的
路径。这样同一份数据可以在 Android、Linux 和 PC 挂载的 TF 卡上使用。不要把
`/storage/emulated/0/...` 这类 Android 绝对路径写进共享元数据。

## Pegasus 元数据格式

最小平台文件示例：

```text
collection: GBA
extensions: zip

game: 俄罗斯方块
file: 俄罗斯方块.zip
sort-by: 001
developer: Blue Planet Software
description: 简短说明。
assets.box_front: 俄罗斯方块.png
assets.video: 俄罗斯方块.mp4
```

原厂 Android 前端会从这里读取显示名、简介、封面、视频和排序键。ES-DE 也会扫描
同一 ROM 目录，但文本使用自己的 `gamelist.xml`，媒体使用自己的目录，因为
ES-DE 3.5 已不再从 gamelist 的 `<image>`、`<video>` 节点读取媒体路径。

## 生成 ES-DE 视图

仓库附带一个文档工具，从 Pegasus 记录生成 ES-DE 状态：

[`docs/manual/tools/sync-pegasus-to-esde.py`](../tools/sync-pegasus-to-esde.py)

默认只做 dry-run。在 A20 上，将它复制到 `/tmp`，以 `lordos` 身份运行：

```sh
scp docs/manual/tools/sync-pegasus-to-esde.py \
  lordos@192.168.42.1:/tmp/
ssh lordos@192.168.42.1
python3 /tmp/sync-pegasus-to-esde.py
python3 /tmp/sync-pegasus-to-esde.py --apply
```

默认路径为：

- 系统定义：`/home/lordos/ES-DE/custom_systems/es_systems.xml`
- ROM 根目录：`/roms/games/download`
- ES-DE 数据目录：`/home/lordos/ES-DE`

离线挂载 TF 卡时可覆盖路径：

```sh
python3 docs/manual/tools/sync-pegasus-to-esde.py \
  --systems-xml /mnt/card/home/lordos/ES-DE/custom_systems/es_systems.xml \
  --rom-root /mnt/card/roms/games/download \
  --es-home /mnt/card/home/lordos/ES-DE \
  --apply
```

字段映射如下：

| Pegasus 字段 | ES-DE 结果 |
|---|---|
| `game` | `<name>` |
| `file` | `<path>./file</path>` |
| `sort-by` | `<sortname>` |
| `developer` | `<developer>` |
| `description` | `<desc>` |
| `assets.box_front` | 在 `downloaded_media/<system>/covers/` 建立符号链接 |
| `assets.video` | 在 `downloaded_media/<system>/videos/` 建立符号链接 |

工具更新已有条目时会保留收藏、游玩次数等非受管字段；不修改 ROM 和 Pegasus
元数据，不删除没有匹配到的旧条目，也不会用符号链接覆盖普通媒体文件。遇到冲突时
返回状态码 1。

`--apply` 后需要重启 ES-DE 重新读取，可先切到 LordOS 再切回：

```sh
sudo a20-state ui-switch lordos
sudo a20-state ui-switch es
```

也可以使用 ES-DE 自带抓取器补充名称和媒体。以 Pegasus 文件作为共享源，再运行转换
工具，可以避免为两个前端各维护一份手工游戏库，同时统一中英文名称、封面和视频。

这个工具随使用手册发布，不会由当前运行包自动安装进 rootfs；它只依赖 Python 3
标准库。
