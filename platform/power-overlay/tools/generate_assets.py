#!/usr/bin/env python3
"""Generate the three identical RGB565 power-menu states."""

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent / "assets"
FONT_BOLD = "C:/Windows/Fonts/msyhbd.ttc"
FONT_REGULAR = "C:/Windows/Fonts/msyh.ttc"


def font(path, size):
    return ImageFont.truetype(path, size)


def rounded(draw, box, radius, fill, outline=None, width=1):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def icon_continue(draw, x, y, color, k):
    draw.ellipse((x, y, x + 46 * k, y + 46 * k), outline=color, width=max(1, round(3 * k)))
    draw.polygon(
        [
            (x + 19 * k, y + 13 * k),
            (x + 19 * k, y + 33 * k),
            (x + 34 * k, y + 23 * k),
        ],
        fill=color,
    )


def icon_restart(draw, x, y, color, k):
    draw.arc(
        (x + 5 * k, y + 5 * k, x + 41 * k, y + 41 * k),
        35,
        320,
        fill=color,
        width=max(1, round(4 * k)),
    )
    draw.polygon(
        [
            (x + 34 * k, y + 4 * k),
            (x + 44 * k, y + 17 * k),
            (x + 29 * k, y + 17 * k),
        ],
        fill=color,
    )


def icon_power(draw, x, y, color, k):
    draw.arc(
        (x + 5 * k, y + 6 * k, x + 41 * k, y + 42 * k),
        300,
        240,
        fill=color,
        width=max(1, round(4 * k)),
    )
    draw.line(
        (x + 23 * k, y + 3 * k, x + 23 * k, y + 25 * k),
        fill=color,
        width=max(1, round(4 * k)),
    )


def render(selected, W, H):
    image = Image.new("RGB", (W, H), "#0d1117")
    draw = ImageDraw.Draw(image)
    k = W / 960.0

    def px(value):
        return round(value * k)

    draw.rectangle((0, 0, W, px(86)), fill="#111820")
    draw.line((0, px(86), W, px(86)), fill="#26313d", width=max(1, px(2)))
    draw.text((px(52), px(24)), "电源菜单", font=font(FONT_BOLD, px(34)), fill="#f3f6f8")
    draw.text((W - px(206), px(34)), "A20", font=font(FONT_BOLD, px(24)), fill="#f3a64f")

    items = [
        ("continue", "继续使用", "返回当前画面", "#f3a64f", icon_continue),
        ("reboot", "重启", "重新启动系统", "#54c6b7", icon_restart),
        ("poweroff", "关机", "安全关闭系统", "#f07067", icon_power),
    ]
    start_y = px(122)
    card_h = px(146)
    gap = px(18)
    left = px(90)
    right = W - px(90)
    for index, (key, title, subtitle, accent, icon) in enumerate(items):
        y = start_y + index * (card_h + gap)
        active = key == selected
        fill = "#1d2732" if active else "#141b23"
        outline = accent if active else "#2a3642"
        rounded(
            draw,
            (left, y, right, y + card_h),
            max(1, px(16)),
            fill,
            outline,
            max(1, px(3 if active else 2)),
        )
        if active:
            rounded(
                draw,
                (left + px(8), y + px(8), left + px(18), y + card_h - px(8)),
                max(1, px(5)),
                accent,
            )
        icon(draw, left + px(38), y + px(48), accent, k)
        draw.text(
            (left + px(112), y + px(29)),
            title,
            font=font(FONT_BOLD, px(31)),
            fill="#f7fafc" if active else "#d7dee6",
        )
        draw.text(
            (left + px(112), y + px(77)),
            subtitle,
            font=font(FONT_REGULAR, px(19)),
            fill="#b7c2ce" if active else "#84909d",
        )
        if active:
            draw.text(
                (right - px(98), y + px(58)),
                "已选择",
                font=font(FONT_BOLD, px(18)),
                fill=accent,
            )

    draw.line((px(52), px(628), W - px(52), px(628)), fill="#26313d", width=max(1, px(2)))
    draw.text(
        (px(52), px(654)),
        "方向键选择   ·   A 确认   ·   B 取消",
        font=font(FONT_REGULAR, px(20)),
        fill="#93a0ad",
    )
    draw.text(
        (W - px(250), px(654)),
        "按住电源键 1.2 秒",
        font=font(FONT_REGULAR, px(18)),
        fill="#66727e",
    )

    rgb = np.asarray(image, dtype=np.uint16)
    packed = ((rgb[:, :, 0] >> 3) << 11) | ((rgb[:, :, 1] >> 2) << 5) | (rgb[:, :, 2] >> 3)
    return packed.astype("<u2")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for W, H, suffix in ((960, 720, ""), (640, 480, "_640x480")):
        for key in ("continue", "reboot", "poweroff"):
            raw = render(key, W, H).tobytes()
            path = OUT / f"menu_{key}{suffix}.rgb565"
            path.write_bytes(raw)
            print(path, len(raw))


if __name__ == "__main__":
    main()
