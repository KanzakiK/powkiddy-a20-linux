#!/usr/bin/env python3
"""Read-only static comparison of the live A20 board and a mounted image rootfs."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import subprocess

SSH_KEY = os.environ.get(
    "A20_SSH_KEY",
    str(pathlib.Path.home() / ".ssh" / "id_ed25519"),
)
SSH_HOST = os.environ.get("A20_SSH_HOST", "root@192.168.42.1")
SSH = [
    "ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=6",
    "-i", SSH_KEY, SSH_HOST,
]
KNOWN_HOSTS = os.environ.get("A20_KNOWN_HOSTS")
if KNOWN_HOSTS:
    SSH[1:1] = ["-o", f"UserKnownHostsFile={KNOWN_HOSTS}"]
IMAGE_ROOT = "/mnt/a20-compare-rootfs"


def run(cmd: list[str], *, input_text: str | None = None) -> str:
    result = subprocess.run(
        cmd, input=input_text, text=True, stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, check=True, encoding="utf-8",
        errors="replace",
    )
    return result.stdout


def board(cmd: str) -> str:
    return run(SSH + [cmd])


def image(cmd: str) -> str:
    return run(["wsl", "sudo", "sh", "-c", cmd])


def parse_kv_lines(text: str) -> dict[str, str]:
    result: dict[str, str] = {}
    for line in text.splitlines():
        if "\t" in line:
            key, value = line.split("\t", 1)
            result[key] = value
    return result


def list_files(cmd: str) -> dict[str, tuple[str, int, str, str, str, str]]:
    result = {}
    for line in cmd.splitlines():
        parts = line.split("\t")
        if len(parts) == 7:
            path, kind, size, mode, owner, group, target = parts
        elif len(parts) == 6:
            path, kind, size, mode, owner, group = parts
            target = ""
        elif len(parts) == 5:
            path, size, mode, owner, group = parts
            kind = "f"
            target = ""
        else:
            continue
        result[path] = (kind, int(size), mode, owner, group, target)
    return result


def hash_files(cmd: str) -> dict[str, str]:
    result = {}
    for line in cmd.splitlines():
        if "  " not in line:
            continue
        digest, path = line.split("  ", 1)
        if len(digest) == 64:
            result[path.removeprefix("./")] = digest
    return result


def package_map(text: str) -> dict[str, str]:
    result = {}
    for line in text.splitlines():
        if not line.strip():
            continue
        parts = line.split("\t", 1) if "\t" in line else line.split(None, 1)
        if len(parts) == 2:
            result[parts[0]] = parts[1]
    return result


def package_map_from_status(status: str) -> dict[str, str]:
    result = {}
    pkg = ver = state = None
    for line in status.splitlines() + [""]:
        if line.startswith("Package: "):
            pkg = line[9:].strip()
        elif line.startswith("Version: "):
            ver = line[9:].strip()
        elif line.startswith("Status: "):
            state = line[8:].strip()
        elif line == "":
            if pkg and ver and state == "install ok installed":
                result[pkg] = ver
            pkg = ver = state = None
    return result


def account_map(text: str) -> dict[str, str]:
    result = {}
    for line in text.splitlines():
        parts = line.split(":")
        if len(parts) >= 7:
            result[parts[0]] = f"uid={parts[2]} gid={parts[3]} home={parts[5]} shell={parts[6]}"
    return result


def group_map(text: str) -> dict[str, str]:
    result = {}
    for line in text.splitlines():
        parts = line.split(":")
        if len(parts) >= 4:
            result[parts[0]] = f"gid={parts[2]} members={parts[3]}"
    return result


def name_size_map(text: str) -> dict[str, str]:
    result = {}
    for line in text.splitlines():
        parts = line.split("\t", 1)
        if len(parts) == 2:
            result[parts[0]] = parts[1]
    return result


def compare_dicts(board_data, image_data, *, metadata=False):
    missing = sorted(set(board_data) - set(image_data))
    extra = sorted(set(image_data) - set(board_data))
    diffs = {}
    for key in sorted(set(board_data) & set(image_data)):
        if board_data[key] != image_data[key]:
            diffs[key] = {"board": board_data[key], "image": image_data[key]}
    return {"missing_in_image": missing, "extra_in_image": extra, "diffs": diffs}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", default="out/a20-static-compare.json")
    parser.add_argument(
        "--boot-dir",
        type=pathlib.Path,
        default=pathlib.Path("out/boot"),
    )
    args = parser.parse_args()
    report = {}

    # Packages
    board_packages = package_map(board("dpkg-query -W"))
    image_packages = package_map(
        image(f"chroot {IMAGE_ROOT} dpkg-query -W")
    )
    report["packages"] = {
        "board_count": len(board_packages),
        "image_count": len(image_packages),
        "missing_in_image": sorted(set(board_packages) - set(image_packages)),
        "extra_in_image": sorted(set(image_packages) - set(board_packages)),
        "version_diffs": {
            p: {"board": board_packages[p], "image": image_packages[p]}
            for p in sorted(set(board_packages) & set(image_packages))
            if board_packages[p] != image_packages[p]
        },
    }

    # Systemd state
    unit_cmd = "systemctl list-unit-files --state={} --no-legend --no-pager | cut -d' ' -f1 | sort"
    report["systemd"] = {
        "board_default": board("systemctl get-default").strip(),
        "image_default": image(
            f"chroot {IMAGE_ROOT} systemctl get-default"
        ).strip(),
        "enabled": compare_dicts(
            {u: "enabled" for u in board(unit_cmd.format("enabled")).split()},
            {u: "enabled" for u in image(
                f"chroot {IMAGE_ROOT} " + unit_cmd.format("enabled")
            ).split()},
        ),
        "masked": compare_dicts(
            {u: "masked" for u in board(unit_cmd.format("masked")).split()},
            {u: "masked" for u in image(
                f"chroot {IMAGE_ROOT} " + unit_cmd.format("masked")
            ).split()},
        ),
    }

    # Accounts and groups (numeric IDs only; password hashes are never read)
    report["accounts"] = {
        "passwd": compare_dicts(
            account_map(board("getent passwd")),
            account_map(image(f"chroot {IMAGE_ROOT} getent passwd")),
        ),
        "group": compare_dicts(
            group_map(board("getent group")),
            group_map(image(f"chroot {IMAGE_ROOT} getent group")),
        ),
    }

    # /etc manifest and content hashes
    find_cmd = (
        "cd {root}/etc && find . \\( -type f -o -type l \\) "
        "-printf '%P\\t%y\\t%s\\t%m\\t%U\\t%G\\t%l\\n' | sort"
    )
    hash_cmd = (
        "cd {root}/etc && find . -type f -print0 | sort -z | xargs -0 sha256sum"
    )
    etc_board_meta = list_files(board(find_cmd.format(root="")))
    etc_image_meta = list_files(image(find_cmd.format(root=IMAGE_ROOT)))
    report["etc"] = {
        "board_files": len(etc_board_meta),
        "image_files": len(etc_image_meta),
        "manifest": compare_dicts(etc_board_meta, etc_image_meta),
        "hashes": compare_dicts(
            hash_files(board(hash_cmd.format(root=""))),
            hash_files(image(hash_cmd.format(root=IMAGE_ROOT))),
        ),
    }

    # /usr/local and selected system/home trees (path + metadata + hashes)
    trees = {
        "usr_local_manifest": (
            "cd {root}/usr/local && find . \\( -type f -o -type l \\) "
            "-printf '%P\\t%y\\t%s\\t%m\\t%U\\t%G\\t%l\\n' | sort"
        ),
        "usr_lib_systemd": (
            "cd {root}/usr/lib/systemd/system && "
            "find . \\( -type f -o -type l \\) "
            "-printf '%P\\t%y\\t%s\\t%m\\t%U\\t%G\\t%l\\n' | sort"
        ),
        "usr_lib_armbian": (
            "cd {root}/usr/lib/armbian && "
            "find . \\( -type f -o -type l \\) "
            "-printf '%P\\t%y\\t%s\\t%m\\t%U\\t%G\\t%l\\n' | sort"
        ),
        "home_selected": (
            "cd {root}/home/lordos && find .config/wiliwili .config/flycast "
            ".config/retroarch/config .config/lordos "
            ".local/share/applications .local/bin Desktop "
            "ES-DE/custom_systems ES-DE/settings ES-DE/a20-switch "
            "\\( -type f -o -type l \\) "
            "-printf '%p\\t%y\\t%s\\t%m\\t%U\\t%G\\t%l\\n' "
            "2>/dev/null | sort"
        ),
        "opt": (
            "cd {root}/opt && find . -maxdepth 4 \\( -type f -o -type l \\) "
            "-printf '%P\\t%y\\t%s\\t%m\\t%U\\t%G\\t%l\\n' | sort"
        ),
        "firmware_brcm": (
            "cd {root}/usr/lib/firmware/brcm && "
            "find . \\( -type f -o -type l \\) "
            "-printf '%P\\t%y\\t%s\\t%m\\t%U\\t%G\\t%l\\n' "
            "2>/dev/null | sort"
        ),
    }
    tree_report = {}
    for name, cmd in trees.items():
        if name == "firmware_brcm":
            # include symlinks in a manifest as simple name+type lines
            board_result = board(cmd.format(root=""))
            image_result = image(cmd.format(root=IMAGE_ROOT))
            tree_report[name] = {
                "board": board_result.splitlines(),
                "image": image_result.splitlines(),
            }
            continue
        board_result = list_files(board(cmd.format(root="")))
        image_result = list_files(image(cmd.format(root=IMAGE_ROOT)))
        tree_report[name] = {
            "files": {"board": len(board_result), "image": len(image_result)},
            "compare": compare_dicts(board_result, image_result),
        }
    report["trees"] = tree_report

    # Required A20 firmware files (content hashes)
    firmware_required = {}
    for rel in [
        "BCM4345C5.hcd",
        "brcmfmac43456-sdio.amlogic,sm1.txt",
        "brcmfmac43456-sdio.bin",
        "brcmfmac43456-sdio.txt",
        "brcmfmac43456-sdio.clm_blob",
    ]:
        board_hash = board(f"sha256sum /usr/lib/firmware/brcm/{rel}").split()[0]
        image_hash = image(
            f"sha256sum {IMAGE_ROOT}/usr/lib/firmware/brcm/{rel}"
        ).split()[0]
        firmware_required[rel] = {
            "board_sha256": board_hash,
            "image_sha256": image_hash,
            "match": board_hash == image_hash,
        }
    report["firmware_required"] = firmware_required

    # Kernel update modules: list differences; vermagic is checked by verify-rootfs-base.sh.
    updates_cmd = (
        "find {root}/lib/modules/6.18.66-ophub/updates -maxdepth 1 -type f "
        "-printf '%f\\t%s\\n' 2>/dev/null | sort"
    )
    report["modules_updates"] = compare_dicts(
        name_size_map(board(updates_cmd.format(root=""))),
        name_size_map(image(updates_cmd.format(root=IMAGE_ROOT))),
    )

    # Boot files
    boot_files = [
        "uEnv.txt", "boot.scr", "zImage-6.18.66-osd2-n12-vblank-fix",
        "uInitrd-6.18.66", "dtb/amlogic/meson-sm1-a20-min.dtb",
    ]
    boot_report = {}
    for rel in boot_files:
        board_hash = board(f"sha256sum /roms/{rel}").split()[0]
        local_path = args.boot_dir / rel
        local_hash = hashlib.sha256(local_path.read_bytes()).hexdigest()
        boot_report[rel] = {
            "board_sha256": board_hash,
            "image_sha256": local_hash,
            "match": board_hash == local_hash,
        }
    report["boot"] = boot_report

    out = pathlib.Path(args.report)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {out}")
    print(f"packages: missing={len(report['packages']['missing_in_image'])} extra={len(report['packages']['extra_in_image'])} version_diffs={len(report['packages']['version_diffs'])}")
    print(f"etc missing={len(report['etc']['manifest']['missing_in_image'])} extra={len(report['etc']['manifest']['extra_in_image'])} hash_diffs={len(report['etc']['hashes']['diffs'])}")
    print(f"enabled missing={len(report['systemd']['enabled']['missing_in_image'])} extra={len(report['systemd']['enabled']['extra_in_image'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
