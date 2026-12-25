#!/usr/bin/env python3
"""Build ES-DE game lists and media links from A20 Pegasus metadata."""

from __future__ import annotations

import argparse
import os
import pathlib
import re
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field


DEFAULT_ES_HOME = pathlib.Path("/home/lordos/ES-DE")
DEFAULT_SYSTEMS_XML = (
    DEFAULT_ES_HOME / "custom_systems" / "es_systems.xml"
)
DEFAULT_ROM_ROOT = pathlib.Path("/roms/games/download")
DECLARED_ROM_ROOT = "/roms/games/download"


@dataclass
class PegasusRecord:
    fields: dict[str, str] = field(default_factory=dict)

    @property
    def display_name(self) -> str:
        return self.fields.get("game", "").strip()

    @property
    def rom_file(self) -> str:
        return self.fields.get("file", "").strip()


@dataclass
class Counters:
    games_checked: int = 0
    gamelists_added: int = 0
    gamelists_updated: int = 0
    media_added: int = 0
    media_updated: int = 0
    media_unchanged: int = 0
    missing_media: int = 0
    conflicts: int = 0
    warnings: int = 0


def parse_pegasus(path: pathlib.Path) -> list[PegasusRecord]:
    records: list[PegasusRecord] = []
    current: PegasusRecord | None = None
    for raw_line in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        key, value = line.split(":", 1)
        key = key.strip()
        value = value.strip()
        if key == "game":
            if current is not None and current.rom_file:
                records.append(current)
            current = PegasusRecord({"game": value})
        elif current is not None:
            current.fields[key] = value
    if current is not None and current.rom_file:
        records.append(current)
    return records


def parse_systems_xml(path: pathlib.Path) -> list[tuple[str, str]]:
    text = path.read_text(encoding="utf-8-sig")
    text = re.sub(r"^\s*<\?xml[^>]*\?>", "", text, count=1)
    try:
        root = ET.fromstring(text)
        systems = root.findall("./systemList/system")
    except ET.ParseError:
        root = ET.fromstring("<root>" + text + "</root>")
        systems = root.findall("./systemList/system")

    result: list[tuple[str, str]] = []
    for node in systems:
        name = (node.findtext("name") or "").strip()
        rom_path = (node.findtext("path") or "").strip()
        if name and rom_path:
            result.append((name, rom_path))
    return result


def portable_path(raw: str) -> str:
    value = raw.strip().replace("\\", "/")
    while value.startswith("./"):
        value = value[2:]
    return value


def resolve_under(base: pathlib.Path, raw: str) -> pathlib.Path:
    value = portable_path(raw)
    if not value:
        raise ValueError("empty path")
    candidate = pathlib.Path(value)
    if candidate.is_absolute():
        return candidate.resolve()
    resolved_base = base.resolve()
    resolved = (base / candidate).resolve()
    try:
        resolved.relative_to(resolved_base)
    except ValueError as exc:
        raise ValueError(f"path escapes platform directory: {raw}") from exc
    return resolved


def remap_system_path(
    declared_path: str, rom_root: pathlib.Path | None
) -> pathlib.Path | None:
    normalized = declared_path.replace("\\", "/").rstrip("/")
    if normalized == DECLARED_ROM_ROOT:
        suffix = ""
    elif normalized.startswith(DECLARED_ROM_ROOT + "/"):
        suffix = normalized[len(DECLARED_ROM_ROOT) + 1 :]
    elif rom_root is None and normalized.startswith("/roms/"):
        suffix = normalized[len("/roms/") :]
        rom_root = pathlib.Path("/roms")
    else:
        return None
    return rom_root / suffix if rom_root is not None else pathlib.Path(normalized)


def set_text(parent: ET.Element, tag: str, value: str) -> None:
    if not value:
        return
    child = parent.find(tag)
    if child is None:
        child = ET.SubElement(parent, tag)
    child.text = value


def canonical_gamelist_path(value: str) -> str:
    return portable_path(value).casefold()


def load_gamelist(path: pathlib.Path) -> tuple[ET.Element, dict[str, ET.Element]]:
    if not path.is_file():
        return ET.Element("gameList"), {}
    root = ET.parse(path).getroot()
    if root.tag != "gameList":
        raise ValueError(f"unexpected gamelist root <{root.tag}>: {path}")
    by_path: dict[str, ET.Element] = {}
    for game in root.findall("game"):
        raw_path = (game.findtext("path") or "").strip()
        if raw_path:
            by_path[canonical_gamelist_path(raw_path)] = game
    return root, by_path


def write_gamelist(path: pathlib.Path, root: ET.Element) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    ET.indent(root, space="  ")
    payload = (
        '<?xml version="1.0"?>\n'
        + ET.tostring(root, encoding="unicode")
        + "\n"
    )
    tmp = path.with_name("." + path.name + ".tmp")
    tmp.write_text(payload, encoding="utf-8", newline="\n")
    os.replace(tmp, path)


def sync_media_link(
    source: pathlib.Path,
    target: pathlib.Path,
    counters: Counters,
    apply: bool,
    kind: str,
) -> None:
    if not source.is_file():
        counters.missing_media += 1
        print(f"warning: missing {kind} asset: {source}", file=sys.stderr)
        return

    source_text = str(source.resolve())
    if target.is_symlink():
        current = os.readlink(target)
        current_path = pathlib.Path(current)
        if not current_path.is_absolute():
            current_path = (target.parent / current_path).resolve()
        if str(current_path) == source_text:
            counters.media_unchanged += 1
            return
        if apply:
            target.unlink()
            target.symlink_to(source_text, target_is_directory=False)
            counters.media_updated += 1
        return
    if target.exists():
        counters.conflicts += 1
        print(f"conflict: refusing to replace existing file {target}", file=sys.stderr)
        return
    if apply:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.symlink_to(source_text, target_is_directory=False)
    counters.media_added += 1


