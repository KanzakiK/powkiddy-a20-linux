#!/usr/bin/env python3
"""Offline tests for the A20 managed language profile."""

from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
TOOL = REPO_ROOT / "platform/scripts/a20-locale"


def write(path: pathlib.Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class A20LocaleTests(unittest.TestCase):
    def make_root(self, tmp: str) -> pathlib.Path:
        root = pathlib.Path(tmp)
        write(root / "etc/a20-locale.conf", "A20_LOCALE=zh-CN\n")
        write(
            root / "etc/locale.conf",
            "# generated\nLANG=en_US.UTF-8\nLANGUAGE=en_US.UTF-8\n"
            "LC_TIME=en_US.UTF-8\nLC_MESSAGES=en_US.UTF-8\n",
        )
        default_locale = root / "etc/default/locale"
        default_locale.parent.mkdir(parents=True, exist_ok=True)
        os.symlink("../locale.conf", default_locale)
        write(
            root / "home/lordos/.config/locale.conf",
            "LANG=en_US.UTF-8\nLC_TIME=zh_CN.UTF-8\n",
        )
        write(
            root / "home/lordos/.config/lordos/settings.json",
            json.dumps(
                {
                    "schema": 11,
                    "theme": "default",
                    "desktopChosen": True,
                    "firstStart": None,
                    "welcomeShown": True,
                    "power": {
                        "offAC": 0,
                        "offBattery": 0,
                        "lockDelay": -1,
                        "sleepAC": 0,
                        "sleepBattery": 0,
                        "lowBattery": True,
                        "menuPercent": True,
                    },
                    "language": "zh-Hans",
                    "languages": ["zh-Hans", "en"],
                    "loginLanguage": None,
                }
            ),
        )
        write(
            root / "home/lordos/ES-DE/settings/es_settings.xml",
            '<?xml version="1.0"?>\n'
            '<bool name="ParseGamelistOnly" value="false" />\n'
            '<string name="ApplicationLanguage" value="zh_CN" />\n'
            '<string name="ScraperLanguage" value="zh" />\n'
            '<string name="ThemeLanguage" value="zh_CN" />\n',
        )
        write(
            root / "etc/a20-retroarch.cfg",
            'menu_driver = "rgui"\nuser_language = "12"\n'
            'assets_directory = "/usr/share/libretro/assets"\n',
        )
        write(
            root / "home/lordos/.config/wiliwili/wiliwili_config.json",
            json.dumps(
                {
                    "setting": {
                        "player_hwdec": True,
                        "app_lang": "zh-Hans",
                    },
                    "custom": 7,
                }
            ),
        )
        write(
            root / "home/lordos/ES-DE/custom_systems/es_systems.xml",
            '<?xml version="1.0"?>\n'
            "<systemList>\n"
            "    <system>\n"
            "        <name>cps1</name>\n"
            "        <fullname>CPS1 街机</fullname>\n"
            "        <path>/roms/games/download/CPS1</path>\n"
            "    </system>\n"
            "    <system>\n"
            "        <name>a20-switch</name>\n"
            "        <fullname>A20 系统</fullname>\n"
            "        <path>/home/lordos/ES-DE/a20-switch</path>\n"
            "    </system>\n"
            "</systemList>\n",
        )
        return root

    def run_tool(
        self,
        root: pathlib.Path,
        *args: str,
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(TOOL), "--root", str(root), *args],
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )

    def test_switch_round_trip_preserves_region_and_unrelated_settings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = self.make_root(tmp)
            result = self.run_tool(root, "set", "en-US")
            self.assertEqual(result.returncode, 0, result.stderr)

            self.assertIn(
                "A20_LOCALE=en-US\n",
                (root / "etc/a20-locale.conf").read_text(encoding="utf-8"),
            )
            self.assertTrue((root / "etc/default/locale").is_symlink())
            system_locale = (root / "etc/locale.conf").read_text(
                encoding="utf-8"
            )
            self.assertIn("LANG=en_US.UTF-8\n", system_locale)
            self.assertIn("LANGUAGE=en\n", system_locale)
            self.assertIn("LC_MESSAGES=en_US.UTF-8\n", system_locale)
            user_locale = (
                root / "home/lordos/.config/locale.conf"
            ).read_text(encoding="utf-8")
            self.assertIn("LC_TIME=zh_CN.UTF-8\n", user_locale)

            lordos = json.loads(
                (root / "home/lordos/.config/lordos/settings.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual(lordos["language"], "en")
            self.assertEqual(lordos["loginLanguage"], "en")
            self.assertEqual(lordos["languages"], ["en", "zh-Hans"])
            self.assertEqual(lordos["theme"], "default")
            self.assertIs(lordos["desktopChosen"], True)
            self.assertIsNone(lordos["firstStart"])
            self.assertIs(lordos["welcomeShown"], True)
            self.assertEqual(lordos["power"]["offAC"], 0)
            self.assertEqual(lordos["power"]["offBattery"], 0)
            self.assertEqual(lordos["power"]["lockDelay"], -1)
            self.assertEqual(lordos["power"]["sleepAC"], 0)
            self.assertEqual(lordos["power"]["sleepBattery"], 0)

            retroarch = (root / "etc/a20-retroarch.cfg").read_text(
                encoding="utf-8"
            )
            self.assertIn('menu_driver = "rgui"\n', retroarch)
            self.assertIn('user_language = "0"\n', retroarch)

            es_settings = (
                root / "home/lordos/ES-DE/settings/es_settings.xml"
            ).read_text(encoding="utf-8")
            self.assertIn(
                '<string name="ApplicationLanguage" value="en_US" />',
                es_settings,
            )
            self.assertIn(
                '<string name="ThemeLanguage" value="en_US" />',
                es_settings,
            )
            self.assertIn(
                '<string name="ScraperLanguage" value="en" />',
                es_settings,
            )
            es_systems = (
                root / "home/lordos/ES-DE/custom_systems/es_systems.xml"
            ).read_text(encoding="utf-8")
            self.assertIn("<fullname>CPS1 Arcade</fullname>", es_systems)
            self.assertIn("<fullname>A20 System</fullname>", es_systems)
            self.assertNotIn("A20 系统", es_systems)

            wiliwili = json.loads(
                (
                    root / "home/lordos/.config/wiliwili/wiliwili_config.json"
                ).read_text(encoding="utf-8")
            )
            self.assertEqual(wiliwili["setting"]["app_lang"], "en-US")
            self.assertTrue(wiliwili["setting"]["player_hwdec"])
            self.assertEqual(wiliwili["custom"], 7)

            result = self.run_tool(root, "set", "zh-CN")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(
                self.run_tool(root, "status").stdout.strip(),
                "zh-CN",
            )
            lordos = json.loads(
                (root / "home/lordos/.config/lordos/settings.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual(lordos["language"], "zh-Hans")
            self.assertEqual(lordos["languages"], ["zh-Hans", "en"])
            self.assertEqual(lordos["theme"], "default")
            self.assertIs(lordos["desktopChosen"], True)
            self.assertIsNone(lordos["firstStart"])
            self.assertIs(lordos["welcomeShown"], True)
            self.assertEqual(lordos["power"]["lockDelay"], -1)
            self.assertEqual(lordos["power"]["offBattery"], 0)
            es_systems = (
                root / "home/lordos/ES-DE/custom_systems/es_systems.xml"
            ).read_text(encoding="utf-8")
            self.assertIn("<fullname>CPS1 街机</fullname>", es_systems)
            self.assertIn("<fullname>A20 系统</fullname>", es_systems)
            self.assertNotIn("A20 System", es_systems)

    def test_invalid_locale_is_rejected_without_writes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = self.make_root(tmp)
            before = (root / "etc/a20-locale.conf").read_bytes()
            result = self.run_tool(root, "set", "fr-FR")
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(
                (root / "etc/a20-locale.conf").read_bytes(),
                before,
            )

    def test_missing_component_files_are_created(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            write(
                root / "etc/a20-retroarch.cfg",
                'menu_driver = "rgui"\n',
            )
            result = self.run_tool(root, "set", "zh-CN")
            self.assertEqual(result.returncode, 0, result.stderr)
            es_settings = (
                root / "home/lordos/ES-DE/settings/es_settings.xml"
            ).read_text(encoding="utf-8")
            self.assertIn(
                '<string name="ApplicationLanguage" value="zh_CN" />',
                es_settings,
            )
            self.assertIn('user_language = "12"', (
                root / "etc/a20-retroarch.cfg"
            ).read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
