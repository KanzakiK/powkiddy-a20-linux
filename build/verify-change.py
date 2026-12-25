#!/usr/bin/env python3
"""Select the smallest A20 validation closure for a set of changed paths."""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import subprocess
import sys
from typing import Any


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
ROOTFS = '"${A20_BUILD_ROOT:-$HOME/.cache/a20-build}/rootfs"'
BUILD_ENV = (
    'env A20_BUILD_ROOT="$HOME/.cache/a20-build" '
    'A20_ARTIFACT_ROOT="$PWD/out"'
)


def command(
    phase: str,
    text: str,
    *,
    requires_root: bool = False,
) -> dict[str, Any]:
    return {
        "phase": phase,
        "command": text,
        "requires_root": requires_root,
    }


ROOTFS_ASSEMBLE = command(
    "build",
    f"sudo -E {BUILD_ENV} sh build/assemble-rootfs.sh",
    requires_root=True,
)
ROOTFS_VERIFY = [
    command(
        "verify",
        f"sudo bash tests/verify-rootfs-base.sh {ROOTFS}",
        requires_root=True,
    ),
    command(
        "verify",
        f"sudo bash tests/verify-runtime-deps.sh {ROOTFS}",
        requires_root=True,
    ),
]
PYTHON_TESTS = command(
    "verify",
    "python3 -m unittest discover -s tests -p 'test_*.py' -q",
)


def gate(
    *,
    build: list[dict[str, Any]] | None = None,
    verify: list[dict[str, Any]] | None = None,
    hardware: list[str] | None = None,
    full_build: bool = False,
    note: str | None = None,
) -> dict[str, Any]:
    result: dict[str, Any] = {
        "build": build or [],
        "verify": verify or [],
        "hardware_gates": hardware or [],
        "full_build_required": full_build,
    }
    if note:
        result["note"] = note
    return result


OVERLAY_REFRESH = command(
    "build",
    (
        "sudo -E env A20_SKIP_PACKAGE_INSTALL=1 "
        'A20_BUILD_ROOT="$HOME/.cache/a20-build" '
        'A20_ARTIFACT_ROOT="$PWD/out" '
        f'sh build/rootfs-customize.sh {ROOTFS} "$PWD"'
    ),
    requires_root=True,
)

COMPONENT_GATES: dict[str, dict[str, Any]] = {
    "lordos": gate(
        build=[
            command(
                "build",
                f"sudo -E {BUILD_ENV} sh build/build-lordos.sh",
                requires_root=True,
            ),
            ROOTFS_ASSEMBLE,
        ],
        verify=ROOTFS_VERIFY,
    ),
    "cage": gate(
        build=[
            command(
                "build",
                f"sudo -E {BUILD_ENV} sh build/build-cage.sh",
                requires_root=True,
            ),
            ROOTFS_ASSEMBLE,
        ],
        verify=ROOTFS_VERIFY,
    ),
    "es-de": gate(
        build=[
            command(
                "build",
                f"sudo -E {BUILD_ENV} sh build/build-es-de.sh",
                requires_root=True,
            ),
            ROOTFS_ASSEMBLE,
        ],
        verify=ROOTFS_VERIFY,
    ),
    "retroarch": gate(
        build=[
            command(
                "build",
                f"sudo -E {BUILD_ENV} sh build/build-retroarch.sh",
                requires_root=True,
            ),
            ROOTFS_ASSEMBLE,
        ],
        verify=ROOTFS_VERIFY
        + [
            command(
                "verify",
                "python3 -m unittest tests.test_runtime_contract "
                "tests.test_runtime_contract_audit -q",
            )
        ],
    ),
    "flycast": gate(
        build=[
            command(
                "build",
                f"sudo -E {BUILD_ENV} sh build/build-flycast.sh",
                requires_root=True,
            ),
            ROOTFS_ASSEMBLE,
        ],
        verify=ROOTFS_VERIFY,
    ),
    "mupen64plus-next": gate(
        build=[
            command(
                "build",
                f"sudo -E {BUILD_ENV} "
                "sh build/build-mupen64plus-next.sh",
                requires_root=True,
            ),
            ROOTFS_ASSEMBLE,
        ],
        verify=ROOTFS_VERIFY,
    ),
    "ppsspp": gate(
        build=[
            command(
                "build",
                f"sudo -E {BUILD_ENV} sh build/build-ppsspp.sh",
                requires_root=True,
            ),
            ROOTFS_ASSEMBLE,
        ],
        verify=ROOTFS_VERIFY,
    ),
    "wiliwili": gate(
        build=[
            command(
                "build",
                f"sudo -E {BUILD_ENV} sh build/build-wiliwili.sh",
                requires_root=True,
            ),
            ROOTFS_ASSEMBLE,
        ],
        verify=ROOTFS_VERIFY
        + [
            command(
                "verify",
                f"sudo bash tests/verify-wiliwili.sh {ROOTFS}",
                requires_root=True,
            )
        ],
    ),
}


