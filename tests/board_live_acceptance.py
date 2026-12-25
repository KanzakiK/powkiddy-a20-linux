#!/usr/bin/env python3
"""Reversible live scenarios for a clean A20 candidate card.

This file runs on the board as root.  It changes only runtime state that can
be restored in a finally block and prints one JSON report to stdout.
"""

from __future__ import annotations

import argparse
import ctypes
import datetime as dt
import glob
import json
import pathlib
import re
import subprocess
import sys
import time
import wave


USER_ENV = [
    "HOME=/home/lordos",
    "USER=lordos",
    "LOGNAME=lordos",
    "XDG_RUNTIME_DIR=/run/user/1000",
    "DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus",
    "XDG_CONFIG_HOME=/home/lordos/.config",
    "XDG_CACHE_HOME=/home/lordos/.cache",
    "XDG_DATA_HOME=/home/lordos/.local/share",
    "PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin",
]

AUDIO_JSON = pathlib.Path("/run/a20/state/audio.json")
HDMI_STATUS = pathlib.Path("/sys/class/drm/card0-HDMI-A-1/status")


def run(
    argv: list[str],
    *,
    timeout: float = 20,
    cwd: str | None = None,
) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            argv,
            cwd=cwd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        output = exc.stdout or ""
        if isinstance(output, bytes):
            output = output.decode("utf-8", "replace")
        return subprocess.CompletedProcess(
            argv,
            124,
            output,
        )


