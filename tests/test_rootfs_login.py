#!/usr/bin/env python3
"""Offline tests for rootfs login-path verification."""

from __future__ import annotations

import pathlib
import subprocess
import tempfile
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
CHECKER = REPO_ROOT / "tests/check-rootfs-login.sh"


def write(path: pathlib.Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="ascii")


class RootfsLoginTests(unittest.TestCase):
    def check(
        self,
        *,
        root_hash: str,
        lordos_hash: str,
        root_key: str = "",
        lordos_key: str = "",
    ) -> bool:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            write(
                root / "etc/shadow",
                f"root:{root_hash}:1::::::\n"
                f"lordos:{lordos_hash}:1::::::\n",
            )
            if root_key:
                write(root / "root/.ssh/authorized_keys", root_key)
            if lordos_key:
                write(
                    root / "home/lordos/.ssh/authorized_keys",
                    lordos_key,
                )
            result = subprocess.run(
                ["sh", str(CHECKER), str(root)],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            return result.returncode == 0

    def test_default_lordos_password_is_a_valid_login_path(self) -> None:
        self.assertTrue(
            self.check(root_hash="!", lordos_hash="$6$salt$hash")
        )

    def test_root_key_is_a_valid_login_path(self) -> None:
        self.assertTrue(
            self.check(
                root_hash="!",
                lordos_hash="!",
                root_key="ssh-ed25519 AAAA test\n",
            )
        )

    def test_lordos_key_is_a_valid_login_path(self) -> None:
        self.assertTrue(
            self.check(
                root_hash="!",
                lordos_hash="!",
                lordos_key="ssh-ed25519 AAAA test\n",
            )
        )

    def test_all_accounts_locked_without_keys_is_rejected(self) -> None:
        self.assertFalse(
            self.check(root_hash="!", lordos_hash="!")
        )

    def test_comment_only_authorized_keys_is_rejected(self) -> None:
        self.assertFalse(
            self.check(
                root_hash="!",
                lordos_hash="!",
                root_key="# comment only\n",
            )
        )


if __name__ == "__main__":
    unittest.main()
