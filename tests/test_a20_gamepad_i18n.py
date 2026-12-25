#!/usr/bin/env python3
"""Offline checks for localized A20 gamepad notifications."""

from __future__ import annotations

import importlib.util
import pathlib
import tempfile
import unittest


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
MODULE = REPO_ROOT / "platform/input/a20_gamepad_i18n.py"


def load_module():
    spec = importlib.util.spec_from_file_location("a20_gamepad_i18n", MODULE)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class GamepadI18nTests(unittest.TestCase):
    def test_chinese_mouse_mode_messages(self) -> None:
        module = load_module()
        with tempfile.TemporaryDirectory() as tmp:
            state = pathlib.Path(tmp) / "a20-locale.conf"
            state.write_text("A20_LOCALE=zh-CN\n", encoding="utf-8")
            self.assertEqual(
                module.mouse_mode_message(True, state),
                (
                    "鼠标模式已开启",
                    "长按 START 退出 · X 精准移动 · LB/RB 滚动",
                ),
            )
            self.assertEqual(
                module.mouse_mode_message(False, state),
                ("鼠标模式已关闭", "已恢复手柄模式"),
            )

    def test_english_mouse_mode_messages(self) -> None:
        module = load_module()
        with tempfile.TemporaryDirectory() as tmp:
            state = pathlib.Path(tmp) / "a20-locale.conf"
            state.write_text("A20_LOCALE=en-US\n", encoding="utf-8")
            self.assertEqual(
                module.mouse_mode_message(True, state),
                (
                    "Mouse mode on",
                    "Hold START to exit · X: precise movement · "
                    "LB/RB: scroll",
                ),
            )
            self.assertEqual(
                module.mouse_mode_message(False, state),
                ("Mouse mode off", "Gamepad mode restored"),
            )

    def test_missing_or_unknown_locale_falls_back_to_chinese(self) -> None:
        module = load_module()
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            self.assertEqual(module.current_locale(root / "missing.conf"), "zh-CN")
            state = root / "a20-locale.conf"
            state.write_text("A20_LOCALE=fr-FR\n", encoding="utf-8")
            self.assertEqual(module.current_locale(state), "zh-CN")


if __name__ == "__main__":
    unittest.main()
