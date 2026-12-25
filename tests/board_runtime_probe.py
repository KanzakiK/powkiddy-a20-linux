#!/usr/bin/env python3
"""Read-only runtime contract probe executed on an A20 board."""

from __future__ import annotations

import hashlib
import json
import os
import pathlib
import re
import shutil
import stat
import subprocess
import sys
import xml.etree.ElementTree as ET

ES_PATH = "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"

CONFIG_KEYS = (
    "assets_directory",
    "audio_driver",
    "config_save_on_exit",
    "core_info_cache_enable",
    "fps_show",
    "input_menu_toggle",
    "input_menu_toggle_btn",
    "input_menu_toggle_gamepad_combo",
    "joypad_autoconfig_dir",
    "log_dir",
    "log_to_file",
    "menu_driver",
    "rgui_browser_directory",
    "rgui_extended_ascii",
    "rgui_menu_color_theme",
    "user_language",
    "video_driver",
    "video_font_path",
)

LINK_ROOTS = (
    "/usr/local",
    "/etc/systemd/system",
    "/etc/a20-retroarch",
    "/opt/a20",
    "/home/lordos/.config/retroarch",
)

FILE_PATHS = (
    "/usr/bin/retroarch",
    "/usr/local/bin/retroarch",
    "/usr/local/bin/a20-retroarch",
    "/opt/a20/retroarch-gles3/bin/retroarch",
    "/etc/a20-retroarch.cfg",
    "/etc/a20-retroarch-sw-gl.cfg",
    "/etc/a20-retroarch-hw-gl.cfg",
    "/etc/a20-retroarch-audio-pipewire.cfg",
    "/etc/a20-retroarch-audio-analog.cfg",
    "/etc/a20-retroarch-audio-hdmi.cfg",
    "/home/lordos/.config/retroarch/retroarch.cfg",
    "/home/lordos/.config/retroarch/autoconfig/Microsoft X-Box 360 pad.cfg",
    "/etc/a20-retroarch/autoconfig/Microsoft X-Box 360 pad.cfg",
    "/home/lordos",
    "/home/lordos/.config",
    "/home/lordos/ES-DE",
    "/etc/a20-locale.conf",
    "/etc/locale.conf",
    "/etc/default/locale",
    "/home/lordos/.config/lordos/settings.json",
    "/home/lordos/Desktop/a20-switch-es.desktop",
    "/home/lordos/.local/share/applications/a20-switch-es.desktop",
    "/opt/a20/es-de/resources/graphics/window_icon_256.png",
    "/home/lordos/.config/wiliwili/wiliwili_config.json",
    "/usr/share/libretro/assets",
    "/usr/share/libretro/assets/rgui",
    "/usr/share/libretro/assets/rgui/font/bitmap10x10_chn.bin",
    "/usr/share/libretro/assets/rgui/font/bitmap10x10_eng.bin",
    "/usr/share/libretro/assets/xmb",
    "/usr/share/libretro/assets/ozone",
    "/home/lordos/ES-DE/custom_systems/es_systems.xml",
    "/home/lordos/ES-DE/settings/es_settings.xml",
    "/opt/a20/es-de/resources/systems/linux/es_find_rules.xml",
    "/usr/local/sbin/a20-locale",
    "/usr/local/bin/a20-locale-switch",
)

COMMANDS = (
    "retroarch",
    "a20-retroarch",
    "a20-state",
    "a20-stated",
    "es-de",
    "cage",
    "wiliwili",
    "retroarch",
    "a20-locale",
    "a20-locale-switch",
)

DEVELOPMENT_RESIDUE_PATHS = (
    "/root/.bash_history",
    "/root/codecs",
    "/root/dtbwork",
    "/root/k618src",
    "/home/lordos/.bash_history",
    "/tmp/a20-build",
    "/var/backups/a20",
)

SYSTEMD_UNITS = (
    "a20-stated.service",
    "a20-cage.service",
    "a20-es-de.service",
    "a20-gamepad.service",
    "a20-uinput.service",
    "a20-keytest.service",
    "a20-battery.service",
    "a20-wifi-rebind.service",
    "a20-cpufreq-schedutil.service",
    "a20-cpufreq-axp209.service",
    "a20-zram.service",
    "lordos.service",
    "user@1000.service",
    "NetworkManager.service",
    "bluetooth.service",
    "chrony-wait.service",
    "swapfile.swap",
)

