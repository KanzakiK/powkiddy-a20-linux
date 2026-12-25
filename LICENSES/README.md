# 许可证说明

根目录 `LICENSE` 的 MIT 许可证覆盖本仓库中由 Powkiddy A20 Linux 项目原创的脚本、平台
userspace 源码、构建/测试/安装工具和文档，但**不覆盖**带有其他许可证声明、来自上游或属于
上游衍生作品的目录与文件。文件或目录自带的 SPDX 标记、LICENSE/COPYING 和上游 README
优先。

## 范围

- A20 原创构建、部署、装配、测试和安装脚本：MIT。
- `platform/` 中 A20 原创 supervisor、输入守护进程、包装器、服务和 Android 引导工具：MIT。
- 自研内核模块按各自 SPDX 保持 GPL 兼容许可证：
  - `a20-axp209-psy`：`GPL-2.0-only`。
  - `a20-spk-ctl`：`GPL-2.0`。
- `configs/dts/`、内核配置以及从上游修改的文件保留其原始上游许可证；修改后的 9 个 A20
  子仓库各自携带上游 LICENSE/COPYING。
- `components/` 中未修改的上游子模块、复制到 `platform/` 的 UAPI 头文件、Broadcom 固件和
  其他第三方资源继续采用各自许可证，不因根目录 MIT 而重新授权。
- FBNeo 继续采用其非商业许可证，完整文本见
  `LICENSES/third-party/FBNeo-LICENSE.txt`。使用 FBNeo 的发行物不得销售、出租或从中营利，
  必须公开修改后的源码并附带完整许可证文本；不得分发没有合法权利的 ROM。

## 修改过的开源组件

| 组件 | 源码仓库 | 上游许可证 |
|---|---|---|
| Linux 内核 | `KanzakiK/a20-linux-kernel` | `GPL-2.0 WITH Linux-syscall-note` |
| 主线 U-Boot | `KanzakiK/a20-u-boot` | `GPL-2.0+` |
| meson-sm1-codecs | `KanzakiK/a20-meson-sm1-codecs` | `GPL-2.0` |
| LordOS | `KanzakiK/a20-lordos` | MIT |
| Cage | `KanzakiK/a20-cage` | MIT |
| ES-DE | `KanzakiK/a20-es-de` | MIT |
| Flycast | `KanzakiK/a20-flycast` | `GPL-2.0` |
| Mupen64Plus-Next | `KanzakiK/a20-mupen64plus-next` | `GPL-2.0` |
| RetroArch | `KanzakiK/a20-retroarch` | `GPL-3.0` |

PPSSPP、Wiliwili 等未建立 A20 源码 fork 的组件仍遵循各自上游许可证；其中 PPSSPP 为
`GPL-2.0-or-later`（含上游商业许可例外），Wiliwili 为 `GPL-3.0`。Release 运行包包含
这些组件的二进制，其源码、修改和许可证可从对应上游及 A20 公开仓库取得。
