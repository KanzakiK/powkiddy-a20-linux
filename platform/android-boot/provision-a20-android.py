#!/usr/bin/env python3
"""Prepare, and only with --apply write, the stock-Android A20 boot chain."""

from __future__ import annotations

import argparse
import hashlib
import pathlib
import shlex
import subprocess
import sys
import tempfile

ENV_SIZE = 8 * 1024 * 1024
FIRST_BLOCK = 64 * 1024
ENV_DEVICE = "/dev/block/env"
UBOOT_OFFSET_SECTORS = 128
UBOOT_SIZE = 859648
UBOOT_SECTORS = 1679


def md5(data: bytes) -> str:
    return hashlib.md5(data).hexdigest()


def run(cmd: list[str], *, capture: bool = False) -> bytes | str:
    result = subprocess.run(
        cmd,
        check=True,
        stdout=subprocess.PIPE if capture else None,
        text=not capture,
    )
    return result.stdout if capture else ""


def adb_su(adb: list[str], command: str, *, capture: bool = False) -> bytes | str:
    # adb shell joins its argv with spaces and does not preserve grouping. Pass
    # one remote command line so Android's shell keeps the su command quoted.
    remote = "su -c " + shlex.quote(command)
    return run(adb + ["exec-out" if capture else "shell", remote],
               capture=capture)


def check_root(adb: list[str]) -> None:
    identity = adb_su(adb, "id", capture=True)
    if b"uid=0" not in identity:
        raise RuntimeError(f"stock Android root is required, got: {identity!r}")


def read_env(adb: list[str]) -> bytes:
    data = adb_su(
        adb,
        f"dd if={ENV_DEVICE} bs=1048576 count=8 2>/dev/null",
        capture=True,
    )
    if len(data) != ENV_SIZE:
        raise RuntimeError(f"env backup is {len(data)} bytes, expected {ENV_SIZE}")
    return data


def build_chain_env(script_dir: pathlib.Path, work: pathlib.Path,
                    original: bytes) -> pathlib.Path:
    first = work / "env-original-64k.bin"
    chain = work / "env-chain-64k.bin"
    first.write_bytes(original[:FIRST_BLOCK])
    run([
        sys.executable,
        str(script_dir / "build-env.py"),
        "--input",
        str(first),
        "--output",
        str(chain),
    ])
    if chain.stat().st_size != FIRST_BLOCK:
        raise RuntimeError("generated chain env has unexpected size")
    return chain


def verify_uboot(path: pathlib.Path, expected_md5: str | None) -> str:
    data = path.read_bytes()
    if len(data) != UBOOT_SIZE:
        raise RuntimeError(
            f"U-Boot padded image is {len(data)} bytes, expected {UBOOT_SIZE}"
        )
    digest = md5(data)
    if expected_md5 and digest != expected_md5.lower():
        raise RuntimeError(
            f"U-Boot MD5 mismatch: got {digest}, expected {expected_md5.lower()}"
        )
    return digest


def write_chain(adb: list[str], work: pathlib.Path, chain: pathlib.Path,
                uboot: pathlib.Path) -> None:
    remote = "/data/local/tmp/a20-provision"
    run(adb + ["shell", "rm", "-rf", remote])
    run(adb + ["shell", "mkdir", "-p", remote])
    run(adb + ["push", str(chain), f"{remote}/env-chain-64k.bin"])
    run(adb + ["push", str(uboot), f"{remote}/uboot-v13-padded.bin"])

    adb_su(
        adb,
        f"dd if={remote}/env-chain-64k.bin of={ENV_DEVICE} "
        "bs=65536 count=1 conv=fsync",
    )
    adb_su(
        adb,
        f"dd if={remote}/uboot-v13-padded.bin of={ENV_DEVICE} "
        f"bs=512 seek={UBOOT_OFFSET_SECTORS} count={UBOOT_SECTORS} conv=fsync",
    )
    adb_su(adb, "sync")

    first_readback = adb_su(
        adb,
        f"dd if={ENV_DEVICE} bs=65536 count=1 2>/dev/null",
        capture=True,
    )
    if first_readback != chain.read_bytes():
        raise RuntimeError("64 KiB env readback verification failed")

    uboot_readback = adb_su(
        adb,
        f"dd if={ENV_DEVICE} bs=512 skip={UBOOT_OFFSET_SECTORS} "
        f"count={UBOOT_SECTORS} 2>/dev/null",
        capture=True,
    )
    if uboot_readback != uboot.read_bytes():
        raise RuntimeError("mainline U-Boot readback verification failed")
    adb_su(adb, f"rm -rf {shlex.quote(remote)}")


