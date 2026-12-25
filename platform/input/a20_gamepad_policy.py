#!/usr/bin/env python3
"""Pure runtime-context decisions for the A20 gamepad daemon."""

from __future__ import annotations

from typing import Any


def _dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _screen_on_in_supervisor(power: Any) -> bool:
    document = _dict(power)
    return document.get("screen_power", "on") != "off"


def _menu_closed(power: Any) -> bool:
    menu = _dict(_dict(power).get("menu"))
    return not bool(menu.get("open"))


def mouse_context_allowed(ui: Any, video: Any, power: Any) -> bool:
    """Allow virtual mouse on desktop and LordOS lock/login screens."""

    ui_doc = _dict(ui)
    video_doc = _dict(video)
    return (
        _screen_on_in_supervisor(power)
        and _menu_closed(power)
        and ui_doc.get("state") == "ACTIVE"
        and ui_doc.get("frontend") == "lordos"
        and video_doc.get("power") == "on"
    )


def toast_context_allowed(ui: Any, video: Any, power: Any) -> bool:
    """Only show desktop toasts after LordOS has logged in."""

    ui_doc = _dict(ui)
    video_doc = _dict(video)
    return (
        mouse_context_allowed(ui_doc, video_doc, power)
        and bool(ui_doc.get("logged_in"))
        and not bool(ui_doc.get("greeter_running"))
        and bool(video_doc.get("desktop_ready"))
    )


def lordos_internal_sleep(ui: Any, video: Any, power: Any) -> bool:
    """True when LordOS itself blanked the display behind the supervisor."""

    ui_doc = _dict(ui)
    video_doc = _dict(video)
    return (
        _screen_on_in_supervisor(power)
        and _menu_closed(power)
        and ui_doc.get("state") == "ACTIVE"
        and ui_doc.get("frontend") == "lordos"
        and video_doc.get("managed_route") in ("dsi", "hdmi")
        and video_doc.get("power") == "off"
    )


def power_short_action(ui: Any, video: Any, power: Any) -> str:
    if lordos_internal_sleep(ui, video, power):
        return "wake_lordos"
    return "forward"


def power_long_action(ui: Any, video: Any, power: Any) -> str:
    if lordos_internal_sleep(ui, video, power):
        return "wake_lordos_then_menu"
    return "menu"
