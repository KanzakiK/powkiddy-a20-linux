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
        "systemd": {
            "default_target": "graphical.target",
            "failed_units": [],
            "units": {
                "a20-es-de.service": "ActiveState=inactive\nUnitFileState=disabled",
                "a20-keytest.service": "ActiveState=inactive\nUnitFileState=disabled",
                "a20-cpufreq-axp209.service": (
                    "ActiveState=inactive\nUnitFileState=disabled"
                ),
                "a20-battery.service": "ActiveState=inactive\nUnitFileState=disabled",
                "chrony-wait.service": "ActiveState=inactive\nUnitFileState=disabled",
                "a20-stated.service": "ActiveState=active\nUnitFileState=enabled",
                "a20-gamepad.service": "ActiveState=active\nUnitFileState=enabled",
                "a20-uinput.service": "ActiveState=active\nUnitFileState=enabled",
                "a20-cpufreq-schedutil.service": (
                    "ActiveState=active\nUnitFileState=enabled"
                ),
                "user@1000.service": "ActiveState=active\nUnitFileState=static",
            },
        },
        "hardware": {
            "cpufreq": {
                "governor": "schedutil",
                "max_khz": "1800000",
                "rate_limit_us": "100000",
                "available_frequencies": [
                    1000000,
                    1200000,
                    1404000,
                    1500000,
                    1608000,
                    1704000,
                    1800000,
                ],
            },
            "display": {
                "connectors": {
                    "DSI-1": {
                        "status": "connected",
                        "enabled": "enabled",
                        "modes": ["640x480"],
                    }
                },
                "cage_environments": [
                    {"WLR_SCENE_DISABLE_DIRECT_SCANOUT": "1"}
                ],
            },
            "network": {
                "wlan0_present": True,
                "hci0": "UP RUNNING",
            },
            "power": {
                "axp209-battery": {
                    "type": "Battery",
                    "status": "Charging",
                }
            },
            "input": {
                "names": [
                    "gpio-keys-polled",
                    "adc-keys",
                    "Microsoft X-Box 360 pad",
                ],
                "uinput": True,
            },
            "user_systemd": {
                "units": {
                    "pipewire.service": "ActiveState=active",
                    "pipewire-pulse.service": "ActiveState=active",
                    "wireplumber.service": "ActiveState=active",
                    "filter-chain.service": "ActiveState=inactive",
                },
                "wpctl_status": "A20 Analog dmix\nA20 HDMI dmix",
            },
        },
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
            "/home/lordos/Desktop/a20-switch-es.desktop": {"exists": True},
            "/home/lordos/.local/share/applications/a20-switch-es.desktop": {
                "exists": True
            },
            "/opt/a20/es-de/resources/graphics/window_icon_256.png": {
                "exists": True
            },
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
                    "name": "cps1",
                    "fullname": "CPS1 街机",
                    "commands": [],
                },
                {
                    "name": "cps2",
                    "fullname": "CPS2 街机",
                    "commands": [],
                },
                {
                    "name": "mame",
                    "fullname": "MAME 街机",
                    "commands": [],
                },
                {
                    "name": "gba",
                    "fullname": "Nintendo Game Boy Advance",
                    "commands": [
                        {
                            "label": "mgba",
                            "command": "%EMULATOR_RETROARCH% %ROM%",
                        }
                    ],
                },
                {
                    "name": "a20-switch",
                    "fullname": "A20 系统",
                    "commands": [],
                },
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
            "a20_locale": {"A20_LOCALE": "zh-CN"},
            "available_locales": ["en_US.utf8", "zh_CN.utf8"],
            "effective_process_locale": ["LANG=en_US.UTF-8"],
            "lordos": {"language": "zh-Hans"},
            "wiliwili": {"setting.app_lang": "zh-Hans"},
        },
        "runtime_state": {
            "/run/a20/state/ui.json": {"text": "{}"},
            "/run/a20/state/audio.json": {
                "json": {
                    "pipewire_pending": False,
                    "last_error": "",
                    "expected_sink": "a20-analog-dmix",
                    "pipewire_sink": "a20-analog-dmix",
                }
            },
        },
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
        report["language"]["a20_locale"]["A20_LOCALE"] = "en-US"
        by_name = {
            item["name"]: item for item in report["es_de"]["systems"]
        }
        by_name["cps1"]["fullname"] = "CPS1 Arcade"
        by_name["cps2"]["fullname"] = "CPS2 Arcade"
        by_name["mame"]["fullname"] = "MAME Arcade"
        by_name["a20-switch"]["fullname"] = "A20 System"
        audit = audit_report(report, mode="candidate")
        self.assertEqual(audit["status"], "pass", audit["violations"])
        self.assertEqual(
            audit["user_state"]["ui_language"]["lordos"]["language"], "en"
        )

    def test_candidate_rejects_unlocalized_es_system_names(self) -> None:
        report = valid_report()
        report["language"]["a20_locale"]["A20_LOCALE"] = "en-US"
        audit = audit_report(report, mode="candidate")
        self.assertEqual(audit["status"], "fail")
        names = {item["name"] for item in audit["violations"]}
        self.assertIn("candidate.es_system_names.a20-switch", names)
        self.assertIn("candidate.es_system_names.cps1", names)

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

    def test_candidate_rejects_failed_units_and_stale_enablement(self) -> None:
        report = valid_report()
        report["systemd"]["failed_units"] = [
            "a20-es-de.service",
            "a20-keytest.service",
        ]
        report["systemd"]["units"]["a20-es-de.service"] = (
            "ActiveState=failed\nUnitFileState=enabled"
        )
        audit = audit_report(report, mode="candidate")
        self.assertEqual(audit["status"], "fail")
        names = {item["name"] for item in audit["violations"]}
        self.assertIn("candidate.no_failed_units", names)
        self.assertIn("candidate.a20-es-de.service.disabled", names)

    def test_candidate_rejects_echo_cancel_and_bad_cpu_contract(self) -> None:
        report = valid_report()
        report["hardware"]["user_systemd"]["units"]["filter-chain.service"] = (
            "ActiveState=active"
        )
        report["hardware"]["user_systemd"]["wpctl_status"] = (
            "Filters:\n echo-cancel-888-30"
        )
        report["hardware"]["cpufreq"]["rate_limit_us"] = "357"
        audit = audit_report(report, mode="candidate")
        self.assertEqual(audit["status"], "fail")
        names = {item["name"] for item in audit["violations"]}
        self.assertIn("candidate.user.filter_chain_inactive", names)
        self.assertIn("candidate.audio.no_echo_cancel", names)
        self.assertIn("candidate.cpufreq.rate_limit_us", names)

    def test_candidate_accepts_hdmi_docked_route(self) -> None:
        report = valid_report()
        report["hardware"]["display"]["connectors"] = {
            "DSI-1": {
                "status": "connected",
                "enabled": "disabled",
                "modes": ["640x480"],
            },
            "HDMI-A-1": {
                "status": "connected",
                "enabled": "enabled",
                "modes": ["1920x1080"],
            },
        }
        audio = report["runtime_state"]["/run/a20/state/audio.json"]["json"]
        audio["expected_sink"] = "a20-hdmi-dmix"
        audio["pipewire_sink"] = "a20-hdmi-dmix"
        audit = audit_report(report, mode="candidate")
        self.assertEqual(audit["status"], "pass", audit["violations"])


if __name__ == "__main__":
    unittest.main()
