#!/usr/bin/env python3
"""Offline regression checks for the Android boot-env helpers."""

from __future__ import annotations

import hashlib
import importlib.util
import os
import pathlib
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from contextlib import redirect_stdout
from io import StringIO
from unittest import mock

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
BOOT_ENV = REPO_ROOT / "platform/android-boot/build-env.py"
PROVISION = REPO_ROOT / "platform/android-boot/provision-a20-android.py"
GUARD = REPO_ROOT / "platform/android-boot/a20-env-guard.sh"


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

    def test_main_dry_run_only_reads_and_writes_local_backup(self) -> None:
        provision = load_module("a20_provision_dry_run", PROVISION)
        original = make_env([b"bootcmd=run storeboot"]) + bytes(
            provision.ENV_SIZE - 65536
        )
        remote_calls: list[list[str]] = []
        real_run = provision.run

        def fake_run(cmd, *, capture=False):
            if cmd and cmd[0] == "adb":
                remote_calls.append(cmd)
                return ""
            return real_run(cmd, capture=capture)

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = pathlib.Path(tmp)
            uboot = tmp_path / "uboot.bin"
            uboot.write_bytes(b"\x5a" * provision.UBOOT_SIZE)
            work = tmp_path / "work"
            stdout = StringIO()
            argv = [
                str(PROVISION),
                "--work-dir",
                str(work),
                "--uboot",
                str(uboot),
                "--expected-uboot-md5",
                hashlib.md5(uboot.read_bytes()).hexdigest(),
            ]
            with (
                mock.patch.object(provision, "run", fake_run),
                mock.patch.object(provision, "check_root"),
                mock.patch.object(
                    provision, "read_env", return_value=original
                ),
                mock.patch.object(sys, "argv", argv),
                redirect_stdout(stdout),
            ):
                self.assertEqual(provision.main(), 0)
            self.assertEqual(
                remote_calls, [["adb", "get-state"]]
            )
            self.assertEqual(
                (work / "env-original-8m.bin").read_bytes(), original
            )
            self.assertEqual(
                len((work / "env-chain-64k.bin").read_bytes()), 65536
            )
            self.assertIn("dry run only", stdout.getvalue())

    def test_main_apply_calls_write_and_guard_install(self) -> None:
        provision = load_module("a20_provision_apply", PROVISION)
        original = make_env([b"bootcmd=run storeboot"]) + bytes(
            provision.ENV_SIZE - 65536
        )
        events: list[tuple[str, str]] = []
        real_run = provision.run

        def fake_run(cmd, *, capture=False):
            if cmd and cmd[0] == "adb":
                events.append(("run", " ".join(cmd)))
                return ""
            return real_run(cmd, capture=capture)

        def fake_write_chain(adb, work, chain, uboot):
            events.append(("write", str(chain)))

        def fake_install_guard(adb, script_dir, chain):
            events.append(("guard", str(chain)))

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = pathlib.Path(tmp)
            uboot = tmp_path / "uboot.bin"
            uboot.write_bytes(b"\x5a" * provision.UBOOT_SIZE)
            work = tmp_path / "work"
            argv = [
                str(PROVISION),
                "--work-dir",
                str(work),
                "--uboot",
                str(uboot),
                "--expected-uboot-md5",
                hashlib.md5(uboot.read_bytes()).hexdigest(),
                "--apply",
                "--install-guard",
            ]
            with (
                mock.patch.object(provision, "run", fake_run),
                mock.patch.object(provision, "check_root"),
                mock.patch.object(
                    provision, "read_env", return_value=original
                ),
                mock.patch.object(
                    provision, "write_chain", side_effect=fake_write_chain
                ),
                mock.patch.object(
                    provision,
                    "install_guard",
                    side_effect=fake_install_guard,
                ),
                mock.patch.object(sys, "argv", argv),
                redirect_stdout(StringIO()),
            ):
                self.assertEqual(provision.main(), 0)
        self.assertEqual(events[0], ("run", "adb get-state"))
        self.assertEqual(
            [name for name, _ in events], ["run", "write", "guard"]
        )

    def test_main_guard_only_updates_vendor_without_env_write(self) -> None:
        provision = load_module("a20_provision_guard_only", PROVISION)
        original = make_env([b"bootcmd=run storeboot"]) + bytes(
            provision.ENV_SIZE - 65536
        )
        events: list[tuple[str, str]] = []
        real_run = provision.run

        def fake_run(cmd, *, capture=False):
            if cmd and cmd[0] == "adb":
                events.append(("run", " ".join(cmd)))
                return ""
            return real_run(cmd, capture=capture)

        def fake_write_chain(adb, work, chain, uboot):
            events.append(("write", str(chain)))

        def fake_install_guard(adb, script_dir, chain):
            events.append(("guard", str(chain)))

        with tempfile.TemporaryDirectory() as tmp:
            work = pathlib.Path(tmp) / "work"
            stdout = StringIO()
            argv = [
                str(PROVISION),
                "--work-dir",
                str(work),
                "--apply",
                "--install-guard",
                "--guard-only",
            ]
            with (
                mock.patch.object(provision, "run", fake_run),
                mock.patch.object(provision, "check_root"),
                mock.patch.object(
                    provision, "read_env", return_value=original
                ),
                mock.patch.object(
                    provision, "write_chain", side_effect=fake_write_chain
                ),
                mock.patch.object(
                    provision,
                    "install_guard",
                    side_effect=fake_install_guard,
                ),
                mock.patch.object(sys, "argv", argv),
                redirect_stdout(stdout),
            ):
                self.assertEqual(provision.main(), 0)
        self.assertEqual(
            [name for name, _ in events], ["run", "guard"]
        )
        self.assertIn("guard-only", stdout.getvalue())

    def test_write_chain_writes_and_reads_back_both_regions(self) -> None:
        provision = load_module("a20_provision_write_chain", PROVISION)
        chain_bytes = make_env([b"bootcmd=test-chain"])
        uboot_bytes = b"\xa5" * provision.UBOOT_SIZE
        remote_files: dict[str, bytes] = {}
        env_bytes = bytearray(
            provision.UBOOT_OFFSET_SECTORS * 512 + provision.UBOOT_SIZE
        )

        def fake_run(cmd, *, capture=False):
            if len(cmd) >= 4 and cmd[:2] == ["adb", "push"]:
                remote_files[cmd[3]] = pathlib.Path(cmd[2]).read_bytes()
            return b"" if capture else ""

        def fake_adb_su(adb, command, *, capture=False):
            if "of=/dev/block/env" in command and "env-chain" in command:
                name = command.split("if=", 1)[1].split()[0]
                env_bytes[:65536] = remote_files[name]
            elif "of=/dev/block/env" in command and "uboot-v13" in command:
                name = command.split("if=", 1)[1].split()[0]
                offset = provision.UBOOT_OFFSET_SECTORS * 512
                env_bytes[offset:offset + provision.UBOOT_SIZE] = (
                    remote_files[name]
                )
            elif capture and "bs=65536 count=1" in command:
                return bytes(env_bytes[:65536])
            elif capture and "skip=128" in command:
                offset = provision.UBOOT_OFFSET_SECTORS * 512
                return bytes(env_bytes[offset:offset + provision.UBOOT_SIZE])
            return b"" if capture else ""

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = pathlib.Path(tmp)
            chain = tmp_path / "env-chain-64k.bin"
            uboot = tmp_path / "uboot.bin"
            chain.write_bytes(chain_bytes)
            uboot.write_bytes(uboot_bytes)
            with (
                mock.patch.object(provision, "run", fake_run),
                mock.patch.object(provision, "adb_su", fake_adb_su),
            ):
                provision.write_chain(["adb"], tmp_path, chain, uboot)
        self.assertEqual(bytes(env_bytes[:65536]), chain_bytes)
        offset = provision.UBOOT_OFFSET_SECTORS * 512
        self.assertEqual(
            bytes(env_bytes[offset:offset + provision.UBOOT_SIZE]),
            uboot_bytes,
        )

    def test_write_chain_rejects_readback_mismatch(self) -> None:
        provision = load_module("a20_provision_bad_readback", PROVISION)
        chain_bytes = make_env([b"bootcmd=test-chain"])
        uboot_bytes = b"\x5a" * provision.UBOOT_SIZE
        remote_files: dict[str, bytes] = {}

        def fake_run(cmd, *, capture=False):
            if len(cmd) >= 4 and cmd[:2] == ["adb", "push"]:
                remote_files[cmd[3]] = pathlib.Path(cmd[2]).read_bytes()
            return b"" if capture else ""

        def fake_adb_su(adb, command, *, capture=False):
            if capture and "bs=65536 count=1" in command:
                return b"X" * 65536
            if capture and "skip=128" in command:
                return remote_files[
                    "/data/local/tmp/a20-provision/uboot-v13-padded.bin"
                ]
            return b"" if capture else ""

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = pathlib.Path(tmp)
            chain = tmp_path / "env-chain-64k.bin"
            uboot = tmp_path / "uboot.bin"
            chain.write_bytes(chain_bytes)
            uboot.write_bytes(uboot_bytes)
            with (
                mock.patch.object(provision, "run", fake_run),
                mock.patch.object(provision, "adb_su", fake_adb_su),
            ):
                with self.assertRaisesRegex(
                    RuntimeError, "64 KiB env readback"
                ):
                    provision.write_chain(["adb"], tmp_path, chain, uboot)

    def test_install_guard_remounts_vendor_and_copies_all_assets(self) -> None:
        provision = load_module("a20_provision_guard", PROVISION)
        run_calls: list[list[str]] = []
        su_commands: list[str] = []
        mount_calls: list[list[str]] = []
        script_dir = pathlib.Path(provision.__file__).parent

        def fake_run(cmd, *, capture=False):
            run_calls.append(cmd)
            return b"" if capture else ""

        def fake_su(adb, command, *, capture=False):
            su_commands.append(command)
            if capture and command.startswith("cat /vendor/"):
                path = command[4:]
                if path == "/vendor/bin/a20-env-guard.sh":
                    return (script_dir / "a20-env-guard.sh").read_bytes()
                if path == "/vendor/etc/init/a20_env_guard.rc":
                    return (script_dir / "a20_env_guard.rc").read_bytes()
                if path == "/vendor/etc/a20-env-guard/env-chain-64k.bin":
                    return chain.read_bytes()
            return b"" if capture else ""

        def fake_subprocess_run(cmd, **kwargs):
            mount_calls.append(cmd)
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

        with tempfile.TemporaryDirectory() as tmp:
            chain = pathlib.Path(tmp) / "env-chain-64k.bin"
            chain.write_bytes(b"x" * 65536)
            with (
                mock.patch.object(provision, "run", fake_run),
                mock.patch.object(provision, "adb_su", fake_su),
                mock.patch.object(
                    provision.subprocess, "run", fake_subprocess_run
                ),
            ):
                provision.install_guard(
                    ["adb"],
                    script_dir,
                    chain,
                )
        self.assertEqual(mount_calls[0][:4], ["adb", "shell", "su", "-c"])
        self.assertEqual(mount_calls[0][4], "mount -o rw,remount /vendor")
        pushed = [
            cmd[2].rsplit("/", 1)[-1]
            for cmd in run_calls
            if len(cmd) >= 4 and cmd[:2] == ["adb", "push"]
        ]
        self.assertEqual(
            pushed,
            ["a20-env-guard.sh", "a20_env_guard.rc", "env-chain-64k.bin"],
        )
        copy_commands = [
            cmd for cmd in su_commands if cmd.startswith("mkdir -p /vendor/bin")
        ]
        read_commands = [
            cmd for cmd in su_commands if cmd.startswith("cat /vendor/")
        ]
        self.assertEqual(len(copy_commands), 1)
        self.assertEqual(len(read_commands), 3)
        for expected in (
            "/vendor/bin/a20-env-guard.sh",
            "/vendor/etc/init/a20_env_guard.rc",
            "/vendor/etc/a20-env-guard/env-chain-64k.bin",
            "chmod 0755",
            "chmod 0644",
            "sync",
        ):
            self.assertIn(expected, copy_commands[0])

    def test_install_guard_rejects_readback_mismatch(self) -> None:
        provision = load_module("a20_provision_guard_bad_readback", PROVISION)
        script_dir = pathlib.Path(provision.__file__).parent

        def fake_run(cmd, *, capture=False):
            return b"" if capture else ""

        def fake_su(adb, command, *, capture=False):
            if capture and command == "cat /vendor/bin/a20-env-guard.sh":
                return (script_dir / "a20-env-guard.sh").read_bytes()
            if capture and command == "cat /vendor/etc/init/a20_env_guard.rc":
                return (script_dir / "a20_env_guard.rc").read_bytes()
            if capture:
                return b"wrong guard env"
            return b"" if capture else ""

        def fake_subprocess_run(cmd, **kwargs):
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

        with tempfile.TemporaryDirectory() as tmp:
            chain = pathlib.Path(tmp) / "env-chain-64k.bin"
            chain.write_bytes(b"x" * 65536)
            with (
                mock.patch.object(provision, "run", fake_run),
                mock.patch.object(provision, "adb_su", fake_su),
                mock.patch.object(
                    provision.subprocess, "run", fake_subprocess_run
                ),
            ):
                with self.assertRaisesRegex(
                    RuntimeError, "Android guard readback verification failed"
                ):
                    provision.install_guard(["adb"], script_dir, chain)

    def _run_guard(
        self,
        dev: pathlib.Path,
        image: pathlib.Path,
        state: pathlib.Path,
        expected_md5: str | None = None,
    ) -> subprocess.CompletedProcess[str]:
        env = os.environ.copy()
        env.update(
            {
                "A20_ENV_GUARD_DEV": str(dev),
                "A20_ENV_GUARD_IMAGE": str(image),
                "A20_ENV_GUARD_STATE": str(state),
            }
        )
        if expected_md5 is not None:
            env["A20_ENV_GUARD_EXPECTED_MD5"] = expected_md5
        return subprocess.run(
            ["sh", str(GUARD), "--once"],
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )

    def test_guard_restores_chain_env_and_verifies_readback(self) -> None:
        build_env = load_module("a20_build_env_guard", BOOT_ENV)
        chain = make_env([
            build_env.CHAIN_BOOTCMD,
            b"serial#=test-serial",
        ])
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            dev = root / "env"
            image = root / "env-chain-64k.bin"
            state = root / "state"
            dev.write_bytes(bytes(65536))
            image.write_bytes(chain)
            result = self._run_guard(
                dev,
                image,
                state,
                hashlib.md5(chain).hexdigest(),
            )
            log = (state / "guard.log").read_text()
            self.assertEqual(result.returncode, 0)
            self.assertEqual(dev.read_bytes(), chain)
            self.assertIn("RESTORE reason=startup", log)
            self.assertIn("RESTORE_OK", log)

    def test_guard_skips_write_when_chain_is_already_present(self) -> None:
        build_env = load_module("a20_build_env_present", BOOT_ENV)
        chain = make_env([build_env.CHAIN_BOOTCMD])
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            dev = root / "env"
            image = root / "env-chain-64k.bin"
            state = root / "state"
            dev.write_bytes(chain)
            image.write_bytes(b"bad image should not be used")
            self._run_guard(dev, image, state)
            log = (state / "guard.log").read_text()
            self.assertEqual(dev.read_bytes(), chain)
            self.assertIn("OK chain_bootcmd_present", log)
            self.assertNotIn("RESTORE reason=", log)

    def test_guard_refuses_bad_image_and_md5_mismatch(self) -> None:
        build_env = load_module("a20_build_env_bad_guard", BOOT_ENV)
        chain = make_env([build_env.CHAIN_BOOTCMD])
        original = bytes([0x11]) * 65536
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            dev = root / "env"
            image = root / "env-chain-64k.bin"
            state_bad = root / "state-bad"
            state_md5 = root / "state-md5"
            dev.write_bytes(original)
            image.write_bytes(bytes(65536))
            self._run_guard(dev, image, state_bad)
            self.assertEqual(dev.read_bytes(), original)
            self.assertIn(
                "ERROR missing_or_bad_image",
                (state_bad / "guard.log").read_text(),
            )

            image.write_bytes(chain)
            self._run_guard(dev, image, state_md5, "0" * 32)
            self.assertEqual(dev.read_bytes(), original)
            self.assertIn(
                "ERROR image_md5_mismatch",
                (state_md5 / "guard.log").read_text(),
            )

            state_oversize = root / "state-oversize"
            image.write_bytes(chain + b"\x00")
            self._run_guard(dev, image, state_oversize)
            self.assertEqual(dev.read_bytes(), original)
            self.assertIn(
                "ERROR missing_or_bad_image",
                (state_oversize / "guard.log").read_text(),
            )


if __name__ == "__main__":
    unittest.main()
