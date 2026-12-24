# Android boot guard and env patcher

这组工具负责保留 Android 侧对 eMMC env 首 64 KiB 的 Linux 链式启动保护，不包含任何设备原始镜像。

## 生成 env

先备份设备自己的 U-Boot env：

```sh
adb root
adb shell 'dd if=/dev/block/env bs=65536 count=1' > env-original-64k.bin
```

再从该设备的原始 env 生成链式版本：

```sh
python3 platform/android-boot/build-env.py \
  --input env-original-64k.bin \
  --output env-chain-64k.bin
```

生成器会：

- 校验输入 CRC32 和双 NUL 终止；
- 只替换唯一的 `bootcmd=`，保留设备自己的其他变量；
- 写入 `0x42` Android、`0x43` USB burn 和默认加载
  `0x26a080` 主线 U-Boot 的链式逻辑；
- 重算 CRC32 并再次解析验证。

不要把真实的 `env-original-64k.bin` 或 `env-chain-64k.bin` 提交到 Git。

## Android 守卫

- `a20-env-guard.sh` 安装到 `/vendor/bin/a20-env-guard.sh`。
- `a20_env_guard.rc` 安装到 `/vendor/etc/init/a20_env_guard.rc`。
- 生成的 64 KiB 镜像安装到 `/vendor/etc/a20-env-guard/env-chain-64k.bin`。

守卫按链式语义判断，而不是比较整块 env 的固定 MD5。需要固定本机生成结果时，可以通过
`A20_ENV_GUARD_EXPECTED_MD5` 设置可选校验值。

## 原厂 Android 上的一站式准备工具

`provision-a20-android.py` 默认只做 dry-run：通过 `adb` 以 root 读取设备的 `/dev/block/env`
（8 MiB）备份到指定工作目录，从该设备自己的前 64 KiB 生成链式 env，并核对主线 U-Boot
padded 文件的大小与 MD5。它不会在 dry-run 中写任何设备区域。

只有在明确授权后带上 `--apply` 才会写入：

- `/dev/block/env` 偏移 0 写入 64 KiB 链式 env；
- `/dev/block/env` 相对扇区 128（eMMC raw 0x26a080）写入 859648 字节 U-Boot；
- 立即分别读回并逐字节比较，失败即报错。

`--install-guard` 另外把 `a20-env-guard.sh`、rc 和该设备生成的链式 env 安装到 `/vendor`。
默认 U-Boot 路径为 `out/u-boot/uboot-v13-padded.bin`，默认校验 clean build padded MD5
`bf5ea5cf9743e41f35154f88aa909623`。写 eMMC 前必须确认连接的是原厂 Android 设备；公开文档不包含
设备原始 env 或固定二进制。

如果设备已经正确配置 env 和主线 U-Boot，只需要更新或修复 `/vendor` 中的 guard，可在明确授权后使用：

```sh
python3 platform/android-boot/provision-a20-android.py \
  --apply --install-guard --guard-only \
  --work-dir "$HOME/a20-guard-update-$(date +%Y%m%d)"
```

`--guard-only` 仍会只读备份设备 env、生成并复算链式 64 KiB 镜像，但不会写 `/dev/block/env` 或
U-Boot，只更新 `/vendor/bin`、`/vendor/etc/init` 和 `/vendor/etc/a20-env-guard` 中的 guard 资产。
写入后会逐文件回读 guard 脚本、rc 与链式 env，任一字节不一致都会报错退出。
