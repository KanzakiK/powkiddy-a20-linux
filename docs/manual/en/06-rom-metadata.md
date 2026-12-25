# Unified ROM Metadata Management

[Contents](README.md) | [Previous: Games and cores](05-games-and-cores.md) | [Next: Maintenance and tools](07-maintenance-and-tools.md)

The A20 library uses the factory frontend's Pegasus-style metadata as the
source description, while ES-DE builds its own view from the same ROM files.
The portable model keeps every platform self-contained:

```text
/roms/games/download/GBA/
  game.zip
  game.png
  game.mp4
  metadata.pegasus.txt
```

Keep the ROM, cover, and video stems identical. Keep `metadata.pegasus.txt`
paths relative to the platform directory. This makes the same directory usable
on Android, on Linux, and from a card mounted on a PC. Do not copy Android
paths such as `/storage/emulated/0/...` into the shared metadata.

## Pegasus Metadata Format

A minimal platform file looks like this:

```text
collection: GBA
extensions: zip

game: Example Game
file: game.zip
sort-by: 001
developer: Example Developer
description: A short description.
assets.box_front: game.png
assets.video: game.mp4
```

The original Android frontend reads the display title, description, cover,
video, and sort key from this file. ES-DE still scans the same ROM directory,
but it uses its own `gamelist.xml` for text and its own media tree because
ES-DE 3.5 no longer reads `<image>` and `<video>` paths from a gamelist.

## ES-DE Derivation

The repository includes a documentation helper that derives ES-DE state from
the Pegasus record:

[`docs/manual/tools/sync-pegasus-to-esde.py`](../tools/sync-pegasus-to-esde.py)

It is a dry run by default. On the A20, copy it to `/tmp` and run it as
`lordos`:

```sh
scp docs/manual/tools/sync-pegasus-to-esde.py \
  lordos@192.168.42.1:/tmp/
ssh lordos@192.168.42.1
python3 /tmp/sync-pegasus-to-esde.py
python3 /tmp/sync-pegasus-to-esde.py --apply
```

The default paths are:

- Systems definition: `/home/lordos/ES-DE/custom_systems/es_systems.xml`
- ROM root: `/roms/games/download`
- ES-DE home: `/home/lordos/ES-DE`

For an offline card mounted elsewhere, override the paths:

```sh
python3 docs/manual/tools/sync-pegasus-to-esde.py \
  --systems-xml /mnt/card/home/lordos/ES-DE/custom_systems/es_systems.xml \
  --rom-root /mnt/card/roms/games/download \
  --es-home /mnt/card/home/lordos/ES-DE \
  --apply
```

The helper maps fields as follows:

| Pegasus field | ES-DE result |
|---|---|
| `game` | `<name>` |
| `file` | `<path>./file</path>` |
| `sort-by` | `<sortname>` |
| `developer` | `<developer>` |
| `description` | `<desc>` |
| `assets.box_front` | Symlink under `downloaded_media/<system>/covers/` |
| `assets.video` | Symlink under `downloaded_media/<system>/videos/` |

It updates existing gamelist entries while preserving unmanaged fields such as
favorites and play counts. It does not modify ROMs or Pegasus metadata, does
not delete unmatched entries, and refuses to replace a regular media file with
a symlink. A conflict makes the command exit with status 1.

Restart ES-DE after `--apply`, for example by switching to LordOS and back:

```sh
sudo a20-state ui-switch lordos
sudo a20-state ui-switch es
```

The ES-DE scraper can also fill missing names and media directly. Using the
Pegasus file as the shared source and running the converter gives consistent
bilingual titles, covers, and videos across both frontends without keeping
two hand-edited libraries.

The helper is distributed with the manual, not copied into the prebuilt rootfs
by the current release. It uses only the Python 3 standard library.
