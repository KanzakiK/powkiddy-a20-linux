#!/usr/bin/env python3
"""Audit a captured A20 runtime-contract report without touching the board."""

from __future__ import annotations

import argparse
import json
import pathlib
import sys
from typing import Any


MANAGED_RETROARCH_KEYS = (
    "assets_directory",
    "config_save_on_exit",
    "core_info_cache_enable",
    "menu_driver",
    "user_language",
)

USER_STATE_FILES = (
    "/etc/a20-locale.conf",
    "/home/lordos/.config/retroarch/retroarch.cfg",
    "/home/lordos/.config/lordos/settings.json",
    "/home/lordos/.config/wiliwili/wiliwili_config.json",
    "/home/lordos/ES-DE/settings/es_settings.xml",
)

DEVELOPMENT_RESIDUE_PATHS = (
    "/root/.bash_history",
    "/root/codecs",
    "/root/dtbwork",
    "/root/k618src",
    "/home/lordos/.bash_history",
    "/tmp/a20-build",
    "/var/backups/a20",
)


def _get(obj: Any, *keys: Any, default: Any = None) -> Any:
    current = obj
    for key in keys:
        if isinstance(current, dict):
            if key not in current:
                return default
            current = current[key]
        elif isinstance(current, list):
            try:
                current = current[key]
            except (IndexError, TypeError):
                return default
        else:
            return default
    return current


def _check(
    name: str,
    expected: Any,
    actual: Any,
    ok: bool,
    category: str = "runtime_dependency",
) -> dict[str, Any]:
    return {
        "name": name,
        "category": category,
        "expected": expected,
        "actual": actual,
        "ok": bool(ok),
    }


def _file(report: dict[str, Any], path: str) -> dict[str, Any]:
    value = _get(report, "file_info", path, default={})
    return value if isinstance(value, dict) else {}


def _file_exists(report: dict[str, Any], path: str) -> bool:
    return bool(_file(report, path).get("exists"))


def _command_which(report: dict[str, Any], name: str) -> str | None:
    return _get(report, "commands", name, "which")


def _effective_retroarch(
    report: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any]]:
    block = _get(report, "retroarch", "effective_sw_gl", default={})
    if not isinstance(block, dict):
        return {}, {}
    values = block.get("values", {})
    sources = block.get("sources", {})
    return (
        values if isinstance(values, dict) else {},
        sources if isinstance(sources, dict) else {},
    )


def _package_installed(report: dict[str, Any], name: str) -> bool:
    value = _get(report, "packages", name, default="")
    return isinstance(value, str) and "install ok installed" in value


def _residue_findings(report: dict[str, Any]) -> dict[str, Any]:
    captured = report.get("development_residue")
    present: list[dict[str, Any]] = []
    probed = isinstance(captured, dict)
    if probed:
        for path, info in sorted(captured.items()):
            if path not in DEVELOPMENT_RESIDUE_PATHS:
                continue
            if isinstance(info, dict) and info.get("exists"):
                present.append(
                    {
                        "path": path,
                        "kind": info.get("kind"),
                        "size": info.get("size"),
                    }
                )
    return {
        "policy": list(DEVELOPMENT_RESIDUE_PATHS),
        "probed": probed,
        "present": present,
    }