GATES: dict[str, dict[str, Any]] = {
    "docs": gate(
        verify=[
            command(
                "verify",
                "git -c core.quotepath=false diff --check "
                "--ignore-submodules=dirty",
            )
        ]
    ),
    "tests": gate(verify=[PYTHON_TESTS]),
    "android-boot": gate(
        verify=[
            command(
                "verify",
                "python3 -m unittest tests.test_android_boot -q",
            )
        ]
    ),
    "runtime-platform": gate(
        build=[OVERLAY_REFRESH],
        verify=ROOTFS_VERIFY
        + [
            command(
                "verify",
                "python3 -m unittest tests.test_a20_locale "
                "tests.test_supervisor_locale "
                "tests.test_runtime_contract_audit -q",
            )
        ],
        hardware=["candidate-runtime-contract"],
    ),
    "platform-binary": gate(
        build=[
            command(
                "build",
                f"sudo -E {BUILD_ENV} "
                "sh build/build-platform-binaries.sh",
                requires_root=True,
            ),
            ROOTFS_ASSEMBLE,
        ],
        verify=ROOTFS_VERIFY,
        hardware=["dsi-only-reboot"],
    ),
    "es-de-assets": gate(
        build=[
            command(
                "build",
                "install -D -m 0644 platform/es-de-assets/splash.png "
                "out/opt/a20/es-de/resources/graphics/splash.png",
            ),
            ROOTFS_ASSEMBLE,
        ],
        verify=ROOTFS_VERIFY,
    ),
    "prebuilt-cores": gate(
        build=[
            command(
                "build",
                "sh build/fetch-prebuilt-cores.sh",
            ),
            ROOTFS_ASSEMBLE,
        ],
        verify=ROOTFS_VERIFY,
        note="Unmodified upstream cores are fetched, not rebuilt.",
    ),
    "kernel": gate(
        build=[
            command(
                "build",
                f"sudo -E {BUILD_ENV} sh build/build-linux.sh",
                requires_root=True,
            ),
            command(
                "build",
                f"sudo -E {BUILD_ENV} sh build/build-kernel-modules.sh",
                requires_root=True,
            ),
            ROOTFS_ASSEMBLE,
        ],
        verify=ROOTFS_VERIFY,
        hardware=["dsi-only-reboot", "no-hdmi-cold-boot"],
    ),
    "kernel-modules": gate(
        build=[
            command(
                "build",
                f"sudo -E {BUILD_ENV} sh build/build-kernel-modules.sh",
                requires_root=True,
            ),
            ROOTFS_ASSEMBLE,
        ],
        verify=ROOTFS_VERIFY,
        hardware=["dsi-only-reboot", "no-hdmi-cold-boot"],
    ),
    "u-boot": gate(
        build=[
            command(
                "build",
                f"sudo -E {BUILD_ENV} sh build/build-uboot.sh",
                requires_root=True,
            )
        ],
        verify=[
            command(
                "verify",
                "python3 -m unittest tests.test_android_boot -q",
            )
        ],
        hardware=[
            "uboot-17-lba-verify",
            "dsi-only-reboot",
            "no-hdmi-cold-boot",
        ],
    ),
    "boot-files": gate(
        build=[
            command(
                "build",
                "sh build/make-boot-files.sh out/boot "
                "0384276f-e8fd-460b-b463-681300d87660",
            ),
            ROOTFS_ASSEMBLE,
        ],
        verify=ROOTFS_VERIFY,
        hardware=["dsi-only-reboot", "no-hdmi-cold-boot"],
    ),
    "base-rootfs": gate(
        build=[
            command(
                "build",
                f"sudo -E {BUILD_ENV} sh build/build-rootfs.sh",
                requires_root=True,
            ),
            ROOTFS_ASSEMBLE,
        ],
        verify=ROOTFS_VERIFY,
        hardware=["affected-app-smoke"],
    ),
    "component-lock": gate(
        verify=[
            command(
                "verify",
                "sh build/check-components.sh",
            )
        ]
    ),
    "release-bundle": gate(
        build=[
            command(
                "build",
                f"sudo -E {BUILD_ENV} "
                "sh build/make-release-bundle.sh",
                requires_root=True,
            )
        ],
        verify=[
            PYTHON_TESTS,
            command(
                "verify",
                "shellcheck -S error build/make-release-bundle.sh "
                "release/install-a20-tf.sh",
            ),
        ],
        note="Reuses verified runtime artifacts; no component compilation.",
    ),
    "sd-installer": gate(
        verify=[
            command(
                "verify",
                "shellcheck -S error build/write-sdcard.sh "
                "release/install-a20-tf.sh",
            )
        ]
    ),
    "rootfs-assemble": gate(
        build=[ROOTFS_ASSEMBLE],
        verify=ROOTFS_VERIFY,
    ),
    "wiliwili-install": gate(
        build=[ROOTFS_ASSEMBLE],
        verify=ROOTFS_VERIFY
        + [
            command(
                "verify",
                f"sudo bash tests/verify-wiliwili.sh {ROOTFS}",
                requires_root=True,
            )
        ],
    ),
    "image-build": gate(
        build=[
            command(
                "build",
                f"sudo -E {BUILD_ENV} sh build/make-sdcard-image.sh",
                requires_root=True,
            )
        ],
        verify=[
            command(
                "verify",
                "test -s out/a20-armbian-lordos-es-6.18.66.img "
                "&& test -s out/a20-armbian-lordos-es-6.18.66.img.sha256",
            )
        ],
    ),
    "development-core-builder": gate(
        note=(
            "Developer-only upstream core builder; runtime releases fetch "
            "the pinned prebuilt core."
        )
    ),
    "full-build": gate(
        build=[
            command(
                "build",
                f"sudo -E {BUILD_ENV} sh build/build-all.sh",
                requires_root=True,
            )
        ],
        verify=[PYTHON_TESTS] + ROOTFS_VERIFY,
        full_build=True,
        note="Only public ABI/toolchain or build-driver changes use this gate.",
    ),
    "unclassified": gate(note="No automatic gate matched this path."),
}