def update_game(
    game: ET.Element,
    *,
    gamelist_path: str,
    record: PegasusRecord,
) -> None:
    set_text(game, "path", gamelist_path)
    set_text(game, "name", record.display_name)
    set_text(game, "desc", record.fields.get("description", ""))
    set_text(game, "developer", record.fields.get("developer", ""))
    set_text(game, "sortname", record.fields.get("sort-by", ""))


def run(args: argparse.Namespace) -> int:
    es_home = args.es_home.resolve()
    rom_root = args.rom_root.resolve() if args.rom_root else None
    counters = Counters()
    mapped = [
        (name, path)
        for name, declared in parse_systems_xml(args.systems_xml)
        if (path := remap_system_path(declared, rom_root)) is not None
    ]
    if not mapped:
        print("error: no /roms systems found in es_systems.xml", file=sys.stderr)
        return 1

    gamelist_root = es_home / "gamelists"
    media_root = es_home / "downloaded_media"

    for system_name, platform_dir in mapped:
        metadata_path = platform_dir / "metadata.pegasus.txt"
        if not metadata_path.is_file():
            continue
        try:
            records = parse_pegasus(metadata_path)
        except OSError as exc:
            print(f"error: cannot read {metadata_path}: {exc}", file=sys.stderr)
            counters.conflicts += 1
            continue

        gamelist_path = gamelist_root / system_name / "gamelist.xml"
        try:
            root, existing = load_gamelist(gamelist_path)
        except (ET.ParseError, OSError, ValueError) as exc:
            print(f"error: cannot parse {gamelist_path}: {exc}", file=sys.stderr)
            counters.conflicts += 1
            continue
        local_added = 0
        local_updated = 0

        for record in records:
            counters.games_checked += 1
            if not record.display_name or not record.rom_file:
                counters.warnings += 1
                print(f"warning: incomplete game record in {metadata_path}", file=sys.stderr)
                continue
            try:
                rom_path = resolve_under(platform_dir, record.rom_file)
            except ValueError as exc:
                counters.conflicts += 1
                print(f"error: {metadata_path}: {exc}", file=sys.stderr)
                continue
            try:
                relative_rom = rom_path.relative_to(platform_dir.resolve())
            except ValueError:
                counters.conflicts += 1
                print(
                    f"error: ROM path must stay under {platform_dir}: {record.rom_file}",
                    file=sys.stderr,
                )
                continue
            relative_posix = relative_rom.as_posix()
            es_path = "./" + relative_posix
            key = canonical_gamelist_path(es_path)
            game = existing.get(key)
            if game is None:
                game = ET.SubElement(root, "game")
                existing[key] = game
                counters.gamelists_added += 1
                local_added += 1
            else:
                counters.gamelists_updated += 1
                local_updated += 1
            update_game(game, gamelist_path=es_path, record=record)

            media_dir = relative_rom.parent
            stem = relative_rom.stem
            for field_name, kind in (
                ("assets.box_front", "covers"),
                ("assets.video", "videos"),
            ):
                asset = record.fields.get(field_name, "").strip()
                if not asset:
                    continue
                try:
                    source = resolve_under(platform_dir, asset)
                except ValueError as exc:
                    counters.conflicts += 1
                    print(f"error: {metadata_path}: {exc}", file=sys.stderr)
                    continue
                target = (
                    media_root
                    / system_name
                    / kind
                    / media_dir
                    / (stem + source.suffix.lower())
                )
                sync_media_link(source, target, counters, args.apply, kind)

        if args.apply and (local_added or local_updated):
            try:
                write_gamelist(gamelist_path, root)
            except OSError as exc:
                print(f"error: cannot write {gamelist_path}: {exc}", file=sys.stderr)
                counters.conflicts += 1

    mode = "applied" if args.apply else "dry-run"
    print(
        f"{mode}: games={counters.games_checked} "
        f"gamelist_added={counters.gamelists_added} "
        f"gamelist_updated={counters.gamelists_updated} "
        f"media_added={counters.media_added} "
        f"media_updated={counters.media_updated} "
        f"media_unchanged={counters.media_unchanged} "
        f"missing_media={counters.missing_media} "
        f"conflicts={counters.conflicts}"
    )
    if not args.apply and (
        counters.gamelists_added
        or counters.gamelists_updated
        or counters.media_added
        or counters.media_updated
    ):
        print("rerun with --apply to write these changes")
    return 1 if counters.conflicts else 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--systems-xml",
        type=pathlib.Path,
        default=DEFAULT_SYSTEMS_XML,
        help="ES-DE A20 es_systems.xml",
    )
    parser.add_argument(
        "--rom-root",
        type=pathlib.Path,
        help="override the /roms/games/download prefix for offline datasets",
    )
    parser.add_argument(
        "--es-home",
        type=pathlib.Path,
        default=DEFAULT_ES_HOME,
        help="ES-DE data directory containing gamelists and downloaded_media",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="write changes; without this flag the command is a dry run",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.systems_xml.is_file():
        print(f"error: systems XML not found: {args.systems_xml}", file=sys.stderr)
        return 1
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
