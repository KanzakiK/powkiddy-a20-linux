#!/usr/bin/env python3
"""Offline checks for mandatory third-party license notices."""

from __future__ import annotations

import hashlib
import pathlib
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
FBNEO_LICENSE = (
    REPO_ROOT / "LICENSES/third-party/FBNeo-LICENSE.txt"
)
FBNEO_SHA256 = (
    "96fca694dfe45cd8cc5cb68ab2c6e10efa1ec3d6d1660205a8be30d5dbce81ab"
)


class ReleaseLicenseTests(unittest.TestCase):
    def test_root_mit_license_covers_only_a20_original_work(self) -> None:
        text = (REPO_ROOT / "LICENSE").read_text(encoding="utf-8")
        self.assertIn("MIT License", text)
        self.assertIn("KanzakiK and Powkiddy A20 Linux contributors", text)
        scope = (REPO_ROOT / "LICENSES/README.md").read_text(encoding="utf-8")
        self.assertIn("FBNeo", scope)
        self.assertIn("GPL-2.0-only", scope)
        self.assertIn("不覆盖", scope)

    def test_fbneo_full_license_is_present_and_verbatim(self) -> None:
        data = FBNEO_LICENSE.read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(), FBNEO_SHA256)
        text = data.decode("latin-1")
        self.assertIn("You may not sell, lease, rent", text)
        self.assertIn("You must make public any changes", text)
        self.assertIn("You must include, verbatim, the full text", text)
        self.assertIn("You may not ask for donations", text)


if __name__ == "__main__":
    unittest.main()