USER_SYSTEMD_UNITS = (
    "pipewire.service",
    "pipewire-pulse.service",
    "wireplumber.service",
    "filter-chain.service",
)

ALLOWED_ENV = (
    "DBUS_SESSION_BUS_ADDRESS",
    "DISPLAY",
    "HOME",
    "LANG",
    "LC_ALL",
    "LOGNAME",
    "PATH",
    "SDL_AUDIODRIVER",
    "SDL_RENDER_DRIVER",
    "SDL_VIDEODRIVER",
    "USER",
    "WAYLAND_DISPLAY",
    "XDG_CACHE_HOME",
    "XDG_CONFIG_HOME",
    "XDG_DATA_DIRS",
    "XDG_DATA_HOME",
    "XDG_RUNTIME_DIR",
)

PACKAGES = (
    "retroarch",
    "retroarch-assets",
    "fonts-noto-cjk",
    "libsdl2-2.0-0",
)


def run(argv: list[str]) -> str:
    result = subprocess.run(
        argv,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    return result.stdout.rstrip()


def sha256_file(path: pathlib.Path) -> str | None:
    try:
        size = path.stat().st_size
    except OSError:
        return None
    if size > 8 * 1024 * 1024:
        return None
    digest = hashlib.sha256()
    try:
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
    except OSError:
        return None
    return digest.hexdigest()


def file_info(raw_path: str) -> dict[str, object]:
    path = pathlib.Path(raw_path)
    try:
        info = path.lstat()
    except OSError:
        return {"path": raw_path, "exists": False}

    mode = info.st_mode
    if stat.S_ISLNK(mode):
        kind = "symlink"
    elif stat.S_ISDIR(mode):
        kind = "directory"
    elif stat.S_ISREG(mode):
        kind = "file"
    else:
        kind = "other"

    result: dict[str, object] = {
        "path": raw_path,
        "exists": True,
        "kind": kind,
        "mode": oct(stat.S_IMODE(mode)),
        "uid": info.st_uid,
        "gid": info.st_gid,
        "size": info.st_size,
        "realpath": os.path.realpath(raw_path),
    }
    if kind == "symlink":
        result["symlink_target"] = os.readlink(raw_path)
    elif kind == "file":
        result["sha256"] = sha256_file(path)
    return result


def path_presence(raw_path: str) -> dict[str, object]:
    path = pathlib.Path(raw_path)
    try:
        info = path.lstat()
    except OSError:
        return {"path": raw_path, "exists": False}
    mode = info.st_mode
    if stat.S_ISLNK(mode):
        kind = "symlink"
    elif stat.S_ISDIR(mode):
        kind = "directory"
    elif stat.S_ISREG(mode):
        kind = "file"
    else:
        kind = "other"
    return {
        "path": raw_path,
        "exists": True,
        "kind": kind,
        "size": info.st_size,
    }


def parse_config_text(text: str) -> dict[str, str]:
    values: dict[str, str] = {}
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        if key in CONFIG_KEYS:
            values[key] = value
    return values


def config_layer(raw_path: str) -> dict[str, object]:
    path = pathlib.Path(raw_path)
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return {"path": raw_path, "exists": False, "values": {}}
    return {
        "path": raw_path,
        "exists": True,
        "values": parse_config_text(text),
    }


def merge_layers(
    layers: dict[str, dict[str, object]],
    order: list[str],
) -> dict[str, object]:
    values: dict[str, str] = {}
    sources: dict[str, str] = {}
    for name in order:
        layer_values = layers.get(name, {}).get("values", {})
        if not isinstance(layer_values, dict):
            continue
        for key, value in layer_values.items():
            values[str(key)] = str(value)
            sources[str(key)] = name
    return {"values": values, "sources": sources}


def walk_symlinks(root: str) -> list[dict[str, str]]:
    links: list[dict[str, str]] = []
    if not os.path.isdir(root):
        return links
    for directory, dirnames, filenames in os.walk(root, followlinks=False):
        symlink_dirs = []
        for name in dirnames:
            full = os.path.join(directory, name)
            if os.path.islink(full):
                symlink_dirs.append(name)
        for name in sorted(symlink_dirs + list(filenames)):
            full = os.path.join(directory, name)
            if os.path.islink(full):
                links.append({"path": full, "target": os.readlink(full)})
        dirnames[:] = sorted(
            name for name in dirnames if name not in symlink_dirs
        )
    return sorted(links, key=lambda item: item["path"])


def command_resolution(name: str) -> dict[str, object]:
    resolved = shutil.which(name, path=ES_PATH)
    result: dict[str, object] = {
        "name": name,
        "search_path": ES_PATH,
        "which": resolved,
    }
    if resolved:
        result["file"] = file_info(resolved)
    return result


def selected_processes() -> list[dict[str, object]]:
    lines = run(["ps", "-eo", "pid=,user=,comm=,args="]).splitlines()
    keywords = (
        "a20",
        "lord",
        "cage",
        "es-de",
        "retroarch",
        "wiliwili",
        "flycast",
        "ppsspp",
    )
    processes: list[dict[str, object]] = []
    own_pid = os.getpid()
    for line in lines:
        parts = line.strip().split(None, 3)
        if len(parts) < 4:
            continue
        pid_text, user, comm, args = parts
        try:
            pid = int(pid_text)
        except ValueError:
            continue
        if pid == own_pid:
            continue
        haystack = (comm + " " + args).lower()
        if not any(keyword in haystack for keyword in keywords):
            continue

        entry: dict[str, object] = {
            "pid": pid,
            "user": user,
            "comm": comm,
            "args": args,
            "exe": os.path.realpath(f"/proc/{pid}/exe"),
        }
        env_path = pathlib.Path(f"/proc/{pid}/environ")
        try:
            raw_env = env_path.read_bytes()
        except OSError:
            raw_env = b""
        env: dict[str, str] = {}
        for item in raw_env.split(b"\0"):
            if b"=" not in item:
                continue
            key, value = item.split(b"=", 1)
            key_text = key.decode("utf-8", "replace")
            if key_text in ALLOWED_ENV:
                env[key_text] = value.decode("utf-8", "replace")
        entry["environment"] = env
        processes.append(entry)
    return processes


def parse_es_systems(raw_path: str) -> list[dict[str, object]]:
    path = pathlib.Path(raw_path)
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
        text = re.sub(r"^\s*<\?xml[^>]*\?>\s*", "", text, count=1)
        root = ET.fromstring(f"<document>{text}</document>")
    except (OSError, ET.ParseError):
        return []
    systems: list[dict[str, object]] = []
    for system in root.iter("system"):
        name = system.findtext("name")
        if not name:
            continue
        commands = []
        for command in system.findall("command"):
            text = (command.text or "").strip()
            if "retroarch" in text.lower():
                commands.append(
                    {
                        "label": command.attrib.get("label"),
                        "command": text,
                    }
                )
        systems.append(
            {
                "name": name,
                "fullname": system.findtext("fullname") or name,
                "commands": commands,
            }
        )
    return systems


def parse_es_find_rules(raw_path: str) -> dict[str, object]:
    path = pathlib.Path(raw_path)
    try:
        root = ET.parse(path).getroot()
    except (OSError, ET.ParseError):
        return {"path": raw_path, "exists": path.exists(), "entries": []}
    entries: list[str] = []
    for emulator in root.iter("emulator"):
        if emulator.attrib.get("name") != "RETROARCH":
            continue
        for entry in emulator.iter("entry"):
            if entry.text:
                entries.append(entry.text.strip())
    return {"path": raw_path, "exists": True, "entries": entries}


def parse_key_value_file(raw_path: str) -> dict[str, str]:
    path = pathlib.Path(raw_path)
    result: dict[str, str] = {}
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return result
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        result[key.strip()] = value.strip()
    return result


def parse_selected_xml_settings(
    raw_path: str,
    names: tuple[str, ...],
) -> dict[str, str]:
    path = pathlib.Path(raw_path)
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
        text = re.sub(r"^\s*<\?xml[^>]*\?>\s*", "", text, count=1)
        root = ET.fromstring(f"<document>{text}</document>")
    except (OSError, ET.ParseError):
        return {}
    values: dict[str, str] = {}
    for item in root.iter("string"):
        name = item.attrib.get("name")
        if name in names:
            values[name] = item.attrib.get("value", "")
    return values


def language_values(
    obj: object,
    prefix: str = "",
) -> dict[str, object]:
    found: dict[str, object] = {}
    if isinstance(obj, dict):
        for key, value in obj.items():
            key_text = str(key)
            path = f"{prefix}.{key_text}" if prefix else key_text
            if any(token in key_text.lower() for token in ("lang", "locale")):
                if isinstance(value, (str, int, float, bool)) or value is None:
                    found[path] = value
            if isinstance(value, (dict, list)):
                found.update(language_values(value, path))
    elif isinstance(obj, list):
        for index, value in enumerate(obj):
            if isinstance(value, (dict, list)):
                found.update(language_values(value, f"{prefix}[{index}]"))
    return found


def json_language_values(raw_path: str) -> dict[str, object]:
    path = pathlib.Path(raw_path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return language_values(data)


def systemd_snapshot() -> dict[str, object]:
    unit_state = {}
    for unit in SYSTEMD_UNITS:
        unit_state[unit] = run(
            [
                "systemctl",
                "show",
                unit,
                "--no-pager",
                "-p",
                "Id,LoadState,ActiveState,SubState,UnitFileState,"
                "FragmentPath,ExecStart,Environment,User,Group,After,Wants",
            ]
        )
    return {
        "default_target": run(["systemctl", "get-default"]),
        "enabled": run(
            [
                "systemctl",
                "list-unit-files",
                "--state=enabled",
                "--no-legend",
                "--no-pager",
            ]
        ).splitlines(),
        "masked": run(
            [
                "systemctl",
                "list-unit-files",
                "--state=masked",
                "--no-legend",
                "--no-pager",
            ]
        ).splitlines(),
        "units": unit_state,
    }


def package_versions() -> dict[str, str]:
    versions: dict[str, str] = {}
    for package in PACKAGES:
        output = run(
            [
                "dpkg-query",
                "-W",
                "-f=${Package}\\t${Status}\\t${Version}\\n",
                package,
            ]
        )
        if output:
            versions[package] = output
    return versions


def runtime_state_files() -> dict[str, object]:
    results: dict[str, object] = {}
    state_root = pathlib.Path("/run/a20/state")
    try:
        entries = sorted(state_root.iterdir())
    except OSError:
        return results
    for path in entries:
        if not path.is_file() or path.stat().st_size > 256 * 1024:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        item: dict[str, object] = {
            "path": str(path),
            "size": path.stat().st_size,
            "sha256": sha256_file(path),
        }
        try:
            item["json"] = json.loads(text)
        except json.JSONDecodeError:
            item["text"] = text
        results[str(path)] = item
    return results


def failed_system_units() -> list[str]:
    output = run(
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
            for line in output.splitlines()
            if line.strip()
        }
    )


def user_systemd_snapshot() -> dict[str, object]:
    prefix = [
        "runuser",
        "-u",
        "lordos",
        "--",
        "env",
        "XDG_RUNTIME_DIR=/run/user/1000",
        "DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus",
    ]
    units: dict[str, str] = {}
    for unit in USER_SYSTEMD_UNITS:
        units[unit] = run(
            prefix
            + [
                "systemctl",
                "--user",
                "show",
                unit,
                "--no-pager",
                "-p",
                "Id,LoadState,ActiveState,SubState,UnitFileState",
            ]
        )
    return {
        "units": units,
        "wpctl_status": run(prefix + ["wpctl", "status"]),
    }


def _read_attr(path: pathlib.Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return None


def cpufreq_snapshot() -> dict[str, object]:
    policy = pathlib.Path("/sys/devices/system/cpu/cpufreq/policy0")
    schedutil = pathlib.Path("/sys/devices/system/cpu/cpufreq/schedutil")
    frequencies = _read_attr(policy / "scaling_available_frequencies") or ""
    return {
        "governor": _read_attr(policy / "scaling_governor"),
        "current_khz": _read_attr(policy / "scaling_cur_freq"),
        "max_khz": _read_attr(policy / "scaling_max_freq"),
        "rate_limit_us": _read_attr(schedutil / "rate_limit_us"),
        "available_frequencies": [
            int(item)
            for item in frequencies.split()
            if item.isdigit()
        ],
    }


def display_snapshot() -> dict[str, object]:
    connectors: dict[str, object] = {}
    for path in sorted(pathlib.Path("/sys/class/drm").glob("card0-*")):
        if not path.is_dir():
            continue
        modes = (_read_attr(path / "modes") or "").splitlines()
        connectors[path.name.removeprefix("card0-")] = {
            "status": _read_attr(path / "status"),
            "enabled": _read_attr(path / "enabled"),
            "modes": modes[:8],
        }
    backlights: dict[str, object] = {}
    for path in sorted(pathlib.Path("/sys/class/backlight").glob("*")):
        if not path.is_dir():
            continue
        backlights[path.name] = {
            "brightness": _read_attr(path / "brightness"),
            "max_brightness": _read_attr(path / "max_brightness"),
        }
    cage_environments: list[dict[str, str]] = []
    for proc in pathlib.Path("/proc").iterdir():
        if not proc.name.isdigit():
            continue
        try:
            if (proc / "comm").read_text(encoding="ascii").strip() != "cage-a20":
                continue
            raw = (proc / "environ").read_bytes()
        except OSError:
            continue
        env: dict[str, str] = {}
        for item in raw.split(b"\0"):
            if b"=" not in item:
                continue
            key, value = item.split(b"=", 1)
            key_text = key.decode("utf-8", "replace")
            if key_text in {
                "A20_CAGE_OUTPUT",
                "WLR_DRM_DEVICES",
                "WLR_RENDERER",
                "WLR_SCENE_DISABLE_DIRECT_SCANOUT",
            }:
                env[key_text] = value.decode("utf-8", "replace")
        if env:
            cage_environments.append(env)
    return {
        "connectors": connectors,
        "backlights": backlights,
        "cage_environments": cage_environments,
    }


def network_snapshot() -> dict[str, object]:
    return {
        "wlan0_present": pathlib.Path("/sys/class/net/wlan0").exists(),
        "iw_wlan0": run(["iw", "dev", "wlan0", "info"]),
        "hci0": run(["hciconfig", "hci0"]),
    }


def power_snapshot() -> dict[str, object]:
    supplies: dict[str, object] = {}
    for path in sorted(pathlib.Path("/sys/class/power_supply").glob("*")):
        if not path.is_dir():
            continue
        values: dict[str, str] = {}
        for name in ("type", "status", "capacity", "voltage_now", "current_now"):
            value = _read_attr(path / name)
            if value is not None:
                values[name] = value
        supplies[path.name] = values
    return supplies


def input_snapshot() -> dict[str, object]:
    names: list[str] = []
    try:
        text = pathlib.Path("/proc/bus/input/devices").read_text(
            encoding="utf-8",
            errors="replace",
        )
    except OSError:
        text = ""
    for line in text.splitlines():
        if line.startswith("N: Name="):
            names.append(line.split("=", 1)[1].strip().strip('"'))
    return {
        "names": names,
        "uinput": pathlib.Path("/dev/uinput").exists(),
    }


def main() -> int:
    config_layers = {
        "user": config_layer(
            "/home/lordos/.config/retroarch/retroarch.cfg"
        ),
        "global": config_layer("/etc/a20-retroarch.cfg"),
        "core_sw": config_layer("/etc/a20-retroarch-sw-gl.cfg"),
        "core_hw": config_layer("/etc/a20-retroarch-hw-gl.cfg"),
        "audio_pipewire": config_layer(
            "/etc/a20-retroarch-audio-pipewire.cfg"
        ),
        "audio_analog": config_layer(
            "/etc/a20-retroarch-audio-analog.cfg"
        ),
        "audio_hdmi": config_layer(
            "/etc/a20-retroarch-audio-hdmi.cfg"
        ),
    }

    runtime_dir = pathlib.Path("/run/user/1000")
    if (
        (runtime_dir / "pulse/native").is_socket()
        or (runtime_dir / "pipewire-0").is_socket()
    ):
        audio_layer = "audio_pipewire"
    else:
        audio_state = pathlib.Path("/run/a20/state/audio.json")
        try:
            audio_text = audio_state.read_text(
                encoding="utf-8", errors="replace"
            )
        except OSError:
            audio_text = ""
        audio_layer = (
            "audio_analog"
            if '"target_pcm":"a20_analog"' in audio_text
            else "audio_hdmi"
        )

    layers = dict(config_layers)
    layers["audio_selected"] = config_layers[audio_layer]
    effective_sw = merge_layers(
        layers,
        ["user", "global", "core_sw", "audio_selected"],
    )
    effective_hw = merge_layers(
        layers,
        ["user", "global", "core_hw", "audio_selected"],
    )
    autoconfig_layers = {
        "user": config_layer(
            "/home/lordos/.config/retroarch/autoconfig/"
            "Microsoft X-Box 360 pad.cfg"
        ),
        "system": config_layer(
            "/etc/a20-retroarch/autoconfig/"
            "Microsoft X-Box 360 pad.cfg"
        ),
    }
    configured_autoconfig_dir = effective_sw["values"].get(
        "joypad_autoconfig_dir", ""
    )
    autoconfig_source = (
        "system"
        if configured_autoconfig_dir == "/etc/a20-retroarch/autoconfig"
        else "user"
    )
    effective_autoconfig = merge_layers(
        autoconfig_layers,
        [autoconfig_source],
    )

    report: dict[str, object] = {
        "identity": {
            "hostname": os.uname().nodename,
            "kernel": os.uname().release,
            "machine": os.uname().machine,
            "boot_id": pathlib.Path(
                "/proc/sys/kernel/random/boot_id"
            ).read_text(encoding="utf-8").strip(),
            "model": pathlib.Path(
                "/proc/device-tree/model"
            ).read_text(encoding="utf-8", errors="replace").strip("\0"),
        },
        "mounts": run(
            ["findmnt", "-n", "-o", "TARGET,SOURCE,FSTYPE,LABEL,UUID", "/", "/roms"]
        ).splitlines(),
        "a20_state": run(["a20-state", "status"]),
        "commands": {
            name: command_resolution(name)
            for name in sorted(set(COMMANDS))
        },
        "file_info": {
            path: file_info(path)
            for path in FILE_PATHS
        },
        "symlinks": {
            root: walk_symlinks(root)
            for root in LINK_ROOTS
        },
        "processes": selected_processes(),
        "language": {
            "a20_locale": parse_key_value_file("/etc/a20-locale.conf"),
            "effective_process_locale": run(["locale"]).splitlines(),
            "available_locales": run(["locale", "-a"]).splitlines(),
            "etc_locale_conf": parse_key_value_file("/etc/locale.conf"),
            "etc_default_locale": parse_key_value_file(
                "/etc/default/locale"
            ),
            "lordos": json_language_values(
                "/home/lordos/.config/lordos/settings.json"
            ),
            "wiliwili": json_language_values(
                "/home/lordos/.config/wiliwili/wiliwili_config.json"
            ),
            "retroarch_effective": effective_sw["values"].get(
                "user_language"
            ),
        },
        "systemd": systemd_snapshot(),
        "hardware": {
            "cpufreq": cpufreq_snapshot(),
            "display": display_snapshot(),
            "network": network_snapshot(),
            "power": power_snapshot(),
            "input": input_snapshot(),
            "user_systemd": user_systemd_snapshot(),
        },
        "retroarch": {
            "autoconfig": {
                "configured_dir": configured_autoconfig_dir,
                "selected_layer": autoconfig_source,
                "layers": autoconfig_layers,
                "effective": effective_autoconfig,
            },
            "selected_audio_layer": audio_layer,
            "layers": config_layers,
            "effective_sw_gl": effective_sw,
            "effective_hw_gl": effective_hw,
        },
        "es_de": {
            "settings": parse_selected_xml_settings(
                "/home/lordos/ES-DE/settings/es_settings.xml",
                (
                    "ApplicationLanguage",
                    "ScraperLanguage",
                    "ThemeLanguage",
                ),
            ),
            "systems": parse_es_systems(
                "/home/lordos/ES-DE/custom_systems/es_systems.xml"
            ),
            "find_rules": parse_es_find_rules(
                "/opt/a20/es-de/resources/systems/linux/es_find_rules.xml"
            ),
        },
        "packages": package_versions(),
        "runtime_state": runtime_state_files(),
        "development_residue": {
            path: path_presence(path)
            for path in DEVELOPMENT_RESIDUE_PATHS
        },
    }
    report["systemd"]["failed_units"] = failed_system_units()
    json.dump(report, sys.stdout, ensure_ascii=False, indent=2, sort_keys=True)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
