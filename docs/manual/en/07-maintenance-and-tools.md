# Maintenance, Diagnostics, and Tools

[Contents](README.md) | [Previous: ROM metadata](06-rom-metadata.md)

## Status and Control

`a20-stated` exposes the normal control interface. Most commands need `sudo`
because the control socket is privileged:

```sh
sudo a20-state status
sudo a20-state status --json
sudo a20-state ui-switch es
sudo a20-state ui-switch lordos
sudo a20-state locale zh-CN
sudo a20-state locale en-US
sudo a20-state power-menu open
sudo a20-state power-menu close
```

`a20-locale status` is read-only. The installer uses `a20-locale set` against
an offline rootfs; on a running system, use `a20-state locale` so the
supervisor can stop and restart the frontend safely.

The active and on-demand units are:

| Unit | Role |
|---|---|
| `a20-stated.service` | Display, audio, power, and frontend state machine |
| `a20-gamepad.service` | Standard gamepad, system keys, virtual mouse, and power gestures |
| `a20-uinput.service` | TCP 24801 keyboard/mouse injection |
| `a20-cpufreq-schedutil.service` | Apply the 100 ms `schedutil` rate limit |
| `a20-zram.service` | Configure zram |
| `a20-wifi-rebind.service` | Recover first-probe SDIO Wi-Fi |
| `a20-cage.service` | Cage + ES-DE session, started on demand |
| `lordos.service` | LordOS session, started on demand |

`a20-es-de.service`, `a20-cpufreq-axp209.service`, and `a20-battery.service`
are retained fallback paths and are disabled. `a20-keytest.service` is a
diagnostic unit and is disabled.

## Network and Security

USB NCM is `192.168.42.1`. Wi-Fi is managed by NetworkManager; configure it
from the desktop or with `nmcli`. Bluetooth uses BlueZ and can be managed with
`bluetoothctl`.

Change the default `lordos` password before joining an untrusted network:

```sh
passwd
```

The root password is locked by default. Do not unlock root SSH merely to copy
games; use `scp` to `/tmp` and `sudo mv` as described in the games chapter, or
mount the card on a PC.

The TCP 24801 injection service has no authentication. Disable it when remote
input is not needed:

```sh
sudo systemctl disable --now a20-uinput.service
```

## Logs and Health Checks

Useful checks:

```sh
sudo a20-state status
sudo journalctl -u a20-stated -b --no-pager
sudo journalctl -u a20-gamepad -b --no-pager
sudo journalctl -u a20-uinput -b --no-pager
sudo journalctl -u a20-wifi-rebind -b --no-pager
```

Application logs:

| Program | Log |
|---|---|
| ES-DE | `/home/lordos/ES-DE/logs/es_log.txt` |
| RetroArch | `/home/lordos/.config/retroarch/logs/retroarch.log` |
| Supervisor | `/run/a20/a20-stated.log` and its systemd journal |

The supervisor status is the quickest check for the actual owner of the
display route, audio route, frontend, and power state. A normal desktop state
shows `frontend=es` or `frontend=lordos`, a matching `route`, and
`desktop_ready=True`.

## Backup and Updates

There is no in-place over-the-air updater. The supported update paths are:

1. Install a verified runtime release to a spare TF card and test it.
2. Back up the current card or the p2 root filesystem and boot configuration,
   then switch cards.
3. For a source change, follow the repository verification and release flow.

Do not copy a new kernel, DTB, or U-Boot image over a working card without
preserving the previous boot files and keeping a rollback path. The [complete
reconstruction guide](../../repository/完整重建流程.md) and
[`build/verify-change.py`](../../../build/verify-change.py) select the smallest
required build set for a source change; a full component rebuild is not
required for every edit.

## Android Boot Guard

The Android-side guard under `platform/android-boot/` keeps the chain-loaded
`bootcmd` from being overwritten by a later Android boot. It is deliberately
separate from the Linux rootfs:

- `build-env.py` builds a 64 KiB chain environment from a real device backup.
- `provision-a20-android.py` performs a dry run, backs up the env partition,
  writes only after `--apply`, and reads back the result.
- `a20-env-guard.sh` and `a20_env_guard.rc` are installed to `/vendor` by
  `--install-guard`.
- `--guard-only` refreshes guard assets without rewriting the env or U-Boot
  region.

The tool never writes an Android image or a full eMMC backup into Git. Keep
device-specific backups outside the repository.

## Tool Inventory

| Tool | Location | Purpose | In runtime image |
|---|---|---|---|
| `a20-stated` | `platform/supervisor/` | Single state machine for video, audio, UI, power, and safe transitions | Yes |
| `a20-state` | `platform/supervisor/` | CLI for supervisor status and control | Yes |
| `a20-frontend-switch` | `platform/wrappers/` | LordOS/ES-DE switch wrapper for desktop shortcuts | Yes |
| `a20-locale-switch` | `platform/wrappers/` | Safe language-switch request wrapper | Yes |
| `a20-system-action` | `platform/wrappers/` | Fixed reboot/poweroff request wrapper | Yes |
| `a20-retroarch` / `retroarch` | `platform/wrappers/` | Selects A20 RetroArch configs and audio/Core layers | Yes |
| `a20-flycast` / `a20-ppsspp` | `platform/wrappers/` | Launch standalone emulators in the Wayland session | Yes |
| `a20-locale` | `platform/scripts/` | Atomic language-state backend used by the supervisor and installer | Yes |
| `a20-gamepad-std.py` | `platform/input/` | Standard Xbox 360 pad, virtual mouse, policy-aware key handling | Yes |
| `a20-uinput-server.py` | `platform/input/` | TCP 24801 keyboard/mouse injection | Yes |
| `a20-power-overlay` | `platform/power-overlay/` | Shared Wayland Continue/Reboot/Power-off menu | Yes |
| `a20-wifi-rebind` | `platform/scripts/` | First-boot SDIO Wi-Fi recovery | Yes |
| `a20-zram-setup.sh` | `platform/scripts/` | zram setup | Yes |
| `a20-cpufreq-schedutil` | `platform/scripts/` | Rate-limit CPU frequency changes | Yes |
| `a20-gadget-init.sh` | `platform/scripts/` | Early USB ACM/NCM gadget and SSH path | Yes |
| `a20-drm-switch` / `a20-kms-splash` | `platform/display/` | KMS route and boot splash helpers | Yes |
| `a20-usb-mode` | `platform/scripts/` | Experimental USB role diagnostic | Yes, not supported for host mode |
| `provision-a20-android.py` | `platform/android-boot/` | Preview/apply the Android boot preparation | Android-side tool |
| `install-a20-tf.sh` | `release/` | Build the runtime FAT32/ext4 card layout | Release installer |
| `sync-pegasus-to-esde.py` | `docs/manual/tools/` | Convert Pegasus metadata to ES-DE gamelists/media links | Manual helper, not in rootfs |
| `verify-change.py` | `build/` | Choose the minimal build and verification closure for a source change | Development tool |

MusicBox and YesPlayMusic scripts, the full Windows Android toolkit, Magisk
repair helpers, and one-off diagnostic scripts are development or maintenance
artifacts. They are not part of the clean runtime and should not be treated as
default user features.