def _under(path: str, prefix: str) -> bool:
    prefix = prefix.rstrip("/")
    return path == prefix or path.startswith(prefix + "/")


def _is_doc(path: str) -> bool:
    return (
        _under(path, "docs")
        or path == "AGENTS.md"
        or path == ".gitignore"
        or path.endswith(".md")
    )


def _component_for_path(path: str) -> str | None:
    if not _under(path, "components"):
        return None
    parts = path.split("/")
    return parts[1] if len(parts) >= 2 else None


def _component_for_manifest(path: str) -> str | None:
    match = re.fullmatch(r"manifests/components/([^/]+)\.toml", path)
    return match.group(1) if match else None


def classify_path(path: str) -> list[str]:
    """Return all gate ids that apply to one repository-relative path."""

    if _is_doc(path):
        if _under(path, "release"):
            return ["docs", "release-bundle"]
        return ["docs"]

    gates: set[str] = set()
    if path == "build/make-release-bundle.sh":
        gates.add("release-bundle")
    if path == "build/write-sdcard.sh":
        gates.add("sd-installer")
    if path in (
        "build/verify-change.py",
        "tests/test_verification_gates.py",
    ) or path.startswith("tests/"):
        gates.add("tests")

    build_component_map = {
        "build/build-lordos.sh": "lordos",
        "build/build-cage.sh": "cage",
        "build/build-es-de.sh": "es-de",
        "build/build-retroarch.sh": "retroarch",
        "build/build-flycast.sh": "flycast",
        "build/build-mupen64plus-next.sh": "mupen64plus-next",
        "build/build-ppsspp.sh": "ppsspp",
        "build/build-wiliwili.sh": "wiliwili",
    }
    mapped_component = build_component_map.get(path)
    if mapped_component:
        gates.add(f"component:{mapped_component}")
    if path in (
        "build/build-beetle-pce-fast.sh",
        "build/build-pcsx-rearmed.sh",
    ):
        gates.add("development-core-builder")
    if path == "build/fetch-prebuilt-cores.sh":
        gates.add("prebuilt-cores")
    if path == "build/make-sdcard-image.sh":
        gates.add("image-build")
    if path == "build/assemble-rootfs.sh":
        gates.add("rootfs-assemble")
    if path == "build/install-wiliwili.sh":
        gates.add("wiliwili-install")
    if path in ("build/init-submodules.sh", "build/check-components.sh"):
        gates.add("component-lock")

    if _under(path, "platform/android-boot") or (
        path == "manifests/platform/android-boot.toml"
    ):
        gates.add("android-boot")
    if _under(path, "platform/es-de-assets"):
        gates.add("es-de-assets")
    if (
        _under(path, "platform/scripts")
        or _under(path, "platform/services")
        or _under(path, "platform/wrappers")
        or _under(path, "platform/supervisor")
        or _under(path, "platform/input")
        or _under(path, "platform/rootfs-overlay")
        or _under(path, "platform/firmware")
        or _under(path, "platform/power-overlay/assets")
        or path in ("configs/rootfs/hostname", "configs/rootfs/hosts")
        or path
        in (
            "manifests/platform/rootfs-overlay.toml",
            "manifests/platform/services.toml",
            "manifests/platform/supervisor.toml",
            "manifests/platform/wrappers.toml",
            "manifests/platform/input.toml",
            "build/rootfs-customize.sh",
        )
    ):
        gates.add("runtime-platform")
    if (
        _under(path, "platform/display")
        or _under(path, "platform/power-overlay")
        or path
        in (
            "build/build-platform-binaries.sh",
            "manifests/platform/display.toml",
            "manifests/platform/power-overlay.toml",
        )
    ):
        gates.add("platform-binary")

    component = _component_for_path(path) or _component_for_manifest(path)
    if component in COMPONENT_GATES:
        gates.add(f"component:{component}")
    elif component in (
        "beetle-pce-fast",
        "fbneo",
        "parallel-n64",
        "pcsx-rearmed",
    ):
        gates.add("prebuilt-cores")

    if (
        _under(path, "components/linux")
        or _under(path, "configs/linux")
        or _under(path, "configs/dts")
        or path == "build/build-linux.sh"
        or path == "manifests/components/linux.toml"
    ):
        gates.add("kernel")
    if (
        _under(path, "platform/kernel-modules")
        or _under(path, "components/meson-sm1-codecs")
        or path == "build/build-kernel-modules.sh"
        or path == "manifests/components/meson-sm1-codecs.toml"
    ):
        gates.add("kernel-modules")
    if (
        _under(path, "components/u-boot")
        or path == "build/build-uboot.sh"
        or path == "manifests/components/u-boot.toml"
    ):
        gates.add("u-boot")
    if (
        _under(path, "configs/boot")
        or path == "build/make-boot-files.sh"
        or path == "manifests/platform/boot-files.toml"
    ):
        gates.add("boot-files")

    if (
        path == "build/build-rootfs.sh"
        or _under(path, "configs/apt")
        or path == "configs/rootfs/packages.list"
        or path == "manifests/rootfs-packages.lock"
    ):
        gates.add("base-rootfs")

    if path in ("build/build-all.sh", "build/lib/common.sh"):
        gates.add("full-build")
    if (
        path == "manifests/upstream-lock.tsv"
        or (
            _under(path, "manifests/components")
            and not path.endswith(".md")
        )
        or (
            _under(path, "manifests/modules")
            and not path.endswith(".md")
        )
    ):
        gates.add("component-lock")
    if path == "manifests/prebuilt-libretro-cores.tsv":
        gates.add("prebuilt-cores")

    if not gates:
        gates.add("unclassified")
    return sorted(gates)


