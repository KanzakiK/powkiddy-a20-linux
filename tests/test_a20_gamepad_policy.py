#!/usr/bin/env python3
"""Offline checks for A20 virtual mouse and power-key context policies."""

from __future__ import annotations

import importlib.util
import pathlib
import unittest


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
MODULE = REPO_ROOT / "platform/input/a20_gamepad_policy.py"


def load_module():
    spec = importlib.util.spec_from_file_location("a20_gamepad_policy", MODULE)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def context():
    return (
        {
            "state": "ACTIVE",
            "frontend": "lordos",
            "logged_in": True,
            "greeter_running": False,
        },
        {
            "power": "on",
            "desktop_ready": True,
            "managed_route": "dsi",
        },
        {"screen_power": "on", "menu": {"open": False}},
    )


class GamepadPolicyTests(unittest.TestCase):
    def test_desktop_allows_mouse_and_toast(self) -> None:
        module = load_module()
        ui, video, power = context()
        self.assertTrue(module.mouse_context_allowed(ui, video, power))
        self.assertTrue(module.toast_context_allowed(ui, video, power))
        self.assertEqual(module.power_short_action(ui, video, power), "forward")

    def test_lock_screen_allows_mouse_but_not_desktop_toast(self) -> None:
        module = load_module()
        ui, video, power = context()
        ui["logged_in"] = False
        ui["greeter_running"] = True
        video["desktop_ready"] = False
        self.assertTrue(module.mouse_context_allowed(ui, video, power))
        self.assertFalse(module.toast_context_allowed(ui, video, power))

    def test_supervisor_sleep_blocks_mouse(self) -> None:
        module = load_module()
        ui, video, power = context()
        power["screen_power"] = "off"
        self.assertFalse(module.mouse_context_allowed(ui, video, power))
        self.assertEqual(module.power_short_action(ui, video, power), "forward")

    def test_lordos_internal_sleep_wakes_through_pointer_before_power(self) -> None:
        module = load_module()
        ui, video, power = context()
        video["power"] = "off"
        video["desktop_ready"] = False
        self.assertTrue(module.lordos_internal_sleep(ui, video, power))
        self.assertFalse(module.mouse_context_allowed(ui, video, power))
        self.assertEqual(
            module.power_short_action(ui, video, power),
            "wake_lordos",
        )
        self.assertEqual(
            module.power_long_action(ui, video, power),
            "wake_lordos_then_menu",
        )

    def test_es_frontend_keeps_supervisor_power_path(self) -> None:
        module = load_module()
        ui, video, power = context()
        ui["frontend"] = "es"
        video["power"] = "off"
        self.assertFalse(module.mouse_context_allowed(ui, video, power))
        self.assertEqual(module.power_short_action(ui, video, power), "forward")


if __name__ == "__main__":
    unittest.main()
