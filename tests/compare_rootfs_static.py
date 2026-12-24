#!/usr/bin/env python3
"""Read-only static comparison between two mounted rootfs trees."""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import shlex

from compare_board_static import (
    account_map,
    compare_dicts,
    group_map,
    hash_files,
    list_files,
    name_size_map,
    package_map,
    run,
)


def chroot(root: str, command: str) -> str:
    return run([
        "wsl",
        "sudo",
        "sh",
        "-c",
        f"chroot {shlex.quote(root)} {command}",
    ])


def chroot_shell(root: str, command: str) -> str:
    return chroot(
        root,
        f"/bin/sh -c {shlex.quote(command)}",
    )


def local_sha256(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def wsl_sha256(path: str) -> str:
    return run(["wsl", "sha256sum", path]).split()[0]


def compare_candidate(baseline, candidate):
    result = compare_dicts(baseline, candidate)
    return {
        "missing_in_candidate": result["missing_in_image"],
        "extra_in_candidate": result["extra_in_image"],
        "diffs": result["diffs"],
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--baseline-rootfs",
        default="/mnt/a20-baseline-rootfs",
    )
    parser.add_argument(
        "--candidate-rootfs",
        default="/mnt/a20-release-rootfs",
    )
    parser.add_argument(
        "--baseline-boot",
        type=pathlib.Path,
        default=pathlib.Path("backups/tf-128g-p1-boot-20261224"),
    )
    parser.add_argument(
        "--candidate-boot",
        default="/home/liufe/.cache/a20-build-release/out/boot",
    )
    parser.add_argument(
        "--report",
        default="out/a20-static-compare-128g-release.json",
    )
    args = parser.parse_args()
    report: dict[str, object] = {}

    baseline_packages = package_map(chroot(args.baseline_rootfs, "dpkg-query -W"))
    candidate_packages = package_map(
        chroot(args.candidate_rootfs, "dpkg-query -W")
    )
    report["packages"] = {
        "baseline_count": len(baseline_packages),
        "candidate_count": len(candidate_packages),
        "missing_in_candidate": sorted(
            set(baseline_packages) - set(candidate_packages)
        ),
        "extra_in_candidate": sorted(
            set(candidate_packages) - set(baseline_packages)
        ),
        "version_diffs": {
            p: {
                "baseline": baseline_packages[p],
                "candidate": candidate_packages[p],
            }
            for p in sorted(
                set(baseline_packages) & set(candidate_packages)
            )
            if baseline_packages[p] != candidate_packages[p]
        },
    }

    unit_cmd = (
        "systemctl list-unit-files --state={} --no-legend "
        "--no-pager | cut -d' ' -f1 | sort"
    )
    report["systemd"] = {
        "baseline_default": chroot(
            args.baseline_rootfs, "systemctl get-default"
        ).strip(),
        "candidate_default": chroot(
            args.candidate_rootfs, "systemctl get-default"
        ).strip(),
        "enabled": compare_candidate(
            {
                u: "enabled"
                for u in chroot(
                    args.baseline_rootfs, unit_cmd.format("enabled")
                ).split()
            },
            {
                u: "enabled"
                for u in chroot(
                    args.candidate_rootfs, unit_cmd.format("enabled")
                ).split()
            },
        ),
        "masked": compare_candidate(
            {
                u: "masked"
                for u in chroot(
                    args.baseline_rootfs, unit_cmd.format("masked")
                ).split()
            },
            {
                u: "masked"
                for u in chroot(
                    args.candidate_rootfs, unit_cmd.format("masked")
                ).split()
            },
        ),
    }

    report["accounts"] = {
        "passwd": compare_candidate(
            account_map(chroot(args.baseline_rootfs, "getent passwd")),
            account_map(chroot(args.candidate_rootfs, "getent passwd")),
        ),
        "group": compare_candidate(
            group_map(chroot(args.baseline_rootfs, "getent group")),
            group_map(chroot(args.candidate_rootfs, "getent group")),
        ),
    }

    manifest_cmd = (
        "cd {root} && find . -type f -printf '%P\\t%s\\t%m\\t%U\\t%G\\n' "
        "| sort"
    )
    hash_cmd = (
        "cd {root} && find . -type f -print0 "
        "| sort -z | xargs -0 sha256sum"
    )
    report["etc"] = {
        "baseline_files": len(list_files(
            chroot_shell(args.baseline_rootfs, manifest_cmd.format(root="/etc"))
        )),
        "candidate_files": len(list_files(
            chroot_shell(args.candidate_rootfs, manifest_cmd.format(root="/etc"))
        )),
        "manifest": compare_candidate(
            list_files(
                chroot_shell(
                    args.baseline_rootfs, manifest_cmd.format(root="/etc")
                )
            ),
            list_files(
                chroot_shell(
                    args.candidate_rootfs, manifest_cmd.format(root="/etc")
                )
            ),
        ),
        "hashes": compare_candidate(
            hash_files(
                chroot_shell(
                    args.baseline_rootfs, hash_cmd.format(root="/etc")
                )
            ),
            hash_files(
                chroot_shell(
                    args.candidate_rootfs, hash_cmd.format(root="/etc")
                )
            ),
        ),
    }

    trees = {
        "usr_local": "/usr/local",
        "usr_lib_systemd": "/usr/lib/systemd/system",
        "usr_lib_armbian": "/usr/lib/armbian",
        "opt": "/opt",
    }
    tree_report = {}
    for name, root in trees.items():
        command = manifest_cmd.format(root=root)
        baseline_files = list_files(
            chroot_shell(args.baseline_rootfs, command)
        )
        candidate_files = list_files(
            chroot_shell(args.candidate_rootfs, command)
        )
        tree_report[name] = {
            "files": {
                "baseline": len(baseline_files),
                "candidate": len(candidate_files),
            },
            "compare": compare_candidate(baseline_files, candidate_files),
        }
    report["trees"] = tree_report

    firmware_required = {}
    for rel in [
        "BCM4345C5.hcd",
        "brcmfmac43456-sdio.amlogic,sm1.txt",
        "brcmfmac43456-sdio.bin",
        "brcmfmac43456-sdio.txt",
        "brcmfmac43456-sdio.clm_blob",
    ]:
        baseline_hash = chroot(
            args.baseline_rootfs,
            f"sha256sum /usr/lib/firmware/brcm/{rel}",
        ).split()[0]
        candidate_hash = chroot(
            args.candidate_rootfs,
            f"sha256sum /usr/lib/firmware/brcm/{rel}",
        ).split()[0]
        firmware_required[rel] = {
            "baseline_sha256": baseline_hash,
            "candidate_sha256": candidate_hash,
            "match": baseline_hash == candidate_hash,
        }
    report["firmware_required"] = firmware_required

    updates_cmd = (
        "find /lib/modules/6.18.66-ophub/updates -maxdepth 1 -type f "
        "-printf '%f\\t%s\\n' 2>/dev/null | sort"
    )
    report["modules_updates"] = compare_candidate(
        name_size_map(chroot(args.baseline_rootfs, updates_cmd)),
        name_size_map(chroot(args.candidate_rootfs, updates_cmd)),
    )

    boot_report = {}
    for rel in [
        "uEnv.txt",
        "boot.scr",
        "zImage-6.18.66-osd2-n12-vblank-fix",
        "uInitrd-6.18.66",
        "dtb/amlogic/meson-sm1-a20-min.dtb",
    ]:
        baseline_hash = local_sha256(args.baseline_boot / rel)
        candidate_hash = wsl_sha256(f"{args.candidate_boot}/{rel}")
        boot_report[rel] = {
            "baseline_sha256": baseline_hash,
            "candidate_sha256": candidate_hash,
            "match": baseline_hash == candidate_hash,
        }
    report["boot"] = boot_report

    out = pathlib.Path(args.report)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {out}")
    print(
        "packages: "
        f"missing={len(report['packages']['missing_in_candidate'])} "
        f"extra={len(report['packages']['extra_in_candidate'])} "
        f"version_diffs={len(report['packages']['version_diffs'])}"
    )
    print(
        f"etc missing={len(report['etc']['manifest']['missing_in_candidate'])} "
        f"extra={len(report['etc']['manifest']['extra_in_candidate'])} "
        f"hash_diffs={len(report['etc']['hashes']['diffs'])}"
    )
    print(
        f"enabled missing={len(report['systemd']['enabled']['missing_in_candidate'])} "
        f"extra={len(report['systemd']['enabled']['extra_in_candidate'])}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