def audit_report(
    report: dict[str, Any],
    *,
    mode: str = "reference",
) -> dict[str, Any]:
    """Validate platform dependencies and classify mutable or disposable state."""

    if mode not in ("reference", "candidate"):
        raise ValueError(f"unsupported audit mode: {mode}")
    strict = mode == "candidate"

    values, sources = _effective_retroarch(report)
    checks: list[dict[str, Any]] = []

    checks.extend(
        [
            _check(
                "identity.machine",
                "aarch64",
                _get(report, "identity", "machine"),
                _get(report, "identity", "machine") == "aarch64",
            ),
            _check(
                "identity.model",
                "Powkiddy A20",
                _get(report, "identity", "model"),
                "Powkiddy A20"
                in str(_get(report, "identity", "model", default="")),
            ),
            _check(
                "identity.kernel",
                "6.18.66-ophub",
                _get(report, "identity", "kernel"),
                str(_get(report, "identity", "kernel", default="")).startswith(
                    "6.18.66-ophub"
                ),
            ),
            _check(
                "systemd.default_target",
                "graphical.target",
                _get(report, "systemd", "default_target"),
                _get(report, "systemd", "default_target")
                == "graphical.target",
            ),
            _check(
                "command.retroarch",
                "/usr/local/bin/retroarch",
                _command_which(report, "retroarch"),
                _command_which(report, "retroarch")
                == "/usr/local/bin/retroarch",
            ),
            _check(
                "command.a20-state",
                "/usr/local/bin/a20-state",
                _command_which(report, "a20-state"),
                _command_which(report, "a20-state")
                == "/usr/local/bin/a20-state",
            ),
            _check(
                "command.a20-stated",
                "/usr/local/sbin/a20-stated",
                _command_which(report, "a20-stated"),
                _command_which(report, "a20-stated")
                == "/usr/local/sbin/a20-stated",
            ),
            _check(
                "command.cage",
                "/usr/bin/cage",
                _command_which(report, "cage"),
                _command_which(report, "cage") == "/usr/bin/cage",
            ),
            _check(
                "retroarch_entry.kind",
                "symlink",
                _file(report, "/usr/local/bin/retroarch").get("kind"),
                _file(report, "/usr/local/bin/retroarch").get("kind")
                == "symlink",
            ),
            _check(
                "retroarch_entry.target",
                "/usr/local/bin/a20-retroarch",
                _file(report, "/usr/local/bin/retroarch").get(
                    "symlink_target"
                ),
                _file(report, "/usr/local/bin/retroarch").get(
                    "symlink_target"
                )
                == "/usr/local/bin/a20-retroarch",
            ),
            _check(
                "retroarch_binary",
                "/opt/a20/retroarch-gles3/bin/retroarch",
                _file_exists(
                    report, "/opt/a20/retroarch-gles3/bin/retroarch"
                ),
                _file_exists(
                    report, "/opt/a20/retroarch-gles3/bin/retroarch"
                ),
            ),
            _check(
                "retroarch.rgui_chinese_font",
                "/usr/share/libretro/assets/rgui/font/bitmap10x10_chn.bin",
                _file_exists(
                    report,
                    "/usr/share/libretro/assets/rgui/font/"
                    "bitmap10x10_chn.bin",
                ),
                _file_exists(
                    report,
                    "/usr/share/libretro/assets/rgui/font/"
                    "bitmap10x10_chn.bin",
                ),
            ),
            _check(
                "retroarch.menu_driver",
                "rgui",
                values.get("menu_driver"),
                values.get("menu_driver") == "rgui",
            ),
            _check(
                "retroarch.user_language",
                ["12", "0"],
                values.get("user_language"),
                str(values.get("user_language")) in ("12", "0"),
            ),
            _check(
                "retroarch.assets_directory",
                "/usr/share/libretro/assets",
                values.get("assets_directory"),
                values.get("assets_directory")
                == "/usr/share/libretro/assets",
            ),
            _check(
                "retroarch.config_save_on_exit",
                "false",
                values.get("config_save_on_exit"),
                str(values.get("config_save_on_exit")) == "false",
            ),
            _check(
                "retroarch.core_info_cache_enable",
                "false",
                values.get("core_info_cache_enable"),
                str(values.get("core_info_cache_enable")) == "false",
            ),
            _check(
                "retroarch.autoconfig_dir",
                [
                    "/etc/a20-retroarch/autoconfig",
                    "/home/lordos/.config/retroarch/autoconfig",
                ],
                values.get("joypad_autoconfig_dir"),
                values.get("joypad_autoconfig_dir")
                in (
                    "/etc/a20-retroarch/autoconfig",
                    "/home/lordos/.config/retroarch/autoconfig",
                ),
            ),
            _check(
                "retroarch.input_menu_toggle_btn",
                "8",
                _get(
                    report,
                    "retroarch",
                    "autoconfig",
                    "effective",
                    "values",
                    "input_menu_toggle_btn",
                ),
                str(
                    _get(
                        report,
                        "retroarch",
                        "autoconfig",
                        "effective",
                        "values",
                        "input_menu_toggle_btn",
                    )
                )
                == "8",
            ),
            _check(
                "es_de.find_rules.retroarch",
                "retroarch",
                _get(report, "es_de", "find_rules", "entries", default=[]),
                "retroarch"
                in (
                    _get(report, "es_de", "find_rules", "entries", default=[])
                    or []
                ),
            ),
            _check(
                "package.retroarch",
                "installed",
                _get(report, "packages", "retroarch"),
                _package_installed(report, "retroarch"),
            ),
            _check(
                "package.retroarch-assets",
                "installed",
                _get(report, "packages", "retroarch-assets"),
                _package_installed(report, "retroarch-assets"),
            ),
            _check(
                "locale.en_US.utf8",
                "available",
                _get(report, "language", "available_locales", default=[]),
                "en_US.utf8"
                in (
                    _get(
                        report,
                        "language",
                        "available_locales",
                        default=[],
                    )
                    or []
                ),
            ),
        ]
    )

    systems = _get(report, "es_de", "systems", default=[])
    system_commands = [
        command
        for system in (systems if isinstance(systems, list) else [])
        if isinstance(system, dict)
        for command in system.get("commands", [])
    ]
    checks.append(
        _check(
            "es_de.retroarch_system_commands",
            "at least one command",
            len(system_commands),
            bool(system_commands),
        )
    )

    management: list[dict[str, Any]] = []
    for key in MANAGED_RETROARCH_KEYS:
        source = sources.get(key)
        management.append(
            _check(
                f"managed_source.{key}",
                "non-user managed layer",
                source,
                source not in (None, "", "user"),
                category="managed_precedence",
            )
        )

    management.append(
        _check(
            "managed_source.autoconfig_dir",
            "/home/lordos/.config/retroarch/autoconfig",
            values.get("joypad_autoconfig_dir"),
            values.get("joypad_autoconfig_dir")
            == "/home/lordos/.config/retroarch/autoconfig",
            category="managed_precedence",
        )
    )

    candidate_checks: list[dict[str, Any]] = []
    if strict:
        home_info = _file(report, "/home/lordos")
        home_owner = f"{home_info.get('uid')}:{home_info.get('gid')}"
        a20_state = str(report.get("a20_state", ""))
        candidate_checks.extend(
            [
                _check(
                    "candidate.home_lordos.owner",
                    "1000:1000",
                    home_owner,
                    home_owner == "1000:1000",
                    category="candidate_contract",
                ),
                _check(
                    "candidate.home_lordos.mode",
                    "0o700",
                    home_info.get("mode"),
                    home_info.get("mode") == "0o700",
                    category="candidate_contract",
                ),
                _check(
                    "candidate.default_frontend",
                    "frontend=es",
                    a20_state,
                    "frontend=es" in a20_state,
                    category="candidate_contract",
                ),
                _check(
                    "candidate.cage_ready",
                    "cage=True",
                    a20_state,
                    "cage=True" in a20_state,
                    category="candidate_contract",
                ),
                _check(
                    "candidate.es_ready",
                    "es_ready=True",
                    a20_state,
                    "es_ready=True" in a20_state,
                    category="candidate_contract",
                ),
                _check(
                    "candidate.locale.zh_CN.utf8",
                    "available",
                    _get(
                        report,
                        "language",
                        "available_locales",
                        default=[],
                    ),
                    "zh_CN.utf8"
                    in (
                        _get(
                            report,
                            "language",
                            "available_locales",
                            default=[],
                        )
                        or []
                    ),
                    category="candidate_contract",
                ),
                _check(
                    "candidate.a20-locale",
                    "/usr/local/sbin/a20-locale",
                    _command_which(report, "a20-locale"),
                    _command_which(report, "a20-locale")
                    == "/usr/local/sbin/a20-locale",
                    category="candidate_contract",
                ),
                _check(
                    "candidate.a20-locale-switch",
                    "/usr/local/bin/a20-locale-switch",
                    _command_which(report, "a20-locale-switch"),
                    _command_which(report, "a20-locale-switch")
                    == "/usr/local/bin/a20-locale-switch",
                    category="candidate_contract",
                ),
                _check(
                    "candidate.locale_state",
                    "/etc/a20-locale.conf",
                    _file(report, "/etc/a20-locale.conf"),
                    _file_exists(report, "/etc/a20-locale.conf"),
                    category="candidate_contract",
                ),
            ]
        )

    residue = _residue_findings(report)
    if strict and residue["present"]:
        checks.append(
            _check(
                "candidate.no_development_residue",
                "none",
                residue["present"],
                False,
                category="development_residue",
            )
        )

    failed_dependencies = [item for item in checks if not item["ok"]]
    failed_management = [item for item in management if not item["ok"]]
    failed_candidates = [item for item in candidate_checks if not item["ok"]]

    violations: list[dict[str, Any]] = list(failed_dependencies)
    reference_managed_differences: list[dict[str, Any]] = []
    if strict:
        violations.extend(failed_management)
        violations.extend(failed_candidates)
    else:
        reference_managed_differences.extend(failed_management)

    user_state = {
        "policy": (
            "Mutable interface preferences and volatile service state are "
            "reported but not required to equal the reference card."
        ),
        "files": {
            path: _file(report, path) for path in USER_STATE_FILES
        },
        "effective_locale": _get(
            report,
            "language",
            "effective_process_locale",
            default=[],
        ),
        "ui_language": {
            "lordos": _get(report, "language", "lordos", default={}),
            "wiliwili": _get(report, "language", "wiliwili", default={}),
            "es_de": _get(report, "es_de", "settings", default={}),
            "retroarch": values.get("user_language"),
        },
        "runtime_state_paths": sorted(
            (_get(report, "runtime_state", default={}) or {}).keys()
        ),
        "a20_state": _get(report, "a20_state"),
    }

    return {
        "schema": 1,
        "mode": mode,
        "status": "pass" if not violations else "fail",
        "summary": {
            "runtime_dependency_checks": len(checks),
            "runtime_dependency_failed": len(failed_dependencies),
            "reference_managed_differences": len(
                reference_managed_differences
            ),
            "violations": len(violations),
            "development_residue_present": len(residue["present"]),
        },
        "runtime_dependencies": {
            "checks": checks,
            "managed_precedence": management,
            "candidate_contract": candidate_checks,
        },
        "reference_managed_differences": reference_managed_differences,
        "user_state": user_state,
        "development_residue": residue,
        "violations": violations,
        "capture": report.get("capture", {}),
        "identity": report.get("identity", {}),
    }


