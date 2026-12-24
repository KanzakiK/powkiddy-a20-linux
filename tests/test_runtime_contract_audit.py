#!/usr/bin/env python3
"""Offline tests for the A20 runtime-contract auditor."""

from __future__ import annotations

import copy
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from audit_runtime_contract import audit_report


def valid_report() -> dict:
    return {
        "identity": {
            "machine": "aarch64",
            "model": "Powkiddy A20 (S905D3)",
            "kernel": "6.18.66-ophub",
        },
        "systemd": {"default_target": "graphical.target"},
        "commands": {
            "retroarch": {"which": "/usr/local/bin/retroarch"},
            "a20-state": {"which": "/usr/local/bin/a20-state"},
            "a20-stated": {"which": "/usr/local/sbin/a20-stated"},
            "cage": {"which": "/usr/bin/cage"},
            "a20-locale": {"which": "/usr/local/sbin/a20-locale"},
            "a20-locale-switch": {
                "which": "/usr/local/bin/a20-locale-switch"
            },
        },
        "file_info": {
            "/usr/local/bin/retroarch": {
                "exists": True,
                "kind": "symlink",
                "symlink_target": "/usr/local/bin/a20-retroarch",
            },
            "/opt/a20/retroarch-gles3/bin/retroarch": {"exists": True},
            "/usr/share/libretro/assets/rgui/font/bitmap10x10_chn.bin": {
                "exists": True
            },
            "/etc/a20-locale.conf": {"exists": True},
            "/home/lordos": {
                "exists": True,
                "kind": "directory",
                "mode": "0o700",
                "uid": 1000,
                "gid": 1000,
            },
        },
        "a20_state": (
            "video compositor=cage route=handheld failed=0 error=''\n"
            "ui state=ACTIVE frontend=es cage=True es_ready=True "
            "error=''"
        ),
        "retroarch": {
            "effective_sw_gl": {
                "values": {
                    "menu_driver": "rgui",
                    "user_language": "12",
                    "assets_directory": "/usr/share/libretro/assets",
                    "config_save_on_exit": "false",
                    "core_info_cache_enable": "false",
                    "joypad_autoconfig_dir": (
                        "/home/lordos/.config/retroarch/autoconfig"
                    ),
                },
                "sources": {
                    "menu_driver": "global",
                    "user_language": "global",
                    "assets_directory": "global",
                    "config_save_on_exit": "global",
                    "core_info_cache_enable": "global",
                },
            },
            "autoconfig": {
                "effective": {
                    "values": {"input_menu_toggle_btn": "8"}
                }
            },
        },
        "es_de": {
            "find_rules": {"entries": ["retroarch"]},
            "systems": [
                {
                    "name": "gba",
                    "commands": [
                        {
                            "label": "mgba",
                            "command": "%EMULATOR_RETROARCH% %ROM%",
                        }
                    ],
                }
            ],
            "settings": {"ApplicationLanguage": "zh_CN"},
        },
        "packages": {
            "retroarch": "retroarch\tinstall ok installed\t1",
            "retroarch-assets": (
                "retroarch-assets\tinstall ok installed\t1"
            ),
        },
        "language": {
            "available_locales": ["en_US.utf8", "zh_CN.utf8"],
            "effective_process_locale": ["LANG=en_US.UTF-8"],
            "lordos": {"language": "zh-Hans"},
            "wiliwili": {"setting.app_lang": "zh-Hans"},
        },
        "runtime_state": {"/run/a20/state/ui.json": {"text": "{}"}},
        "development_residue": {
            "/root/k618src": {"exists": False},
            "/tmp/a20-build": {"exists": False},
        },
    }


