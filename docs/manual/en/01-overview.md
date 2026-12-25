# System Overview and Features

[Contents](README.md) | [Next: Installation and first boot](02-install-and-first-boot.md)

Powkiddy A20 Linux keeps the factory Android installation on eMMC and runs a
mainline Linux system from a TF card. The card contains a FAT32 `/roms`
partition and an ext4 root filesystem. A chain-loaded mainline U-Boot starts
the Linux kernel without replacing the vendor BL2/BL31 boot stages.

![ES-DE system browser](../assets/images/es-de-system-browser.en-US.png)

*ES-DE run by Cage on the A20, shown over HDMI.*

## Product Scope

The public runtime combines:

- Mainline U-Boot v13 with the A20 boot menu, input handling, AXP209 setup, and
  one-shot Android or USB-burn flags.
- Mainline Linux `6.18.66-ophub` with the A20 DTB, seven CPU operating points,
  ST7701S DSI, HDMI, OSD2 cursor, AXP209 power data, Wi-Fi, Bluetooth, and
  supported media modules.
- Debian Trixie with Armbian packaging, a 1 GiB zstd zram device, a 2 GiB
  swapfile, USB NCM networking, NetworkManager, OpenSSH, and diagnostic tools.
- LordOS 0.8.10 and ES-DE 3.5 under Cage. `a20-stated` is the only owner of
  display, audio, and frontend transitions.
- RetroArch, 13 libretro cores, standalone Flycast and PPSSPP, and a curated
  Wiliwili SDL2 build.
- One managed language state that updates system messages, LordOS, ES-DE,
  RetroArch RGUI, Wiliwili, ES-DE system names, and gamepad notifications.
- A standard Xbox 360 virtual gamepad, virtual mouse mode, remote uinput
  injection, and a shared Wayland power-menu overlay.
- Android-side tools for generating the chain environment, installing the
  `/vendor` boot guard, and keeping the original Android boot path intact.

## UI Layout

ES-DE is the default frontend. The custom `A20 System` entry contains the
scripts that switch back to LordOS and toggle the language. In ES-DE, the
library is grouped by the platform directory names in `/roms/games/download`.

LordOS is the second full desktop. Its Flow theme starts directly without the
first-run style wizard. The desktop includes shortcuts for `Switch to ES-DE`
and WiliWili; `Switch Language` is available from the launcher.

![RetroArch RGUI in Simplified Chinese](../assets/images/retroarch-rgui.zh-CN.jpg)

*RetroArch uses the RGUI menu with a bundled Simplified Chinese font.*

## Included and Not Included

The latest runtime archive contains the prebuilt root filesystem, boot files,
U-Boot, the TF installer, and Android boot-preparation tools.

It does not contain ROMs, BIOS or firmware dumps, save files, private keys,
Wi-Fi credentials, personal settings, or Android partition images. The
current clean image also does not bundle MusicBox, YesPlayMusic, or the full
Windows Android repair toolkit used during development. Those were evaluated
or kept as maintenance helpers, not as default runtime applications.

## Release Model

Users can install a published runtime bundle without compiling anything. The
superproject and its pinned component repositories remain available for
reproducible builds and targeted maintenance.

`build/verify-change.py` selects a smaller build and validation set based on
changed paths. Full component rebuilds are reserved for release work or shared
toolchain changes. See the [repository documentation](../../repository/README.md)
for the build and release process.