def format_summary(audit: dict[str, Any]) -> str:
    summary = audit["summary"]
    lines = [
        (
            f"runtime contract: {audit['status'].upper()} "
            f"mode={audit['mode']}"
        ),
        (
            "dependencies: "
            f"{summary['runtime_dependency_checks'] - summary['runtime_dependency_failed']}"
            f"/{summary['runtime_dependency_checks']} passed"
        ),
        f"violations={summary['violations']}",
    ]
    if audit["mode"] == "reference":
        lines.append(
            "reference managed differences="
            f"{summary['reference_managed_differences']} "
            "(classified, not fixed on the reference card)"
        )
    lines.append(
        "development residue present="
        f"{summary['development_residue_present']}"
    )
    for violation in audit["violations"]:
        lines.append(
            f"FAIL {violation['name']}: expected={violation['expected']!r} "
            f"actual={violation['actual']!r}"
        )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=pathlib.Path)
    parser.add_argument(
        "--mode",
        choices=("reference", "candidate"),
        default="reference",
    )
    parser.add_argument("--output", type=pathlib.Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    report = json.loads(args.report.read_text(encoding="utf-8"))
    audit = audit_report(report, mode=args.mode)
    rendered = json.dumps(audit, ensure_ascii=False, indent=2, sort_keys=True)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    if args.json:
        print(rendered)
    else:
        print(format_summary(audit))
    return 0 if audit["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
