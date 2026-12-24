#!/usr/bin/env python3
"""Offline checks for static comparison manifests."""

from __future__ import annotations

import unittest

from compare_board_static import list_files


class StaticCompareTests(unittest.TestCase):
    def test_list_files_preserves_symlink_target(self) -> None:
        output = (
            "bin/a20-retroarch\tf\t1491\t755\t0\t0\t\n"
            "bin/retroarch\tl\t28\t777\t0\t0\t"
            "/usr/local/bin/a20-retroarch\n"
        )
        entries = list_files(output)
        self.assertEqual(entries["bin/a20-retroarch"][0], "f")
        self.assertEqual(entries["bin/retroarch"][0], "l")
        self.assertEqual(entries["bin/retroarch"][1], 28)
        self.assertEqual(
            entries["bin/retroarch"][5],
            "/usr/local/bin/a20-retroarch",
        )


if __name__ == "__main__":
    unittest.main()