def install_guard(adb: list[str], script_dir: pathlib.Path, chain: pathlib.Path) -> None:
    remote = "/data/local/tmp/a20-provision"
    run(adb + ["shell", "rm", "-rf", remote])
    run(adb + ["shell", "mkdir", "-p", remote])
    run(adb + ["push", str(script_dir / "a20-env-guard.sh"),
               f"{remote}/a20-env-guard.sh"])
    run(adb + ["push", str(script_dir / "a20_env_guard.rc"),
               f"{remote}/a20_env_guard.rc"])
    run(adb + ["push", str(chain), f"{remote}/env-chain-64k.bin"])

    mount = subprocess.run(
        adb + ["shell", "su", "-c", "mount -o rw,remount /vendor"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    if mount.returncode != 0:
        raise RuntimeError(f"could not remount /vendor read-write: {mount.stdout}")

    adb_su(
        adb,
        "mkdir -p /vendor/bin /vendor/etc/init /vendor/etc/a20-env-guard; "
        f"cp {remote}/a20-env-guard.sh /vendor/bin/a20-env-guard.sh; "
        f"cp {remote}/a20_env_guard.rc /vendor/etc/init/a20_env_guard.rc; "
        f"cp {remote}/env-chain-64k.bin /vendor/etc/a20-env-guard/env-chain-64k.bin; "
        "chmod 0755 /vendor/bin/a20-env-guard.sh; "
        "chmod 0644 /vendor/etc/init/a20_env_guard.rc "
        "/vendor/etc/a20-env-guard/env-chain-64k.bin; "
        "sync; "
        f"rm -rf {shlex.quote(remote)}",
    )

    expected = {
        "/vendor/bin/a20-env-guard.sh":
            script_dir / "a20-env-guard.sh",
        "/vendor/etc/init/a20_env_guard.rc":
            script_dir / "a20_env_guard.rc",
        "/vendor/etc/a20-env-guard/env-chain-64k.bin": chain,
    }
    for remote_path, local_path in expected.items():
        actual = adb_su(
            adb,
            f"cat {shlex.quote(remote_path)}",
            capture=True,
        )
        if actual != local_path.read_bytes():
            raise RuntimeError(
                f"Android guard readback verification failed: {remote_path}"
            )


def main() -> int:
    script_dir = pathlib.Path(__file__).resolve().parent
    repo_root = script_dir.parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--serial", help="adb serial when multiple devices exist")
    parser.add_argument(
        "--uboot",
        type=pathlib.Path,
        default=repo_root / "out/u-boot/uboot-v13-padded.bin",
    )
    parser.add_argument(
        "--expected-uboot-md5",
        default="bf5ea5cf9743e41f35154f88aa909623",
    )
    parser.add_argument("--work-dir", type=pathlib.Path)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--install-guard", action="store_true")
    parser.add_argument(
        "--guard-only",
        action="store_true",
        help=(
            "with --install-guard, update /vendor guard assets without "
            "writing /dev/block/env or mainline U-Boot"
        ),
    )
    args = parser.parse_args()
    if args.guard_only and not args.install_guard:
        parser.error("--guard-only requires --install-guard")

    work = args.work_dir or pathlib.Path(tempfile.mkdtemp(prefix="a20-android-"))
    work.mkdir(parents=True, exist_ok=True)
    adb = ["adb"]
    if args.serial:
        adb += ["-s", args.serial]

    run(adb + ["get-state"])
    check_root(adb)
    original = read_env(adb)
    backup = work / "env-original-8m.bin"
    backup.write_bytes(original)
    chain = build_chain_env(script_dir, work, original)
    uboot_md5 = None
    if not args.guard_only:
        uboot_md5 = verify_uboot(args.uboot, args.expected_uboot_md5)

    print(f"env backup: {backup} (md5={md5(original)})")
    print(f"chain env:  {chain} (md5={md5(chain.read_bytes())})")
    if args.guard_only:
        print("guard-only: /vendor guard assets; env and U-Boot are read-only")
    else:
        print(f"U-Boot:     {args.uboot} (md5={uboot_md5})")
        print(
            f"targets:    {ENV_DEVICE} offset 0/65536, "
            "LBA 128/1679 within env"
        )

    if not args.apply:
        if args.guard_only:
            print(
                "dry run only; rerun with --apply --install-guard --guard-only "
                "to update /vendor guard assets"
            )
        else:
            print("dry run only; rerun with --apply to write eMMC env")
        return 0

    if not args.guard_only:
        write_chain(adb, work, chain, args.uboot)
        print(
            "eMMC env and mainline U-Boot written and read back successfully"
        )

    if args.install_guard:
        install_guard(adb, script_dir, chain)
        print("Android env guard installed under /vendor")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, subprocess.CalledProcessError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(1)