class RuntimeContractAuditTests(unittest.TestCase):
    def test_valid_candidate_passes(self) -> None:
        audit = audit_report(valid_report(), mode="candidate")
        self.assertEqual(audit["status"], "pass", audit["violations"])
        self.assertEqual(audit["summary"]["violations"], 0)

    def test_reference_user_overrides_are_classified_not_failed(self) -> None:
        report = valid_report()
        values = report["retroarch"]["effective_sw_gl"]["values"]
        sources = report["retroarch"]["effective_sw_gl"]["sources"]
        values["assets_directory"] = "/usr/share/libretro/assets"
        values["core_info_cache_enable"] = "false"
        sources["assets_directory"] = "user"
        sources["core_info_cache_enable"] = "user"
        values["joypad_autoconfig_dir"] = "/etc/a20-retroarch/autoconfig"

        audit = audit_report(report, mode="reference")
        self.assertEqual(audit["status"], "pass", audit["violations"])
        names = {
            item["name"] for item in audit["reference_managed_differences"]
        }
        self.assertIn("managed_source.assets_directory", names)
        self.assertIn("managed_source.autoconfig_dir", names)

        candidate = audit_report(report, mode="candidate")
        self.assertEqual(candidate["status"], "fail")

    def test_missing_rgui_font_is_a_runtime_dependency_failure(self) -> None:
        report = valid_report()
        report["file_info"][
            "/usr/share/libretro/assets/rgui/font/bitmap10x10_chn.bin"
        ]["exists"] = False
        audit = audit_report(report, mode="reference")
        self.assertEqual(audit["status"], "fail")
        self.assertIn(
            "retroarch.rgui_chinese_font",
            {item["name"] for item in audit["violations"]},
        )

    def test_wrong_retroarch_entry_is_a_runtime_dependency_failure(self) -> None:
        report = valid_report()
        report["file_info"]["/usr/local/bin/retroarch"]["symlink_target"] = (
            "/opt/a20/retroarch-gles3/bin/retroarch"
        )
        audit = audit_report(report, mode="reference")
        self.assertEqual(audit["status"], "fail")
        self.assertIn(
            "retroarch_entry.target",
            {item["name"] for item in audit["violations"]},
        )

    def test_user_interface_language_change_does_not_fail(self) -> None:
        report = valid_report()
        report["retroarch"]["effective_sw_gl"]["values"][
            "user_language"
        ] = "0"
        report["language"]["lordos"]["language"] = "en"
        report["es_de"]["settings"]["ApplicationLanguage"] = "en_US"
        audit = audit_report(report, mode="candidate")
        self.assertEqual(audit["status"], "pass", audit["violations"])
        self.assertEqual(
            audit["user_state"]["ui_language"]["lordos"]["language"], "en"
        )

    def test_candidate_rejects_present_development_residue(self) -> None:
        report = valid_report()
        report["development_residue"]["/root/k618src"] = {
            "exists": True,
            "kind": "directory",
            "size": 4096,
        }
        reference = audit_report(copy.deepcopy(report), mode="reference")
        self.assertEqual(reference["status"], "pass")
        self.assertEqual(
            reference["summary"]["development_residue_present"], 1
        )

        candidate = audit_report(report, mode="candidate")
        self.assertEqual(candidate["status"], "fail")
        self.assertIn(
            "candidate.no_development_residue",
            {item["name"] for item in candidate["violations"]},
        )

    def test_runtime_caches_are_not_development_residue(self) -> None:
        report = valid_report()
        report["development_residue"] = {
            "/root/.cache": {
                "exists": True,
                "kind": "directory",
                "size": 4096,
            },
            "/home/lordos/.cache": {
                "exists": True,
                "kind": "directory",
                "size": 4096,
            },
        }
        audit = audit_report(report, mode="candidate")
        self.assertEqual(audit["status"], "pass", audit["violations"])
        self.assertEqual(audit["summary"]["development_residue_present"], 0)

    def test_candidate_rejects_lordos_home_owned_by_root(self) -> None:
        report = valid_report()
        report["file_info"]["/home/lordos"]["uid"] = 0
        report["file_info"]["/home/lordos"]["gid"] = 0
        audit = audit_report(report, mode="candidate")
        self.assertEqual(audit["status"], "fail")
        self.assertIn(
            "candidate.home_lordos.owner",
            {item["name"] for item in audit["violations"]},
        )

    def test_candidate_rejects_es_fallback_to_lordos(self) -> None:
        report = valid_report()
        report["a20_state"] = (
            "video compositor=cage failed=0 error=''\n"
            "ui state=ACTIVE frontend=lordos cage=False es_ready=False "
            "error='fell back'"
        )
        audit = audit_report(report, mode="candidate")
        self.assertEqual(audit["status"], "fail")
        names = {item["name"] for item in audit["violations"]}
        self.assertIn("candidate.default_frontend", names)
        self.assertIn("candidate.cage_ready", names)
        self.assertIn("candidate.es_ready", names)


if __name__ == "__main__":
    unittest.main()