def _syntax_commands(paths: list[str]) -> list[dict[str, Any]]:
    commands: list[dict[str, Any]] = []
    for path in paths:
        if not path or path.startswith("components/"):
            continue
        full = REPO_ROOT / path
        if not full.is_file():
            continue
        if path.endswith(".py"):
            commands.append(
                command("verify", f"python3 -m py_compile {path}")
            )
            continue
        try:
            first_line = full.read_text(
                encoding="utf-8", errors="ignore"
            ).splitlines()[0]
        except (OSError, IndexError):
            continue
        if first_line.startswith("#!") and "python" in first_line:
            commands.append(
                command("verify", f"python3 -m py_compile {path}")
            )
        elif first_line.startswith("#!/bin/sh") or path.endswith(".sh"):
            commands.append(command("verify", f"sh -n {path}"))
    return commands


def plan_for_paths(paths: list[str]) -> dict[str, Any]:
    changed = sorted(set(path.replace("\\", "/") for path in paths if path))
    selected: dict[str, list[str]] = {}
    for path in changed:
        for gate_id in classify_path(path):
            selected.setdefault(gate_id, []).append(path)

    expanded: list[dict[str, Any]] = []
    gate_to_component: dict[str, str] = {}
    for component in COMPONENT_GATES:
        gate_to_component[f"component:{component}"] = component

    for gate_id, reasons in sorted(selected.items()):
        if gate_id in gate_to_component:
            spec = COMPONENT_GATES[gate_to_component[gate_id]]
        else:
            spec = GATES[gate_id]
        expanded.append(
            {
                "id": gate_id,
                "reason": reasons,
                "build": spec["build"],
                "verify": spec["verify"],
                "hardware_gates": spec["hardware_gates"],
                "full_build_required": spec["full_build_required"],
                **(
                    {"note": spec["note"]}
                    if "note" in spec
                    else {}
                ),
            }
        )

    syntax = _syntax_commands(changed)
    if syntax:
        expanded.append(
            {
                "id": "syntax-static",
                "reason": [
                    path
                    for path in changed
                    if path.endswith(".py")
                    or path.endswith(".sh")
                    or (
                        (REPO_ROOT / path).is_file()
                        and not path.startswith("components/")
                        and (
                            _starts_with_script_shebang(path)
                            or _starts_with_python_shebang(path)
                        )
                    )
                ],
                "build": [],
                "verify": syntax,
                "hardware_gates": [],
                "full_build_required": False,
            }
        )

    commands: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for phase in ("build", "verify"):
        for item in expanded:
            for entry in item[phase]:
                key = (entry["phase"], entry["command"])
                if key in seen:
                    continue
                seen.add(key)
                commands.append(
                    {
                        **entry,
                        "gate": item["id"],
                    }
                )

    unclassified = selected.get("unclassified", [])
    return {
        "schema": 1,
        "changed_files": changed,
        "status": "needs_classification" if unclassified else "ok",
        "unclassified": unclassified,
        "full_build_required": any(
            item["full_build_required"] for item in expanded
        ),
        "hardware_gates": sorted(
            {
                value
                for item in expanded
                for value in item["hardware_gates"]
            }
        ),
        "gates": expanded,
        "commands": commands,
    }


