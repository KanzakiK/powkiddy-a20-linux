#!/usr/bin/env python3
"""Localized A20 gamepad daemon messages."""

from __future__ import annotations

import pathlib


LOCALE_STATE = pathlib.Path("/etc/a20-locale.conf")

MESSAGES = {
    "zh-CN": {
        True: (
            "鼠标模式已开启",
            "长按 START 退出 · X 精准移动 · LB/RB 滚动",
        ),
        False: ("鼠标模式已关闭", "已恢复手柄模式"),
    },
    "en-US": {
        True: (
            "Mouse mode on",
            "Hold START to exit · X: precise movement · LB/RB: scroll",
        ),
        False: ("Mouse mode off", "Gamepad mode restored"),
    },
}


def current_locale(path: pathlib.Path = LOCALE_STATE) -> str:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return "zh-CN"
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line.startswith("A20_LOCALE="):
            continue
        code = line.split("=", 1)[1].strip()
        if code in MESSAGES:
            return code
    return "zh-CN"


def mouse_mode_message(
    enabled: bool,
    path: pathlib.Path = LOCALE_STATE,
) -> tuple[str, str]:
    return MESSAGES[current_locale(path)][enabled]
