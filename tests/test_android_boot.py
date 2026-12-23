#!/usr/bin/env python3
"""Offline regression checks for the Android boot-env helpers."""

from __future__ import annotations

import hashlib
import importlib.util
import pathlib
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
BOOT_ENV = REPO_ROOT / "platform/android-boot/build-env.py"
PROVISION = REPO_ROOT / "platform/android-boot/provision-a20-android.py"


def load_module(name: str, path: pathlib.Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def make_env(entries: list[bytes]) -> bytes:
    body = b"\x00".join(entries) + b"\x00\x00"
    payload = body + b"\x00" * (65536 - 4 - len(body))
    crc = zlib.crc32(payload) & 0xFFFFFFFF
    return struct.pack("<I", crc) + payload


class AndroidBootTests(unittest.TestCase):
    def test_build_env_replaces_only_bootcmd(self) -> None:
        build_env = load_module("a20_build_env", BOOT_ENV)
        original = make_env([
            b"bootcmd=run storeboot",
            b"serial#=test-serial",
            b"ethaddr=02:00:00:00:00:01",
        ])
        with tempfile.TemporaryDirectory() as tmp:
            source = pathlib.Path(tmp) / "env.bin"
            output = pathlib.Path(tmp) / "chain.bin"
            source.write_bytes(original)
            result = subprocess.run(
                [
                    sys.executable,
                    str(BOOT_ENV),
                    "--input",
                    str(source),
                    "--output",
                    str(output),
                ],
                check=True,
                capture_output=True,
                text=True,
            )
            generated = output.read_bytes()
        self.assertIn("wrote", result.stdout)
        self.assertEqual(len(generated), 65536)
        self.assertTrue(build_env.crc_ok(generated))
        entries = build_env.parse_env(generated)
        self.assertEqual(entries[0], build_env.CHAIN_BOOTCMD)
        self.assertIn(b"serial#=test-serial", entries)
        self.assertIn(b"ethaddr=02:00:00:00:00:01", entries)

    def test_adb_su_passes_one_quoted_remote_command(self) -> None:
        provision = load_module("a20_provision", PROVISION)
        captured: dict[str, object] = {}

        def fake_run(cmd, *, capture=False):
            captured["cmd"] = cmd
            captured["capture"] = capture
            return b"" if capture else ""

        original_run = provision.run
        provision.run = fake_run
        try:
            provision.adb_su(
                ["adb"],
                "dd if=/dev/block/env bs=65536 count=1 2>/dev/null",
                capture=True,
            )
        finally:
            provision.run = original_run
        self.assertTrue(captured["capture"])
        self.assertEqual(
            captured["cmd"],
            [
                "adb",
                "exec-out",
                "su -c 'dd if=/dev/block/env bs=65536 count=1 2>/dev/null'",
            ],
        )

    def test_verify_uboot_checks_size_and_md5(self) -> None:
        provision = load_module("a20_provision_verify", PROVISION)
        with tempfile.TemporaryDirectory() as tmp:
            padded = pathlib.Path(tmp) / "uboot.bin"
            payload = b"\x5a" * provision.UBOOT_SIZE
            padded.write_bytes(payload)
            expected = hashlib.md5(payload).hexdigest()
            self.assertEqual(
                provision.verify_uboot(padded, expected),
                expected,
            )
            with self.assertRaises(RuntimeError):
                provision.verify_uboot(padded, "0" * 32)


if __name__ == "__main__":
    unittest.main()
