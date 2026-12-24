#!/usr/bin/env python3
"""Offline checks for the board runtime-contract probe."""

from __future__ import annotations

import importlib.util
import os
import pathlib
import tempfile
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
PROBE = REPO_ROOT / "tests/board_runtime_probe.py"


def load_probe():
    spec = importlib.util.spec_from_file_location("a20_runtime_probe", PROBE)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class RuntimeContractTests(unittest.TestCase):
    def test_config_layers_keep_last_source(self) -> None:
        probe = load_probe()
        layers = {
            "user": {
                "values": {
                    "assets_directory": "/usr/share/libretro/assets",
                    "menu_driver": "xmb",
                    "user_language": "0",
                }
            },
            "global": {
                "values": {
                    "menu_driver": "rgui",
                    "user_language": "12",
                }
            },
        }
        effective = probe.merge_layers(layers, ["user", "global"])
        self.assertEqual(effective["values"]["menu_driver"], "rgui")
        self.assertEqual(effective["values"]["user_language"], "12")
        self.assertEqual(
            effective["values"]["assets_directory"],
            "/usr/share/libretro/assets",
        )
        self.assertEqual(effective["sources"]["menu_driver"], "global")
        self.assertEqual(
            effective["sources"]["assets_directory"],
            "user",
        )

    def test_symlink_walk_records_target_without_following(self) -> None:
        probe = load_probe()
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            target_dir = root / "outside"
            target_dir.mkdir()
            (target_dir / "hidden").write_text("x", encoding="ascii")
            (root / "target").write_text("x", encoding="ascii")
            link = root / "entry"
            os.symlink("target", link)
            dir_link = root / "dir-entry"
            os.symlink("outside", dir_link)

            links = probe.walk_symlinks(str(root))

        by_path = {item["path"]: item["target"] for item in links}
        self.assertEqual(by_path[str(link)], "target")
        self.assertEqual(by_path[str(dir_link)], "outside")
        self.assertEqual(len(links), 2)

    def test_fragment_es_systems_file_is_parsed(self) -> None:
        probe = load_probe()
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "es_systems.xml"
            path.write_text(
                '<?xml version="1.0"?>\n'
                "<loadExclusive/>\n"
                "<systemList><system><name>gba</name>"
                '<command label="mgba">'
                "%EMULATOR_RETROARCH% -L core.so %ROM%"
                "</command></system></systemList>\n",
                encoding="ascii",
            )
            systems = probe.parse_es_systems(str(path))
        self.assertEqual(len(systems), 1)
        self.assertEqual(systems[0]["name"], "gba")
        self.assertEqual(
            systems[0]["commands"][0]["label"],
            "mgba",
        )

    def test_language_values_find_nested_locale_keys(self) -> None:
        probe = load_probe()
        values = probe.language_values(
            {
                "language": "zh-Hans",
                "nested": {
                    "app_language": "en",
                    "other": 7,
                },
            }
        )
        self.assertEqual(values["language"], "zh-Hans")
        self.assertEqual(values["nested.app_language"], "en")
        self.assertNotIn("nested.other", values)

    def test_fragment_es_settings_file_is_parsed(self) -> None:
        probe = load_probe()
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "es_settings.xml"
            path.write_text(
                '<?xml version="1.0"?>\n'
                '<string name="ApplicationLanguage" value="zh_CN" />\n'
                '<string name="ThemeLanguage" value="no" />\n',
                encoding="ascii",
            )
            values = probe.parse_selected_xml_settings(
                str(path),
                ("ApplicationLanguage", "ThemeLanguage"),
            )
        self.assertEqual(values["ApplicationLanguage"], "zh_CN")
        self.assertEqual(values["ThemeLanguage"], "no")


if __name__ == "__main__":
    unittest.main()
