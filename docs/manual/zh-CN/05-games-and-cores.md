# 游戏添加、模拟器核心与存档

[目录](README.md) | [上一章：前端与输入](04-ui-input-power.md) | [下一章：统一 ROM 元数据](06-rom-metadata.md)

## ROM 目录结构

`/roms` 分区挂载在 `/roms`。ES-DE 扫描 `/roms/games/download` 下的以下平台目录：

| ES-DE 系统 | 目录 | 扩展名 | 启动器 |
|---|---|---|---|
| CPS1 | `CPS1` | `.zip` | FBNeo |
| CPS2 | `CPS2` | `.zip` | FBNeo |
| CPS3 | `CPS3` | `.zip` | FBNeo |
| Dreamcast | `DC` | `.cdi`、`.chd` | 独立版 Flycast |
| FBNeo | `FBA` | `.zip` | FBNeo |
| Game Boy | `GB` | `.gb` | Gambatte |
| Game Boy Advance | `GBA` | `.zip` | mGBA |
| Game Boy Color | `GBC` | `.gbc` | Gambatte |
| MAME 目录 | `MAME` | `.zip` | FBNeo |
| Mega Drive | `MD` | `.md`、`.smd`、`.gen` | Genesis Plus GX |
| Nintendo 64 | `N64` | `.z64`、`.n64` | Mupen64Plus-Next |
| Neo Geo | `NEOGEO` | `.zip` | FBNeo |
| NES | `NES` | `.nes`、`.fds` | Nestopia |
| PC Engine | `PCE` | `.zip` | Mednafen PCE Fast |
| PlayStation | `PS` | `.pbp`、`.chd`、`.img` | PCSX-ReARMed |
| PSP | `PSP` | `.iso` | 独立版 PPSSPP |
| SNES | `SNES` | `.zip` | Snes9x |
| WonderSwan Color | `WSC` | `.ws`、`.wsc` | Mednafen WSWAN |

自定义的“A20 系统”不是游戏平台，只保存切回 LordOS 和切换语言的脚本。

![ES-DE GBA 游戏列表](../assets/images/es-de-game-list.zh-CN.png)

*从 `/roms/games/download/GBA` 扫描出的 GBA 游戏列表。*

## 添加游戏

FAT32 的 `/roms` 分区通常属于 root。最直接的方法是在 A20 关机后把 TF 卡插到
PC，在 `TF` 分区对应平台目录中复制文件。

在板端运行时，可以先以 `lordos` 上传到 `/tmp`，再用 `sudo` 移动：

```sh
scp game.zip lordos@192.168.42.1:/tmp/
ssh -t lordos@192.168.42.1
sudo mkdir -p /roms/games/download/GBA
sudo mv /tmp/game.zip /roms/games/download/GBA/
```

扩展名要符合目标平台。干净 ES-DE 配置使用 `ParseGamelistOnly=false`，没有个人
`gamelist.xml` 也会直接扫描这些目录。大量导入后重启 ES-DE，或在菜单中重新加载
游戏列表。

街机系统需要保留 FBNeo 兼容的父集与子集关系。街机 ZIP 内容和父集依赖与核心版本
有关；把街机归档重命名为显示名可能导致无法启动。当前镜像中的 `MAME` 目录也使用
FBNeo，而不是另一套 MAME 核心。

## 已安装的核心

镜像包含 13 个 libretro 核心：

| 核心 | 镜像装配来源 |
|---|---|
| RetroArch 前端 | 从锁定的 `KanzakiK/a20-retroarch` 源码构建 |
| Flycast | 从锁定的 `KanzakiK/a20-flycast` 源码构建 |
| Mupen64Plus-Next | 从锁定的 `KanzakiK/a20-mupen64plus-next` 源码构建 |
| PPSSPP | 镜像装配时从锁定的上游源码构建 |
| FBNeo | 锁定的上游预编译产物 |
| Mednafen PCE Fast | 锁定的上游预编译产物 |
| ParaLLEl N64 | 锁定的上游预编译产物 |
| PCSX-ReARMed | 锁定的上游预编译产物 |
| Gambatte | Debian `libretro-gambatte` 包 |
| Genesis Plus GX | Debian `libretro-genesisplusgx` 包 |
| Mednafen WSWAN | Debian `libretro-beetle-wswan` 包 |
| mGBA | Debian `libretro-mgba` 包 |
| Nestopia | Debian `libretro-nestopia` 包 |
| Snes9x | Debian `libretro-snes9x` 包 |

另外还安装独立版 Flycast 和 PPSSPP。默认 ES-DE 定义中，Dreamcast 和 PSP 使用
独立版包装器，N64 通过 RetroArch 使用 Mupen64Plus-Next。

只有 Flycast、Mupen64Plus-Next、PPSSPP 和 RetroArch 为镜像重新编译；其余核心使用
锁定版本的 Debian 包或上游预编译产物，避免每次干净构建都把全部模拟器重编一遍。

![RetroArch 中运行的 GBA 游戏](../assets/images/gba-gameplay.png)

*RetroArch 通过 mGBA 运行 GBA ROM，实机约 60 FPS。*

## BIOS 与存档

RetroArch 的用户数据位于：

| 数据 | 路径 |
|---|---|
| BIOS/系统文件 | `/home/lordos/.config/retroarch/system` |
| 电池存档 | `/home/lordos/.config/retroarch/saves` |
| 即时存档 | `/home/lordos/.config/retroarch/states` |
| 截图 | `/home/lordos/.config/retroarch/screenshots` |
| RetroArch 日志 | `/home/lordos/.config/retroarch/logs/retroarch.log` |

独立版 Flycast 包装器还会搜索 `/roms/games/bios/dc`。部分 PlayStation、
Dreamcast 及其他平台功能需要用户从自己合法取得的硬件中转储 BIOS。

ROM、BIOS、存档和即时存档不会进入 Git 或发布归档。需要保留进度时，应备份 ext4
根分区或用户配置目录。

## 验证边界

运行包烟雾测试会加载全部 13 个核心，并用 GBA ROM 实际验证 mGBA；Flycast 与
PPSSPP 完成了独立窗口启动检查。公开包不包含合法的 N64、PSP、Dreamcast 测试
ROM，因此这三个平台只能确认核心加载和窗口启动，不能等同于所有游戏的兼容性保证。
