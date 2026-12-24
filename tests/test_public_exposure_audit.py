#!/usr/bin/env python3
"""Offline tests for the public release exposure scanner."""

from __future__ import annotations

import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from audit_public_exposure import scan_line, split_accepted_metadata


class PublicExposureAuditTests(unittest.TestCase):
    def test_private_key_and_github_token_are_detected(self) -> None:
        findings = scan_line(
            "test",
            "config.txt",
            1,
            "-----BEGIN OPENSSH PRIVATE KEY----- ghp_abcdefghijklmnopqrstuvwxyz",
        )
        kinds = {item["kind"] for item in findings}
        self.assertIn("private-key", kinds)
        self.assertIn("github-token", kinds)

    def test_personal_path_and_lan_address_are_detected(self) -> None:
        findings = scan_line(
            "test",
            "script.ps1",
            2,
            r"C:\Users\liufe\key.pem 192.168.50.43",
        )
        kinds = {item["kind"] for item in findings}
        self.assertIn("windows-user-path", kinds)
        self.assertIn("private-lan-address", kinds)

    def test_ordinary_release_text_has_no_findings(self) -> None:
        self.assertEqual(
            scan_line("test", "README.md", 1, "A20 runtime rootfs"),
            [],
        )

    def test_reproducible_kernel_metadata_is_accepted(self) -> None:
        findings = scan_line(
            "superproject",
            "build/build-linux.sh",
            29,
            "    KBUILD_BUILD_USER=liufe \\",
        ) + scan_line(
            "superproject",
            "build/build-linux.sh",
            30,
            "    KBUILD_BUILD_HOST=Z7000 \\",
        )
        remaining, accepted = split_accepted_metadata(findings)
        self.assertEqual(remaining, [])
        self.assertEqual(len(accepted), 2)


if __name__ == "__main__":
    unittest.main()
