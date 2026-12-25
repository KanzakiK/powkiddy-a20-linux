# Installation and First Boot

[Contents](README.md) | [Previous: Overview](01-overview.md) | [Next: Hardware matrix](03-hardware-matrix.md)

Installing the prepared runtime does not require a compiler. Download the
latest archive and its `.sha256` file from
<https://github.com/KanzakiK/powkiddy-a20-linux/releases/latest>.

## Requirements and Safety

- A Powkiddy A20 whose factory Android installation is still present on eMMC.
- A blank TF card with at least 16 GB nominal capacity.
- Linux or WSL with `sfdisk`, `mkfs.vfat`, `mtools`, `e2fsprogs`, `zstd`, `tar`,
  `python3`, `openssl`, and standard coreutils.
- About 8 GiB of disk-backed scratch space. Do not use a small tmpfs.
- Explicit confirmation of the target block device. Writing erases the whole
  card.

Keep a known-good card or partition backup before replacing a working system.
The installer refuses mounted targets and supports a dry run without `--apply`.

## Write the TF Card

Verify the downloaded archive, extract it, and confirm the target device with
`lsblk`. Create a 32 GiB rootfs on larger cards while leaving the remaining
space in the FAT32 `/roms` partition:

```sh
sudo sh install-a20-tf.sh --target /dev/sdX \
  --root-gb 32 --language zh-CN
```

Review the reported layout. Write the card only after confirming `/dev/sdX`:

```sh
sudo sh install-a20-tf.sh --target /dev/sdX \
  --root-gb 32 --language en-US --apply
```

Without credential options, the installer creates `lordos` with password
`1234`, keeps the root password locked, and allows `sudo` with the `lordos`
password. It also supports:

- `--ssh-key ~/.ssh/id_ed25519.pub` for public-key access.
- `--root-password-hash-file /path/to/hash` for a pre-generated root password
  hash.
- `--language zh-CN` or `--language en-US` to set the initial managed language.

Small cards automatically fall back to a 512 MiB boot/ROM partition. In all
cases the installer creates only a FAT32 partition labelled `TF` and an ext4
partition labelled `armbian-rootfs`.

## Prepare the Android Boot Chain

Writing the TF card does not change eMMC. With the board booted into the
original Android system and root ADB available, review the Android boot tool
in dry-run mode first:

```sh
python3 platform/android-boot/provision-a20-android.py \
  --work-dir "$HOME/a20-provision" \
  --uboot out/u-boot/uboot-v13-padded.bin
```

The dry run reads the device's own `/dev/block/env`, generates a chain-loaded
environment, and installs nothing. After reviewing the generated files and
U-Boot checksum, an explicitly authorized write uses:

```sh
python3 platform/android-boot/provision-a20-android.py \
  --work-dir "$HOME/a20-provision" \
  --uboot out/u-boot/uboot-v13-padded.bin \
  --apply --install-guard
```

This writes only the Android env region and the reserved mainline-U-Boot
region, reads both back for verification, and installs the `/vendor` guard.
It does not replace BL2, BL31, or unrelated Android partitions.

If a device already has the correct env and U-Boot, update only the guard with
`--apply --install-guard --guard-only`.

The chain uses three cases:

| One-shot value | Next boot target |
|---|---|
| `0x42` | Factory Android |
| `0x43` | Factory Amlogic USB burn |
| Missing, clear, or unrelated | Mainline U-Boot from the TF card |

The guard restores the chain `bootcmd` only when it is missing; it does not
compare the whole environment by a fixed hash.

## First Boot

ES-DE is the default frontend, and the supervisor selects HDMI or the internal
DSI panel automatically. USB NCM is available at `192.168.42.1`.

Default access:

| Credential | Default |
|---|---|
| Local and SSH login | `lordos` |
| Password | `1234` |
| `sudo` | Uses the `lordos` password |
| root SSH password | Locked |

The LordOS user profile is configured for desktop auto-login; this does not
remove the OS account password or grant a root password. Change the password
before connecting to an untrusted Wi-Fi network:

```sh
passwd
```

Connect over USB NCM from the PC side with:

```sh
ssh lordos@192.168.42.1
```

The host interface needs an address in `192.168.42.0/24`; the board itself is
`192.168.42.1`.

## Initial Language

The default language is `zh-CN` unless the installer was run with
`--language en-US`. Both languages are installed in the image and can be
switched later without rewriting the card. See
[Frontends, input, power, and language](04-ui-input-power.md).
