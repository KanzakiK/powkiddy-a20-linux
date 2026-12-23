# U-Boot v13

- 上游：`https://github.com/u-boot/u-boot.git`
- 基线：`840658b093976390e9537724f802281c9c8439f5`（`v2021.07`）
- 补丁：`0001-a20-powkiddy-menu-v13.patch`
- 来源：`dtb-work/A20-U-Boot-v13-full-20261222.patch`
- 来源 SHA-256：`f36011c9d0aa19c350d8400226a0aaf418c5913cb6a9232b874fd742dcb61dae`

补丁在当前固定上游上通过 `git apply --check`。应用后的源码包含 A20 control DTS、bootmenu 输入、一次性 Android/USB 烧录标志、TF/eMMC UMS、MMC legacy 兼容、USB2 gadget 以及跳过 VIM3L 无效 MCU I2C 探测等 v13 修改。

板端 v13 padded 镜像 MD5 为 `38760a3e54f607f901e09f5778a033d3`。U-Boot 二进制包含构建时间，比较重建产物前必须固定 `SOURCE_DATE_EPOCH`。
