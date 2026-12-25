# Games, Emulator Cores, and Saves

[Contents](README.md) | [Previous: UI and input](04-ui-input-power.md) | [Next: ROM metadata](06-rom-metadata.md)

## ROM Directory Layout

The `/roms` partition is mounted read/write at `/roms`. ES-DE scans the
following platform directories under `/roms/games/download`:

| ES-DE system | Directory | Extensions | Launcher |
|---|---|---|---|
| CPS1 | `CPS1` | `.zip` | FBNeo |
| CPS2 | `CPS2` | `.zip` | FBNeo |
| CPS3 | `CPS3` | `.zip` | FBNeo |
| Dreamcast | `DC` | `.cdi`, `.chd` | Standalone Flycast |
| FBNeo | `FBA` | `.zip` | FBNeo |
| Game Boy | `GB` | `.gb` | Gambatte |
| Game Boy Advance | `GBA` | `.zip` | mGBA |
| Game Boy Color | `GBC` | `.gbc` | Gambatte |
| MAME directory | `MAME` | `.zip` | FBNeo |
| Mega Drive | `MD` | `.md`, `.smd`, `.gen` | Genesis Plus GX |
| Nintendo 64 | `N64` | `.z64`, `.n64` | Mupen64Plus-Next |
| Neo Geo | `NEOGEO` | `.zip` | FBNeo |
| NES | `NES` | `.nes`, `.fds` | Nestopia |
| PC Engine | `PCE` | `.zip` | Mednafen PCE Fast |
| PlayStation | `PS` | `.pbp`, `.chd`, `.img` | PCSX-ReARMed |
| PSP | `PSP` | `.iso` | Standalone PPSSPP |
| SNES | `SNES` | `.zip` | Snes9x |
| WonderSwan Color | `WSC` | `.ws`, `.wsc` | Mednafen WSWAN |

The custom `A20 System` entry is not a game platform. It contains the scripts
that switch back to LordOS and toggle the interface language.

![ES-DE GBA game list](../assets/images/es-de-game-list.zh-CN.png)

*The GBA game list scanned from `/roms/games/download/GBA`.*

## Add Games

The FAT32 `/roms` partition is normally owned by root. The simplest workflow
is to power off the A20, put the TF card in a PC, and copy files into the
matching directory under the `TF` partition.

On a running board, upload to `/tmp` as `lordos`, then move the files with
`sudo`:

```sh
scp game.zip lordos@192.168.42.1:/tmp/
ssh -t lordos@192.168.42.1
sudo mkdir -p /roms/games/download/GBA
sudo mv /tmp/game.zip /roms/games/download/GBA/
```

Use the exact extension accepted by the target system. The clean ES-DE
configuration has `ParseGamelistOnly=false`, so it scans these directories even
when no personal gamelist is present. Restart ES-DE after a large import, or
reload the game list from the menu.

For arcade systems, keep FBNeo-compatible parent and clone sets together.
Arcade ZIP contents and parent dependencies are version-specific; renaming an
arcade archive to a display title can break emulation. The `MAME` folder is
configured to launch FBNeo in this image, not a separate MAME core.

## Installed Cores

Thirteen libretro cores are available:

| Core | Source in the assembly |
|---|---|
| RetroArch frontend | Built from the pinned `KanzakiK/a20-retroarch` source |
| Flycast | Built from the pinned `KanzakiK/a20-flycast` source |
| Mupen64Plus-Next | Built from the pinned `KanzakiK/a20-mupen64plus-next` source |
| PPSSPP | Built from the pinned upstream source during A20 assembly |
| FBNeo | Pinned prebuilt upstream artifact |
| Mednafen PCE Fast | Pinned prebuilt upstream artifact |
| ParaLLEl N64 | Pinned prebuilt upstream artifact |
| PCSX-ReARMed | Pinned prebuilt upstream artifact |
| Gambatte | Debian `libretro-gambatte` package |
| Genesis Plus GX | Debian `libretro-genesisplusgx` package |
| Mednafen WSWAN | Debian `libretro-beetle-wswan` package |
| mGBA | Debian `libretro-mgba` package |
| Nestopia | Debian `libretro-nestopia` package |
| Snes9x | Debian `libretro-snes9x` package |

Standalone Flycast and PPSSPP binaries are also installed. The default
ES-DE system definitions use the standalone wrappers for Dreamcast and PSP,
while N64 uses Mupen64Plus-Next through RetroArch.

Only Flycast, Mupen64Plus-Next, PPSSPP, and RetroArch are rebuilt from source
for the image. The other cores use pinned Debian packages or pinned upstream
artifacts, so a clean build does not repeat all emulator compilation.

![GBA game running in RetroArch](../assets/images/gba-gameplay.png)

*A GBA ROM running through mGBA in RetroArch at approximately 60 FPS.*

## BIOS and Saves

RetroArch stores its system files, saves, states, and screenshots in the user
home:

| Data | Path |
|---|---|
| BIOS/system files | `/home/lordos/.config/retroarch/system` |
| Battery saves | `/home/lordos/.config/retroarch/saves` |
| Save states | `/home/lordos/.config/retroarch/states` |
| Screenshots | `/home/lordos/.config/retroarch/screenshots` |
| RetroArch log | `/home/lordos/.config/retroarch/logs/retroarch.log` |

The standalone Flycast wrapper also searches `/roms/games/bios/dc`. Some
PlayStation, Dreamcast, and other system features require BIOS images that
the user must supply from their own legally obtained hardware.

ROMs, BIOS files, saves, and states are deliberately excluded from Git and
release archives. Back up the ext4 root filesystem or the user configuration
directory if saves matter.

## Validation Boundaries

The runtime smoke suite loads all 13 cores and verifies a GBA ROM in mGBA.
Flycast and PPSSPP create standalone windows. Because no legal N64, PSP, or
Dreamcast test ROMs are included in the public release, those systems have
load and window checks rather than a universal game-compatibility guarantee.
