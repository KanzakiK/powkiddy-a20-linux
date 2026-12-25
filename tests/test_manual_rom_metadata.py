#!/usr/bin/env python3
"""Offline tests for the documented Pegasus-to-ES-DE metadata helper."""

from __future__ import annotations

import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "docs" / "manual" / "tools" / "sync-pegasus-to-esde.py"


class PegasusToEsdeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.temp.name)
        self.rom_root = self.root / "roms"
        self.platform = self.rom_root / "GBA"
        self.platform.mkdir(parents=True)
        self.es_home = self.root / "ES-DE"
        self.systems_xml = self.root / "es_systems.xml"
        self.systems_xml.write_text(
            "<?xml version=\"1.0\"?>\n"
            "<loadExclusive/>\n"
            "<systemList><system>"
            "<name>gba</name>"
            "<path>/roms/games/download/GBA</path>"
            "</system></systemList>\n",
            encoding="utf-8",
        )
        (self.platform / "test.zip").write_bytes(b"rom")
        (self.platform / "test.png").write_bytes(b"cover")
        (self.platform / "test.mp4").write_bytes(b"video")
        self.metadata = self.platform / "metadata.pegasus.txt"
        self.metadata.write_text(
            "collection: GBA\n"
            "extensions: zip\n\n"
            "game: Test Game\n"
            "file: test.zip\n"
            "sort-by: 001\n"
            "description: A test entry.\n"
            "developer: Example Developer\n"
            "assets.box_front: test.png\n"
            "assets.video: test.mp4\n",
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        self.temp.cleanup()

    def run_tool(self, *extra: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "--systems-xml",
                str(self.systems_xml),
                "--rom-root",
                str(self.rom_root),
                "--es-home",
                str(self.es_home),
                *extra,
            ],
            check=False,
            capture_output=True,
            text=True,
        )

    def test_dry_run_is_read_only(self) -> None:
        result = self.run_tool()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("games=1", result.stdout)
        self.assertIn("gamelist_added=1", result.stdout)
        self.assertFalse((self.es_home / "gamelists").exists())
        self.assertFalse((self.es_home / "downloaded_media").exists())

    def test_apply_writes_gamelist_and_media_links(self) -> None:
        result = self.run_tool("--apply")
        self.assertEqual(result.returncode, 0, result.stderr)
        gamelist = self.es_home / "gamelists" / "gba" / "gamelist.xml"
        root = ET.parse(gamelist).getroot()
        game = root.find("game")
        self.assertIsNotNone(game)
        assert game is not None
        self.assertEqual(game.findtext("name"), "Test Game")
        self.assertEqual(game.findtext("path"), "./test.zip")
        self.assertEqual(game.findtext("sortname"), "001")
        self.assertEqual(game.findtext("desc"), "A test entry.")
        self.assertEqual(game.findtext("developer"), "Example Developer")
        cover = (
            self.es_home
            / "downloaded_media"
            / "gba"
            / "covers"
            / "test.png"
        )
        video = (
            self.es_home
            / "downloaded_media"
            / "gba"
            / "videos"
            / "test.mp4"
        )
        if os.name == "nt":
            self.assertTrue(cover.exists())
            self.assertTrue(video.exists())
        else:
            self.assertTrue(cover.is_symlink())
            self.assertTrue(video.is_symlink())

    def test_apply_preserves_user_fields(self) -> None:
        gamelist = self.es_home / "gamelists" / "gba" / "gamelist.xml"
        gamelist.parent.mkdir(parents=True)
        gamelist.write_text(
            '<?xml version="1.0"?>\n'
            "<gameList><game>"
            "<path>./test.zip</path>"
            "<name>Old Name</name>"
            "<favorite>true</favorite>"
            "<playcount>3</playcount>"
            "</game></gameList>\n",
            encoding="utf-8",
        )
        result = self.run_tool("--apply")
        self.assertEqual(result.returncode, 0, result.stderr)
        root = ET.parse(gamelist).getroot()
        game = root.find("game")
        self.assertIsNotNone(game)
        assert game is not None
        self.assertEqual(game.findtext("name"), "Test Game")
        self.assertEqual(game.findtext("favorite"), "true")
        self.assertEqual(game.findtext("playcount"), "3")

    def test_regular_media_file_is_a_conflict(self) -> None:
        conflict = (
            self.es_home
            / "downloaded_media"
            / "gba"
            / "covers"
            / "test.png"
        )
        conflict.parent.mkdir(parents=True)
        conflict.write_bytes(b"existing")
        result = self.run_tool("--apply")
        self.assertEqual(result.returncode, 1)
        self.assertIn("conflict: refusing", result.stderr)
        self.assertEqual(conflict.read_bytes(), b"existing")

    def test_windows_style_media_paths_are_portable(self) -> None:
        self.metadata.write_text(
            "game: Portable Entry\n"
            "file: test.zip\n"
            "assets.box_front: media\\cover.png\n",
            encoding="utf-8",
        )
        media_dir = self.platform / "media"
        media_dir.mkdir()
        (media_dir / "cover.png").write_bytes(b"cover")
        result = self.run_tool("--apply")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("media_added=1", result.stdout)


if __name__ == "__main__":
    unittest.main()