def _starts_with_script_shebang(path: str) -> bool:
    full = REPO_ROOT / path
    try:
        line = full.read_text(
            encoding="utf-8", errors="ignore"
        ).splitlines()[0]
    except (OSError, IndexError):
        return False
    return line.startswith("#!/bin/sh") or line.startswith("#!/usr/bin/env sh")


def _starts_with_python_shebang(path: str) -> bool:
    full = REPO_ROOT / path
    try:
        line = full.read_text(
            encoding="utf-8", errors="ignore"
        ).splitlines()[0]
    except (OSError, IndexError):
        return False
    return line.startswith("#!/usr/bin/env python") or line.startswith(
        "#!/usr/bin/python"
    )


def changed_paths(repo: pathlib.Path, base: str) -> list[str]:
    diff = subprocess.run(
        [
            "git",
            "-c",
            "core.quotepath=false",
            "-C",
            str(repo),
            "diff",
            "--name-only",
            "--diff-filter=ACMRTUXB",
            "--ignore-submodules=dirty",
            base,
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=False,
    )
    if diff.returncode != 0:
        raise RuntimeError(diff.stderr.strip() or f"git diff failed: {base}")
    untracked = subprocess.run(
        [
            "git",
            "-c",
            "core.quotepath=false",
            "-C",
            str(repo),
            "ls-files",
            "--others",
            "--exclude-standard",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=False,
    )
    if untracked.returncode != 0:
        raise RuntimeError(untracked.stderr.strip() or "git ls-files failed")
    files = set(diff.stdout.splitlines())
    files.update(untracked.stdout.splitlines())
    return sorted(path for path in files if path.strip())


def default_base(repo: pathlib.Path) -> str:
    for candidate in ("origin/main", "HEAD~1"):
        result = subprocess.run(
            [
                "git",
                "-C",
                str(repo),
                "rev-parse",
                "--verify",
                f"{candidate}^{{commit}}",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        if result.returncode == 0:
            return candidate
    return "HEAD"


def render_plan(plan: dict[str, Any], base: str) -> str:
    lines = [
        f"base={base} changed_files={len(plan['changed_files'])}",
        (
            "status=OK full_build_required="
            f"{str(plan['full_build_required']).lower()}"
        ),
    ]
    if plan["unclassified"]:
        lines.append("unclassified paths:")
        for path in plan["unclassified"]:
            lines.append(f"  {path}")
    lines.append("gates:")
    for item in plan["gates"]:
        lines.append(f"  - {item['id']}: {', '.join(item['reason'])}")
        if item.get("note"):
            lines.append(f"    note: {item['note']}")
    if plan["commands"]:
        lines.append("commands (dry-run; pass --run to execute):")
        for entry in plan["commands"]:
            root = " [root]" if entry["requires_root"] else ""
            lines.append(
                f"  {entry['phase']}{root} [{entry['gate']}]: "
                f"{entry['command']}"
            )
    else:
        lines.append("commands: none")
    if plan["hardware_gates"]:
        lines.append(
            "hardware gates: " + ", ".join(plan["hardware_gates"])
        )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=pathlib.Path, default=REPO_ROOT)
    parser.add_argument(
        "--base",
        help="git base for the change set (default: origin/main or HEAD~1)",
    )
    parser.add_argument("--json", action="store_true")
    parser.add_argument(
        "--run",
        action="store_true",
        help="execute selected commands after printing them",
    )
    args = parser.parse_args(argv)
    repo = args.repo.resolve()
    base = args.base or default_base(repo)
    try:
        paths = changed_paths(repo, base)
        plan = plan_for_paths(paths)
    except RuntimeError as exc:
        print(f"verify-change: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(plan, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(render_plan(plan, base))

    if plan["status"] != "ok":
        print(
            "verify-change: unclassified paths require explicit review",
            file=sys.stderr,
        )
        return 2
    if not args.run:
        return 0
    for entry in plan["commands"]:
        print(f"+ {entry['command']}", file=sys.stderr, flush=True)
        result = subprocess.run(
            entry["command"],
            cwd=repo,
            shell=True,
            check=False,
        )
        if result.returncode != 0:
            print(
                f"verify-change: command failed ({result.returncode})",
                file=sys.stderr,
            )
            return result.returncode
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