def run_root(
    argv: list[str],
    *,
    timeout: float = 20,
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
    result = run(argv, timeout=timeout)
    if check and result.returncode != 0:
        raise RuntimeError(
            f"command failed ({result.returncode}): {' '.join(argv)}\n"
            f"{result.stdout}"
        )
    return result


def run_user(
    argv: list[str],
    *,
    timeout: float = 20,
    extra_env: dict[str, str] | None = None,
    cwd: str | None = None,
) -> subprocess.CompletedProcess[str]:
    env_args = list(USER_ENV)
    for key, value in (extra_env or {}).items():
        env_args.append(f"{key}={value}")
    return run(
        ["runuser", "-u", "lordos", "--", "env", *env_args, *argv],
        timeout=timeout,
        cwd=cwd,
    )


def read_json(path: pathlib.Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def current_state() -> dict:
    result = run_root(["a20-state", "status", "--json"], timeout=8)
    return json.loads(result.stdout)


def wait_state(
    predicate,
    description: str,
    *,
    timeout: float = 90,
    interval: float = 1.0,
) -> dict:
    deadline = time.monotonic() + timeout
    last: dict = {}
    while time.monotonic() < deadline:
        try:
            last = current_state()
            if predicate(last):
                return last
        except (json.JSONDecodeError, RuntimeError):
            pass
        time.sleep(interval)
    raise AssertionError(f"timeout waiting for {description}; last={last}")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def failed_units() -> list[str]:
    result = run_root(
        [
            "systemctl",
            "list-units",
            "--state=failed",
            "--plain",
            "--no-legend",
            "--no-pager",
        ]
    )
    return sorted(
        {
            line.split()[0]
            for line in result.stdout.splitlines()
            if line.strip()
        }
    )


def wait_ui(target: str, timeout: float = 90) -> dict:
    if target == "es":
        return wait_state(
            lambda state: state["ui"]["frontend"] == "es"
            and bool(state["ui"]["cage_active"])
            and bool(state["ui"]["es_ready"])
            and state["ui"]["state"] == "ACTIVE",
            "ES/Cage ready",
            timeout=timeout,
        )
    return wait_state(
        lambda state: state["ui"]["frontend"] == "lordos"
        and bool(state["ui"]["logged_in"])
        and not bool(state["ui"]["cage_active"]),
        "LordOS logged in",
        timeout=timeout,
    )


def scenario_ui() -> dict:
    started = time.monotonic()
    for path in (
        "/home/lordos/Desktop/a20-switch-es.desktop",
        "/home/lordos/.local/share/applications/a20-switch-es.desktop",
        "/opt/a20/es-de/resources/graphics/window_icon_256.png",
    ):
        require(
            pathlib.Path(path).is_file(),
            f"missing A20 ES switch resource: {path}",
        )
    try:
        run_root(["a20-state", "ui-switch", "lordos"], timeout=10)
        lordos = wait_ui("lordos", timeout=90)
        require(
            run_root(["systemctl", "is-active", "lordos.service"], check=False)
            .stdout.strip()
            == "active",
            "lordos.service is not active in LordOS mode",
        )
        lordos_seconds = round(time.monotonic() - started, 2)

        marker = time.monotonic()
        run_root(["a20-state", "ui-switch", "es"], timeout=10)
        es = wait_ui("es", timeout=90)
        es_seconds = round(time.monotonic() - marker, 2)
        require(
            run_root(
                ["systemctl", "is-active", "lordos.service"],
                check=False,
            ).stdout.strip()
            in {"inactive", "failed"},
            "lordos.service stayed active after returning to ES",
        )
        return {
            "lordos_seconds": lordos_seconds,
            "es_seconds": es_seconds,
            "frontend": es["ui"]["frontend"],
            "es_service": es["ui"]["es_service"],
        }
    finally:
        try:
            if current_state()["ui"]["frontend"] != "es":
                run_root(["a20-state", "ui-switch", "es"], timeout=10)
                wait_ui("es", timeout=90)
        except Exception:
            pass


def assert_locale_files(locale: str) -> None:
    zh = locale == "zh-CN"
    require(
        pathlib.Path("/etc/a20-locale.conf")
        .read_text(encoding="utf-8")
        .strip()
        == f"A20_LOCALE={locale}",
        "a20-locale.conf mismatch",
    )
    system_locale = pathlib.Path("/etc/locale.conf").read_text(encoding="utf-8")
    require(
        ("LANGUAGE=zh_CN" if zh else "LANGUAGE=en\n") in system_locale,
        "system LANGUAGE mismatch",
    )
    require(
        ("LC_MESSAGES=zh_CN.UTF-8" if zh else "LC_MESSAGES=en_US.UTF-8")
        in system_locale,
        "system LC_MESSAGES mismatch",
    )
    lordos = read_json(
        pathlib.Path("/home/lordos/.config/lordos/settings.json")
    )
    require(
        lordos.get("language") == ("zh-Hans" if zh else "en"),
        "LordOS settings language mismatch",
    )
    require(
        lordos.get("loginLanguage") == ("zh-Hans" if zh else "en"),
        "LordOS login language mismatch",
    )
    es_settings = pathlib.Path(
        "/home/lordos/ES-DE/settings/es_settings.xml"
    ).read_text(encoding="utf-8")
    for key, value in (
        ("ApplicationLanguage", "zh_CN" if zh else "en_US"),
        ("ThemeLanguage", "zh_CN" if zh else "en_US"),
        ("ScraperLanguage", "zh" if zh else "en"),
    ):
        require(
            re.search(
                rf'<string name="{key}" value="{re.escape(value)}"',
                es_settings,
            )
            is not None,
            f"ES-DE {key} mismatch",
        )
    es_systems = pathlib.Path(
        "/home/lordos/ES-DE/custom_systems/es_systems.xml"
    ).read_text(encoding="utf-8")
    expected_systems = (
        {
            "cps1": "CPS1 街机",
            "cps2": "CPS2 街机",
            "mame": "MAME 街机",
            "a20-switch": "A20 系统",
        }
        if zh
        else {
            "cps1": "CPS1 Arcade",
            "cps2": "CPS2 Arcade",
            "mame": "MAME Arcade",
            "a20-switch": "A20 System",
        }
    )
    for system, fullname in expected_systems.items():
        require(
            re.search(
                rf"<name>{re.escape(system)}</name>\s*"
                rf"<fullname>{re.escape(fullname)}</fullname>",
                es_systems,
            )
            is not None,
            f"ES-DE system fullname mismatch: {system}",
        )
    retroarch = pathlib.Path("/etc/a20-retroarch.cfg").read_text(
        encoding="utf-8"
    )
    require(
        f'user_language = "{"12" if zh else "0"}"' in retroarch,
        "RetroArch user_language mismatch",
    )
    wiliwili = read_json(
        pathlib.Path("/home/lordos/.config/wiliwili/wiliwili_config.json")
    )
    require(
        wiliwili.get("setting", {}).get("app_lang")
        == ("zh-Hans" if zh else "en-US"),
        "Wiliwili app_lang mismatch",
    )


def wait_locale(locale: str, timeout: float = 100) -> dict:
    state = wait_state(
        lambda s: s.get("locale") == locale
        and s["ui"]["frontend"] == "es"
        and bool(s["ui"]["es_ready"]),
        f"locale {locale} applied with ES ready",
        timeout=timeout,
    )
    assert_locale_files(locale)
    return state


def scenario_locale() -> dict:
    initial = current_state().get("locale") or "zh-CN"
    other = "en-US" if initial == "zh-CN" else "zh-CN"
    try:
        run_root(["a20-state", "ui-switch", "es"], timeout=10, check=False)
        wait_ui("es", timeout=90)
        started = time.monotonic()
        result = run_user(["/usr/local/bin/a20-locale-switch"], timeout=10)
        require(
            result.returncode == 0,
            f"locale switch wrapper failed: {result.stdout}",
        )
        wait_locale(other)
        other_seconds = round(time.monotonic() - started, 2)

        marker = time.monotonic()
        result = run_user(["/usr/local/bin/a20-locale-switch"], timeout=10)
        require(
            result.returncode == 0,
            f"locale restore wrapper failed: {result.stdout}",
        )
        wait_locale(initial)
        restore_seconds = round(time.monotonic() - marker, 2)
        return {
            "tested": [initial, other, initial],
            "switch_seconds": other_seconds,
            "restore_seconds": restore_seconds,
        }
    finally:
        try:
            run_root(["a20-state", "locale", initial], timeout=10)
            wait_locale(initial)
        except Exception:
            pass


def scenario_power() -> dict:
    initial = current_state()["power"]
    restore_screen = initial.get("screen_power", "on")
    try:
        run_root(["a20-state", "screen", "off"], timeout=10)
        wait_state(
            lambda state: state["power"]["screen_power"] == "off",
            "screen off",
            timeout=15,
        )
        run_root(["a20-state", "screen", "on"], timeout=10)
        wait_state(
            lambda state: state["power"]["screen_power"] == "on",
            "screen on",
            timeout=15,
        )

        run_root(["a20-state", "power-menu", "open"], timeout=15)
        opened = wait_state(
            lambda state: bool(state["power"]["menu"]["open"])
            and bool(state["power"]["overlay"]["active"]),
            "power menu overlay",
            timeout=15,
        )
        run_root(["a20-state", "menu", "next"], timeout=10)
        wait_state(
            lambda state: state["power"]["menu"]["selected"] == "reboot",
            "power menu next",
            timeout=10,
        )
        run_root(["a20-state", "menu", "previous"], timeout=10)
        wait_state(
            lambda state: state["power"]["menu"]["selected"] == "continue",
            "power menu previous",
            timeout=10,
        )
        run_root(["a20-state", "menu", "cancel"], timeout=10)
        wait_state(
            lambda state: not bool(state["power"]["menu"]["open"])
            and not bool(state["power"]["overlay"]["active"]),
            "power menu close",
            timeout=10,
        )
        return {
            "screen_toggle": True,
            "overlay_host": opened["power"]["overlay"].get("host"),
            "menu_navigation": ["continue", "reboot", "continue", "closed"],
        }
    finally:
        try:
            run_root(["a20-state", "power-menu", "close"], timeout=10)
            run_root(["a20-state", "screen", restore_screen], timeout=10)
        except Exception:
            pass


def play_silence(target: str) -> int:
    wav = pathlib.Path("/tmp/a20-live-silence.wav")
    with wave.open(str(wav), "wb") as handle:
        handle.setnchannels(2)
        handle.setsampwidth(2)
        handle.setframerate(48000)
        handle.writeframes(b"\0\0\0\0" * 7200)
    wav.chmod(0o644)
    result = run_user(
        [
            "pw-play",
            f"--target={target}",
            str(wav),
        ],
        timeout=8,
        extra_env={"PIPEWIRE_RUNTIME_DIR": "/run/user/1000"},
    )
    return result.returncode


def scenario_audio() -> dict:
    audio = read_json(AUDIO_JSON)
    require(audio.get("pending") is False, "audio route still pending")
    require(audio.get("last_error") == "", f"audio error: {audio.get('last_error')}")
    target = str(audio.get("pipewire_sink"))
    require(bool(target), "audio state has no PipeWire sink")
    require(play_silence(target) == 0, f"PipeWire playback failed for {target}")

    route = str(audio.get("route"))
    volume = int(audio["volumes"][route]["value"])
    muted = bool(audio["volumes"][route]["muted"])
    probe_value = 190 if volume != 190 else 200
    try:
        result = run_root(
            [
                "a20-state",
                "audio-volume",
                route,
                str(probe_value),
                "mute" if muted else "unmute",
            ],
            timeout=10,
        )
        require(result.returncode == 0, result.stdout)
        wait_state(
            lambda state: True,
            "post-volume state",
            timeout=5,
        )
        updated = read_json(AUDIO_JSON)
        require(
            int(updated["volumes"][route]["value"]) == probe_value,
            "audio volume update did not reach runtime state",
        )
        require(updated.get("last_error") == "", "audio volume produced an error")
    finally:
        run_root(
            [
                "a20-state",
                "audio-volume",
                route,
                str(volume),
                "mute" if muted else "unmute",
            ],
            timeout=10,
            check=False,
        )
    return {
        "route": route,
        "sink": target,
        "silent_playback_rc": 0,
        "volume_probe": [volume, probe_value, volume],
    }


def wait_route(
    route: str,
    managed: str,
    audio_route: str,
    sink: str,
    *,
    timeout: float = 90,
) -> dict:
    state = wait_state(
        lambda s: s["video"]["route"] == route
        and s["video"]["managed_route"] == managed
        and bool(s["video"]["desktop_ready"])
        and s["audio"]["route"] == audio_route
        and str(s["audio"].get("pipewire_sink")) == sink
        and not bool(s["audio"]["pending"])
        and s["ui"]["frontend"] == "es"
        and bool(s["ui"]["es_ready"]),
        f"{route}/{audio_route} ready",
        timeout=timeout,
    )
    return state


def scenario_display() -> dict:
    if not HDMI_STATUS.exists():
        raise AssertionError("HDMI connector status node missing")
    original = HDMI_STATUS.read_text(encoding="utf-8").strip()
    if original != "connected":
        return {
            "mode": "dsi-only",
            "hdmi_status": original,
            "note": "HDMI was not connected; live hotplug switch skipped",
        }
    try:
        run_root(["a20-state", "ui-switch", "es"], timeout=10, check=False)
        wait_route("docked", "hdmi", "hdmi", "a20-hdmi-dmix", timeout=90)
        require(
            play_silence("a20-hdmi-dmix") == 0,
            "HDMI sink playback failed",
        )

        started = time.monotonic()
        HDMI_STATUS.write_text("off\n", encoding="ascii")
        dsi_state = wait_route(
            "handheld",
            "dsi",
            "speaker",
            "a20-analog-dmix",
            timeout=90,
        )
        to_dsi_seconds = round(time.monotonic() - started, 2)
        require(
            "enabled"
            == pathlib.Path("/sys/class/drm/card0-DSI-1/enabled")
            .read_text(encoding="ascii")
            .strip(),
            "DSI connector was not enabled in handheld mode",
        )
        require(
            play_silence("a20-analog-dmix") == 0,
            "analog sink playback failed",
        )

        marker = time.monotonic()
        HDMI_STATUS.write_text("detect\n", encoding="ascii")
        hdmi_state = wait_route(
            "docked",
            "hdmi",
            "hdmi",
            "a20-hdmi-dmix",
            timeout=90,
        )
        to_hdmi_seconds = round(time.monotonic() - marker, 2)
        require(
            "enabled"
            == HDMI_STATUS.read_text(encoding="ascii").strip()
            or "enabled"
            == pathlib.Path("/sys/class/drm/card0-HDMI-A-1/enabled")
            .read_text(encoding="ascii")
            .strip(),
            "HDMI connector was not enabled after detect",
        )
        return {
            "mode": "hdmi-hotplug-roundtrip",
            "to_dsi_seconds": to_dsi_seconds,
            "to_hdmi_seconds": to_hdmi_seconds,
            "dsi_ui_ready": dsi_state["ui"]["es_ready"],
            "hdmi_ui_ready": hdmi_state["ui"]["es_ready"],
        }
    finally:
        try:
            HDMI_STATUS.write_text("detect\n", encoding="ascii")
        except OSError:
            pass


class RetroSystemInfo(ctypes.Structure):
    _fields_ = [
        ("library_name", ctypes.c_char_p),
        ("library_version", ctypes.c_char_p),
        ("valid_extensions", ctypes.c_char_p),
        ("need_fullpath", ctypes.c_bool),
        ("block_extract", ctypes.c_bool),
    ]


EXPECTED_CORES = {
    "fbneo_libretro.so",
    "flycast_libretro.so",
    "gambatte_libretro.so",
    "genesis_plus_gx_libretro.so",
    "mednafen_pce_fast_libretro.so",
    "mednafen_wswan_libretro.so",
    "mgba_libretro.so",
    "mupen64plus_next_libretro.so",
    "nestopia_libretro.so",
    "parallel_n64_libretro.so",
    "pcsx_rearmed_libretro.so",
    "ppsspp_libretro.so",
    "snes9x_libretro.so",
}


def load_cores() -> list[dict[str, object]]:
    loaded: list[dict[str, object]] = []
    for path in sorted(glob.glob("/opt/a20/emulation/cores/*.so")):
        lib = ctypes.CDLL(path)
        lib.retro_api_version.restype = ctypes.c_uint
        lib.retro_get_system_info.argtypes = [ctypes.POINTER(RetroSystemInfo)]
        info = RetroSystemInfo()
        api = lib.retro_api_version()
        lib.retro_get_system_info(ctypes.byref(info))
        name = (info.library_name or b"").decode("utf-8", "replace")
        require(api == 1, f"bad libretro API for {path}: {api}")
        require(bool(name), f"empty libretro name for {path}")
        loaded.append({"core": pathlib.Path(path).name, "name": name})
    names = {str(item["core"]) for item in loaded}
    require(
        EXPECTED_CORES <= names,
        f"missing packaged cores: {sorted(EXPECTED_CORES - names)}",
    )
    return loaded


def ensure_es_ready() -> None:
    wait_ui("es", timeout=20)
    state = current_state()
    require(state["ui"]["frontend"] == "es", "frontend left ES")
    require(bool(state["ui"]["es_ready"]), "ES ready marker cleared")


def smoke_window(
    label: str,
    argv: list[str],
    pattern: str,
    *,
    cwd: str,
    extra_env: dict[str, str] | None = None,
) -> None:
    result = run_user(
        ["timeout", "8", *argv],
        timeout=12,
        cwd=cwd,
        extra_env=extra_env,
    )
    require(
        result.returncode in (0, 124),
        f"{label} exited before timeout rc={result.returncode}: {result.stdout}",
    )
    require(
        re.search(pattern, result.stdout, re.MULTILINE | re.IGNORECASE)
        is not None,
        f"{label} missing expected startup output: {result.stdout}",
    )
    time.sleep(1)
    ensure_es_ready()


def scenario_apps() -> dict:
    ensure_es_ready()
    cores = load_cores()
    wayland = {
        "WAYLAND_DISPLAY": "wayland-0",
        "SDL_VIDEO_DRIVER": "wayland",
    }
    smoke_window(
        "Wiliwili",
        ["/opt/wiliwili-sdl2/wiliwili"],
        r"createWindow done|GL Renderer|GL Version",
        cwd="/opt/wiliwili-sdl2",
        extra_env={**wayland, "LORD_GPU": "1"},
    )
    smoke_window(
        "Flycast",
        ["/usr/local/bin/a20-flycast"],
        r"SDL detected|Monitor refresh|RENDERER",
        cwd="/opt/a20/emulation/standalone/flycast",
        extra_env=wayland,
    )
    smoke_window(
        "PPSSPP",
        ["/usr/local/bin/a20-ppsspp"],
        r"SDL version|Eligible device|Longest display",
        cwd="/opt/a20/emulation/standalone/ppsspp",
        extra_env=wayland,
    )

    rom = pathlib.Path("/roms/games/download/GBA")
    roms = sorted(rom.glob("*.zip"))
    if not roms:
        return {
            "cores_loaded": len(cores),
            "window_smokes": ["Wiliwili", "Flycast", "PPSSPP"],
            "retroarch_content": "skipped: no GBA test archive",
        }
    log = pathlib.Path("/home/lordos/.config/retroarch/logs/retroarch.log")
    result = run_user(
        [
            "timeout",
            "7",
            "/usr/local/bin/a20-retroarch",
            "-L",
            "/opt/a20/emulation/cores/mgba_libretro.so",
            str(roms[0]),
        ],
        timeout=12,
        extra_env={**wayland, "SDL_RENDER_DRIVER": "opengles2"},
    )
    require(
        result.returncode in (0, 124),
        f"RetroArch exited early rc={result.returncode}: {result.stdout}",
    )
    log_text = log.read_text(encoding="utf-8", errors="replace")
    tail = "\n".join(log_text.splitlines()[-300:])
    require(
        re.search(r"GBA DMA|Saving runtime log file: .*mGBA/", tail)
        is not None
        and re.search(r"mGBA", tail, re.IGNORECASE) is not None,
        f"RetroArch did not load mGBA content: {tail[-1200:]}",
    )
    time.sleep(1)
    ensure_es_ready()
    return {
        "cores_loaded": len(cores),
        "window_smokes": ["Wiliwili", "Flycast", "PPSSPP"],
        "retroarch_content": "mGBA/GBA loaded",
    }


SCENARIOS = {
    "ui": scenario_ui,
    "locale": scenario_locale,
    "power": scenario_power,
    "display": scenario_display,
    "audio": scenario_audio,
    "apps": scenario_apps,
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--suites",
        default="ui,locale,power,display,audio,apps",
    )
    args = parser.parse_args()
    suites = [item.strip() for item in args.suites.split(",") if item.strip()]
    unknown = sorted(set(suites) - set(SCENARIOS))
    if unknown:
        print(f"unknown suites: {unknown}", file=sys.stderr)
        return 2
    if __import__("os").geteuid() != 0:
        print("board_live_acceptance.py must run as root", file=sys.stderr)
        return 2

    report: dict[str, object] = {
        "schema": 1,
        "started_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "boot_id": pathlib.Path("/proc/sys/kernel/random/boot_id")
        .read_text(encoding="ascii")
        .strip(),
        "suites_requested": suites,
        "results": [],
    }
    results: list[dict[str, object]] = []
    before_failed = failed_units()
    results.append(
        {
            "name": "baseline.failed_units",
            "status": "pass" if not before_failed else "fail",
            "detail": {"failed_units": before_failed},
        }
    )
    for name in suites:
        started = time.monotonic()
        try:
            detail = SCENARIOS[name]()
            results.append(
                {
                    "name": name,
                    "status": "pass",
                    "seconds": round(time.monotonic() - started, 2),
                    "detail": detail,
                }
            )
        except Exception as exc:
            results.append(
                {
                    "name": name,
                    "status": "fail",
                    "seconds": round(time.monotonic() - started, 2),
                    "error": str(exc),
                }
            )
        after_failed = failed_units()
        results.append(
            {
                "name": f"{name}.post_failed_units",
                "status": "pass" if not after_failed else "fail",
                "detail": {"failed_units": after_failed},
            }
        )
    after_failed = failed_units()
    results.append(
        {
            "name": "final.failed_units",
            "status": "pass" if not after_failed else "fail",
            "detail": {"failed_units": after_failed},
        }
    )
    report["results"] = results
    report["status"] = (
        "pass"
        if all(item["status"] == "pass" for item in results)
        else "fail"
    )
    report["finished_at"] = dt.datetime.now(dt.timezone.utc).isoformat()
    print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
    return 0 if report["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
