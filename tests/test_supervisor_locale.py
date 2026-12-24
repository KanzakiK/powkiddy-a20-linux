#!/usr/bin/env python3
"""POSIX tests for the A20 runtime language-switch protocol."""

from __future__ import annotations

import importlib.util
from importlib.machinery import SourceFileLoader
import os
import pathlib
import socket
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
SUPERVISOR = REPO_ROOT / "platform/supervisor/a20-stated"
SWITCHER = REPO_ROOT / "platform/wrappers/a20-locale-switch"


def load_supervisor():
    loader = SourceFileLoader("a20_stated_test", str(SUPERVISOR))
    spec = importlib.util.spec_from_loader("a20_stated_test", loader)
    assert spec
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


@unittest.skipUnless(os.name == "posix", "requires POSIX fcntl and AF_UNIX")
class SupervisorLocaleTests(unittest.TestCase):
    def make_dummy(self, module):
        events: list[str] = []

        class Dummy:
            ui_transition_active = False
            video_transition_active = False
            menu_open = False
            ui_state = "ACTIVE"
            ui_retry_after = 1.0
            ui_last_error = "old"
            ui_failures = 2

            def es_game_running(self):
                return False

            def current_frontend(self):
                return "lordos"

            def stop_all_frontends(self):
                events.append("stop")
                return True, ""

            def write_states(self):
                events.append("write")

            def set_locale(self, target, source):
                if target not in ("zh-CN", "en-US"):
                    return False, "unsupported locale"
                events.append(f"{source}:{target}")
                return True, ""

        return Dummy(), events

    def test_switch_stops_frontend_then_applies_managed_profile(self) -> None:
        module = load_supervisor()
        dummy, events = self.make_dummy(module)

        def fake_run(argv, timeout=20):
            events.append(" ".join(argv))
            return 0, "locale=en-US"

        with (
            mock.patch.object(module, "read_locale_code", return_value="zh-CN"),
            mock.patch.object(module, "pids_with_executable", return_value=[]),
            mock.patch.object(module, "run_command", fake_run),
            mock.patch.object(module, "log", lambda _message: None),
        ):
            ok, err = module.A20Stated.set_locale(
                dummy,
                "en-US",
                "test",
            )
        self.assertTrue(ok, err)
        self.assertEqual(events[0], "stop")
        self.assertEqual(
            events[1],
            "/usr/local/sbin/a20-locale set en-US",
        )
        self.assertEqual(dummy.ui_state, "STARTING")
        self.assertEqual(dummy.ui_last_error, "")
        self.assertEqual(dummy.ui_failures, 0)
        self.assertIn("write", events)

    def test_switch_is_refused_while_game_runs(self) -> None:
        module = load_supervisor()
        dummy, events = self.make_dummy(module)
        with (
            mock.patch.object(module, "read_locale_code", return_value="zh-CN"),
            mock.patch.object(
                module,
                "pids_with_executable",
                return_value=[1234],
            ),
        ):
            ok, err = module.A20Stated.set_locale(dummy, "en-US", "test")
        self.assertFalse(ok)
        self.assertIn("game is running", err)
        self.assertEqual(events, [])

    def test_same_locale_is_a_noop(self) -> None:
        module = load_supervisor()
        dummy, events = self.make_dummy(module)
        with (
            mock.patch.object(module, "read_locale_code", return_value="zh-CN"),
            mock.patch.object(module, "pids_with_executable", return_value=[]),
            mock.patch.object(module, "log", lambda _message: None),
        ):
            ok, err = module.A20Stated.set_locale(dummy, "zh-CN", "test")
        self.assertTrue(ok, err)
        self.assertEqual(events, [])

    def test_ui_socket_accepts_only_supported_locale_codes(self) -> None:
        module = load_supervisor()
        dummy, events = self.make_dummy(module)
        response = module.A20Stated.execute_ui(
            dummy,
            "LOCALE en-US\n",
        )
        self.assertEqual(response, "OK\n")
        self.assertEqual(events, ["ui.sock:en-US"])
        self.assertTrue(
            module.A20Stated.execute_ui(dummy, "LOCALE fr-FR\n").startswith(
                "ERR "
            )
        )

    def test_start_lordos_sets_on_demand_marker_before_start(self) -> None:
        module = load_supervisor()
        with tempfile.TemporaryDirectory() as tmp:
            marker = pathlib.Path(tmp) / "run/allow-lordos"
            seen: list[tuple[list[str], bool]] = []

            def fake_run(argv, timeout=20):
                seen.append((list(argv), marker.exists()))
                return 0, ""

            class Dummy:
                @staticmethod
                def wait_service_state(_want):
                    return True

            with (
                mock.patch.object(
                    module, "LORDOS_ALLOW_MARKER", str(marker)
                ),
                mock.patch.object(module, "run_command", fake_run),
            ):
                ok, err = module.A20Stated.start_lordos(Dummy())
            self.assertTrue(ok, err)
            self.assertTrue(marker.exists())
            self.assertTrue(
                any(
                    argv[:2] == ["systemctl", "start"] and existed
                    for argv, existed in seen
                )
            )

    def test_start_lordos_failure_clears_on_demand_marker(self) -> None:
        module = load_supervisor()
        with tempfile.TemporaryDirectory() as tmp:
            marker = pathlib.Path(tmp) / "run/allow-lordos"
            with (
                mock.patch.object(
                    module, "LORDOS_ALLOW_MARKER", str(marker)
                ),
                mock.patch.object(
                    module, "run_command", return_value=(1, "start failed")
                ),
                mock.patch.object(
                    module.A20Stated,
                    "wait_service_state",
                    return_value=False,
                ),
            ):
                ok, err = module.A20Stated.start_lordos(object())
            self.assertFalse(ok)
            self.assertIn("start failed", err)
            self.assertFalse(marker.exists())

    def test_stop_lordos_clears_on_demand_marker(self) -> None:
        module = load_supervisor()
        with tempfile.TemporaryDirectory() as tmp:
            marker = pathlib.Path(tmp) / "run/allow-lordos"
            marker.parent.mkdir(parents=True)
            marker.write_text("1\n", encoding="ascii")

            class Dummy:
                @staticmethod
                def user_compositor_pids():
                    return []

            with (
                mock.patch.object(
                    module, "LORDOS_ALLOW_MARKER", str(marker)
                ),
                mock.patch.object(module, "service_active", return_value=False),
            ):
                ok, err = module.A20Stated.stop_lordos_completely(Dummy())
            self.assertTrue(ok, err)
            self.assertFalse(marker.exists())


@unittest.skipUnless(os.name == "posix", "requires POSIX AF_UNIX")
class LocaleSwitcherWrapperTests(unittest.TestCase):
    def test_wrapper_toggles_through_ui_socket(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            state = root / "locale.conf"
            state.write_text("A20_LOCALE=zh-CN\n", encoding="ascii")
            socket_path = root / "ui.sock"
            received: list[str] = []
            ready = threading.Event()

            def serve() -> None:
                server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                server.bind(str(socket_path))
                server.listen(1)
                ready.set()
                try:
                    conn, _ = server.accept()
                    with conn:
                        received.append(conn.recv(128).decode("ascii"))
                        conn.sendall(b"OK\n")
                finally:
                    server.close()

            thread = threading.Thread(target=serve)
            thread.start()
            self.assertTrue(ready.wait(timeout=5))
            env = dict(os.environ)
            env["A20_LOCALE_STATE"] = str(state)
            env["A20_UI_SOCKET"] = str(socket_path)
            result = subprocess.run(
                [sys.executable, str(SWITCHER)],
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                check=False,
            )
            thread.join(timeout=5)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(received, ["LOCALE en-US\n"])


if __name__ == "__main__":
    unittest.main()
