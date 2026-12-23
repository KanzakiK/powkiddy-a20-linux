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
