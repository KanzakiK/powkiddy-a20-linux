#!/usr/bin/env python3
"""A20 standard gamepad daemon - Linux port of a20_gamepad_daemon.c (keymapA).
Single uinput device: 11 game buttons (BTN_*) + D-pad as ABS_HAT0X/Y + stick ABS_X/Y.
System keys (volume/power/mute) are NOT included - they stay on the physical keyboard only.
This makes libinput/SDL/browser Gamepad API recognize it as a real gamepad (not keyboard).
Env A20_NO_GRAB=1 disables grab (for debug with web key test page)."""
import json, math, os, queue, subprocess, time, socket, threading, signal
from evdev import InputDevice, UInput, ecodes as e, AbsInfo
from a20_gamepad_i18n import mouse_mode_message
from a20_gamepad_policy import (
    mouse_context_allowed,
    power_long_action,
    power_short_action,
    toast_context_allowed,
)

IIO = "/sys/bus/iio/devices/iio:device0"
STICK_CENTER, STICK_SCALE, STICK_DEADZONE = 577, 180, 12
NO_GRAB = os.environ.get("A20_NO_GRAB", "") == "1"

# keymapA from outputs/a20_gamepad_daemon.c - user-tested physical layout
KEYMAP = {
    61: e.BTN_Y, 62: e.BTN_TR,
    63: e.BTN_A, 64: e.BTN_B, 65: e.BTN_X, 66: e.BTN_TL,
    67: e.BTN_SELECT, 28: e.BTN_START, 158: e.BTN_MODE,
}
TRIGGERS = {59: e.ABS_Z, 60: e.ABS_RZ}  # physical L2/R2 -> Xbox trigger axes
# D-pad -> hat axes. mapping: code -> (axis, value)
DPAD = {
    103: (e.ABS_HAT0Y, -1), 108: (e.ABS_HAT0Y, 1),
    105: (e.ABS_HAT0X, -1), 106: (e.ABS_HAT0X, 1),
}
SYS = {113, 114, 115, 116, 104, 109}   # volume/mute/power - passthrough only, NOT in gamepad
UI_SOCKET = "/run/a20/ui.sock"
CONTROL_SOCKET = "/run/a20/control.sock"
UI_STATE = "/run/a20/state/ui.json"
VIDEO_STATE = "/run/a20/state/video.json"
POWER_STATE = "/run/a20/state/power.json"
ES_VOLUME_CODES = {113, 114, 115}
POWER_KEY = 116
POWER_LONG_S = 1.2
POWER_INPUT_DEDUPE_S = 0.08
MENU_REPEAT_DELAY_S = 0.35
MENU_REPEAT_INTERVAL_S = 0.15
SUPERVISOR_PROBE_INTERVAL_S = 0.25
SUPERVISOR_FAIL_OPEN_S = 0.5
MOUSE_START_HOLD = 1.0
MOUSE_DEADZONE = 0.08
MOUSE_MAX_SPEED = 900.0
MOUSE_CURVE = 1.25
MOUSE_PRECISION = 0.4
MOUSE_POLL_INTERVAL = 0.01
WHEEL_INITIAL_DELAY = 0.35
WHEEL_REPEAT = 0.12
TOAST_TIMEOUT_MS = 1800

pad = None
syskb = None
mouse = None
mouse_kbd = None
devs = []
es_down = set()
lock = threading.Lock()
mouse_mode = False
mouse_allowed = False
precision = False
mouse_buttons = set()
mouse_kbd_keys = set()
scroll_state = {}
start_down_at = None
start_long_fired = False
power_down_at = None
power_long_fired = False
power_last_event_ts = 0.0
power_menu_open = False
power_screen_off = False
power_session_id = ""
power_state_mtime = 0.0
power_last_ok_at = 0.0
power_last_probe_at = 0.0
power_supervisor_lost = False
power_neutral_sent = False
power_overlay_active = False
power_pointer_nudge_at = 0.0
power_pointer_nudge_done = False
menu_nav_code = None
menu_nav_down_at = 0.0
menu_nav_next_repeat = 0.0
event_queue = queue.Queue()

def find_dev(name):
    import glob
    for p in sorted(glob.glob("/dev/input/event*")):
        try:
            if InputDevice(p).name == name:
                return InputDevice(p)
        except Exception:
            pass
    return None

def device_reader(dev):
    while True:
        try:
            for ev in dev.read():
                if ev.type == e.EV_KEY:
                    event_queue.put((ev.code, ev.value, ev.timestamp()))
        except BlockingIOError:
            time.sleep(0.01)
            continue
        except Exception as exc:
            print(f"device_reader_end path={dev.path} error={exc}", flush=True)
            return

def read_iio(ch):
    try:
        with open("%s/in_voltage%d_raw" % (IIO, ch)) as f:
            return int(f.read().strip())
    except Exception:
        return None

def build_uinput():
    keys = set(KEYMAP.values())
    keys.add(e.BTN_GAMEPAD)
    cap = {
        e.EV_KEY: sorted(keys),
        e.EV_ABS: [
            (e.ABS_X, AbsInfo(e.ABS_X, -32767, 32767, 0, 0, 0)),
            (e.ABS_Y, AbsInfo(e.ABS_Y, -32767, 32767, 0, 0, 0)),
            (e.ABS_Z, AbsInfo(e.ABS_Z, 0, 32767, 0, 0, 0)),
            (e.ABS_RX, AbsInfo(e.ABS_RX, -32767, 32767, 0, 0, 0)),
            (e.ABS_RY, AbsInfo(e.ABS_RY, -32767, 32767, 0, 0, 0)),
            (e.ABS_RZ, AbsInfo(e.ABS_RZ, 0, 32767, 0, 0, 0)),
            (e.ABS_HAT0X, AbsInfo(e.ABS_HAT0X, -1, 1, 0, 0, 0)),
            (e.ABS_HAT0Y, AbsInfo(e.ABS_HAT0Y, -1, 1, 0, 0, 0)),
        ],
    }
    return UInput(cap, name="Microsoft X-Box 360 pad", vendor=0x045e, product=0x028e,
                  version=0x0100, bustype=e.BUS_USB)

def build_syskb():
    return UInput({e.EV_KEY: sorted(SYS)}, name="A20 System Keys", vendor=0x0a20, product=0x0003, version=0x0100, bustype=e.BUS_USB)

def build_mouse():
    return UInput(
        {
            e.EV_KEY: [e.BTN_LEFT, e.BTN_RIGHT, e.BTN_MIDDLE],
            e.EV_REL: [e.REL_X, e.REL_Y, e.REL_WHEEL, e.REL_HWHEEL],
            e.EV_SYN: [],
        },
        name="A20 Gamepad Mouse",
        vendor=0x0a20,
        product=0x0004,
        version=0x0100,
        bustype=e.BUS_USB,
    )

def build_mouse_kbd():
    return UInput(
        {
            e.EV_KEY: [
                e.KEY_UP, e.KEY_DOWN, e.KEY_LEFT, e.KEY_RIGHT,
                e.KEY_ESC, e.KEY_ENTER,
            ],
            e.EV_SYN: [],
        },
        name="A20 Gamepad Mouse Keys",
        vendor=0x0a20,
        product=0x0005,
        version=0x0100,
        bustype=e.BUS_USB,
    )


def control_request(payload, timeout=0.6):
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        sock.settimeout(timeout)
        sock.connect(CONTROL_SOCKET)
        sock.sendall(
            (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8")
        )
        data = b""
        while b"\n" not in data and len(data) < 65536:
            chunk = sock.recv(4096)
            if not chunk:
                break
            data += chunk
        if not data:
            return None
        return json.loads(data.decode("utf-8", "replace"))
    except (OSError, ValueError):
        return None
    finally:
        sock.close()


def power_send(command, **extra):
    request = {"cmd": command, "source": "power_key"}
    request.update(extra)
    response = control_request(request)
    if not isinstance(response, dict) or not response.get("ok"):
        print(
            f"power_request_failed cmd={command} response={response!r}",
            flush=True,
        )
        return False
    return True


def read_power_state():
    try:
        info = os.stat(POWER_STATE)
        with open(POWER_STATE, encoding="utf-8") as stream:
            return json.load(stream), info.st_mtime
    except (OSError, ValueError):
        return None, 0.0


def runtime_context():
    documents = []
    for path in (UI_STATE, VIDEO_STATE, POWER_STATE):
        try:
            with open(path, encoding="utf-8") as stream:
                documents.append(json.load(stream))
        except (OSError, ValueError):
            documents.append({})
    return tuple(documents)


def power_blocked():
    return (not power_supervisor_lost) and (
        power_menu_open or power_screen_off
    )


def nudge_pointer():
    pointer = None
    try:
        pointer = UInput(
            {
                e.EV_REL: [e.REL_X, e.REL_Y],
                e.EV_SYN: [],
            },
            name="A20 Power Menu Pointer",
            vendor=0x0a20,
            product=0x0006,
            version=0x0100,
            bustype=e.BUS_USB,
        )
        time.sleep(0.05)
        pointer.write(e.EV_REL, e.REL_X, 1)
        pointer.write(e.EV_REL, e.REL_Y, 0)
        pointer.syn()
        time.sleep(0.03)
        pointer.write(e.EV_REL, e.REL_X, -1)
        pointer.write(e.EV_REL, e.REL_Y, 0)
        pointer.syn()
        print("power_pointer_nudge=1", flush=True)
        return True
    except Exception as exc:
        print(f"power_pointer_nudge_failed error={exc}", flush=True)
        return False
    finally:
        if pointer is not None:
            try:
                pointer.close()
            except Exception:
                pass


def menu_nav_reset():
    global menu_nav_code, menu_nav_down_at, menu_nav_next_repeat
    menu_nav_code = None
    menu_nav_down_at = 0.0
    menu_nav_next_repeat = 0.0


def refresh_power_context():
    global power_menu_open, power_screen_off, power_session_id
    global power_state_mtime, power_last_ok_at, power_last_probe_at
    global power_supervisor_lost, power_neutral_sent
    global power_overlay_active, power_pointer_nudge_at
    global power_pointer_nudge_done
    doc, mtime = read_power_state()
    now = time.monotonic()
    if isinstance(doc, dict) and mtime != power_state_mtime:
        menu = doc.get("menu")
        if not isinstance(menu, dict):
            menu = {}
        new_menu = bool(menu.get("open"))
        new_off = doc.get("screen_power") == "off"
        was_blocked = power_blocked()
        power_menu_open = new_menu
        power_screen_off = new_off
        power_session_id = str(menu.get("session_id", ""))
        overlay = doc.get("overlay")
        if not isinstance(overlay, dict):
            overlay = {}
        power_overlay_active = bool(overlay.get("active"))
        power_state_mtime = mtime
        power_supervisor_lost = False
        power_last_ok_at = now
        power_last_probe_at = 0.0
        now_blocked = power_blocked()
        if now_blocked and not was_blocked:
            exit_mouse_mode("power_block")
            with lock:
                neutral_gamepad_locked()
            power_neutral_sent = True
            power_pointer_nudge_at = 0.0
            power_pointer_nudge_done = False
            menu_nav_reset()
        elif was_blocked and not now_blocked:
            power_neutral_sent = False
            power_pointer_nudge_at = 0.0
            power_pointer_nudge_done = False
            menu_nav_reset()

    if not power_menu_open and not power_screen_off:
        power_supervisor_lost = False
        return
    if power_supervisor_lost:
        return
    if now - power_last_probe_at >= SUPERVISOR_PROBE_INTERVAL_S:
        power_last_probe_at = now
        response = control_request({"cmd": "ping"}, timeout=0.25)
        if isinstance(response, dict) and response.get("ok"):
            power_last_ok_at = now
        elif now - power_last_ok_at >= SUPERVISOR_FAIL_OPEN_S:
            power_supervisor_lost = True
            menu_nav_reset()
            print("power_supervisor_lost fail_open=1", flush=True)
    if (
        power_blocked()
        and power_overlay_active
        and not power_pointer_nudge_done
    ):
        if not power_pointer_nudge_at:
            power_pointer_nudge_at = now + 0.15
        elif now >= power_pointer_nudge_at:
            nudge_pointer()
            power_pointer_nudge_done = True


def power_hold_tick():
    global power_long_fired
    if power_down_at is None or power_long_fired:
        return
    if time.monotonic() - power_down_at >= POWER_LONG_S:
        power_long_fired = True
        ui, video, power = runtime_context()
        if power_long_action(ui, video, power) == "wake_lordos_then_menu":
            nudge_pointer()
        power_send("power-long")
        print("power_gesture=long", flush=True)


def power_key_event(code, val, event_ts):
    global power_down_at, power_long_fired, power_last_event_ts
    if code != POWER_KEY or val == 2:
        return False
    now = time.monotonic()
    if now - power_last_event_ts < POWER_INPUT_DEDUPE_S and val == 1:
        return True
    power_last_event_ts = now
    if val == 1:
        if power_down_at is not None:
            return True
        power_down_at = now
        power_long_fired = False
        return True
    if power_down_at is None:
        return True
    duration = now - power_down_at
    long_fired = power_long_fired
    power_down_at = None
    power_long_fired = False
    if not long_fired and duration < POWER_LONG_S:
        ui, video, power = runtime_context()
        if power_short_action(ui, video, power) == "wake_lordos":
            nudge_pointer()
            print("power_gesture=short_wake_lordos", flush=True)
        else:
            power_send("power-short")
        print(
            f"power_gesture=short duration_ms={int(duration * 1000)}",
            flush=True,
        )
    return True


def menu_nav_action(code):
    if code in (103, 105):
        return "previous"
    if code in (108, 106):
        return "next"
    return None


def menu_input_event(code, val, event_ts):
    global menu_nav_code, menu_nav_down_at, menu_nav_next_repeat
    if not power_menu_open or power_supervisor_lost:
        return False
    action = menu_nav_action(code)
    if action is not None:
        now = event_ts if event_ts > 0 else time.monotonic()
        if val == 1:
            if menu_nav_code == code:
                return True
            menu_nav_code = code
            menu_nav_down_at = now
            menu_nav_next_repeat = now + MENU_REPEAT_DELAY_S
            power_send(
                "menu-input", action=action, session_id=power_session_id
            )
        elif val == 0 and menu_nav_code == code:
            menu_nav_reset()
        return True
    if code in (63, 64) and val == 1:
        action = "accept" if code == 63 else "cancel"
        power_send("menu-input", action=action, session_id=power_session_id)
        return True
    return True


def menu_repeat_tick():
    global menu_nav_next_repeat
    if (
        menu_nav_code is None
        or not power_menu_open
        or power_supervisor_lost
        or time.monotonic() < menu_nav_next_repeat
    ):
        return
    action = menu_nav_action(menu_nav_code)
    if action:
        power_send("menu-input", action=action, session_id=power_session_id)
    menu_nav_next_repeat = time.monotonic() + MENU_REPEAT_INTERVAL_S


def mouse_context_ok():
    if power_menu_open or power_screen_off:
        return False
    ui, video, power = runtime_context()
    return mouse_context_allowed(ui, video, power)


def toast_context_ok():
    if power_menu_open or power_screen_off:
        return False
    ui, video, power = runtime_context()
    return toast_context_allowed(ui, video, power)

def notify_toast(summary, body):
    if not toast_context_ok():
        return
    args = [
        "/usr/sbin/runuser", "-u", "lordos", "--",
        "/usr/bin/env",
        "XDG_RUNTIME_DIR=/run/user/1000",
        "DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus",
        "/usr/bin/busctl", "--user", "call",
        "org.freedesktop.Notifications",
        "/org/freedesktop/Notifications",
        "org.freedesktop.Notifications", "Notify",
        "susssasa{sv}i",
        "A20 Gamepad",
        "0",
        "",
        summary,
        body,
        "0",
        "0",
        str(TOAST_TIMEOUT_MS),
    ]
    try:
        subprocess.Popen(
            args,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
            start_new_session=True,
        )
        print(f"toast summary={summary}", flush=True)
    except OSError as exc:
        print(f"toast_failed error={exc}", flush=True)

def neutral_gamepad_locked():
    for code in KEYMAP.values():
        pad.write(e.EV_KEY, code, 0)
    for axis in (
        e.ABS_X, e.ABS_Y, e.ABS_Z, e.ABS_RX, e.ABS_RY, e.ABS_RZ,
        e.ABS_HAT0X, e.ABS_HAT0Y,
    ):
        pad.write(e.EV_ABS, axis, 0)
    pad.syn()

def close_mouse_devices_locked(reason):
    global mouse, mouse_kbd, mouse_mode, precision, scroll_state
    if mouse is not None:
        for btn in list(mouse_buttons):
            mouse.write(e.EV_KEY, btn, 0)
        if mouse_buttons:
            mouse.syn()
    if mouse_kbd is not None:
        for code in list(mouse_kbd_keys):
            mouse_kbd.write(e.EV_KEY, code, 0)
        if mouse_kbd_keys:
            mouse_kbd.syn()
    mouse_buttons.clear()
    mouse_kbd_keys.clear()
    scroll_state.clear()
    precision = False
    if mouse is not None:
        mouse.close()
    if mouse_kbd is not None:
        mouse_kbd.close()
    mouse = None
    mouse_kbd = None
    mouse_mode = False
    neutral_gamepad_locked()
    print(f"mouse_mode=off reason={reason}", flush=True)
    if reason == "start_long":
        notify_toast(*mouse_mode_message(False))

def enter_mouse_mode():
    global mouse, mouse_kbd, mouse_mode, precision
    if mouse_mode or not mouse_context_ok():
        return
    try:
        new_mouse = build_mouse()
        new_mouse_kbd = build_mouse_kbd()
    except Exception as exc:
        print(f"mouse_mode=create_failed error={exc}", flush=True)
        return
    with lock:
        if mouse_mode:
            new_mouse.close()
            new_mouse_kbd.close()
            return
        neutral_gamepad_locked()
        mouse = new_mouse
        mouse_kbd = new_mouse_kbd
        mouse_mode = True
        precision = False
        mouse_buttons.clear()
        mouse_kbd_keys.clear()
        scroll_state.clear()
    time.sleep(0.08)
    print("mouse_mode=on frontend=lordos", flush=True)
    notify_toast(*mouse_mode_message(True))

def exit_mouse_mode(reason):
    if not mouse_mode:
        return
    with lock:
        close_mouse_devices_locked(reason)

def mouse_set_button(code, val, reason):
    with lock:
        if mouse is None:
            return
        if val:
            if code not in mouse_buttons:
                mouse.write(e.EV_KEY, code, 1)
                mouse_buttons.add(code)
                mouse.syn()
        else:
            if code in mouse_buttons:
                mouse.write(e.EV_KEY, code, 0)
                mouse_buttons.discard(code)
                mouse.syn()
    print(f"mouse_button={reason} state={'down' if val else 'up'}", flush=True)

def mouse_set_kbd_key(code, val, reason):
    with lock:
        if mouse_kbd is None:
            return
        if val:
            if code not in mouse_kbd_keys:
                mouse_kbd.write(e.EV_KEY, code, 1)
                mouse_kbd_keys.add(code)
                mouse_kbd.syn()
        else:
            if code in mouse_kbd_keys:
                mouse_kbd.write(e.EV_KEY, code, 0)
                mouse_kbd_keys.discard(code)
                mouse_kbd.syn()
    print(f"mouse_key={reason} state={'down' if val else 'up'}", flush=True)

def mouse_wheel(delta, reason):
    with lock:
        if mouse is not None:
            mouse.write(e.EV_REL, e.REL_WHEEL, delta)
            mouse.syn()
    if reason != "repeat":
        print(f"mouse_wheel={delta} reason={reason}", flush=True)

def handle_mouse_key(code, val):
    global precision
    buttons = {
        63: (e.BTN_LEFT, "A"),
        64: (e.BTN_RIGHT, "B"),
        61: (e.BTN_MIDDLE, "Y"),
    }
    if code in buttons:
        btn, reason = buttons[code]
        mouse_set_button(btn, val, reason)
        return True
    if code == 65:
        with lock:
            precision = bool(val)
        print(f"mouse_precision={'on' if val else 'off'}", flush=True)
        return True
    if code in (66, 62):
        direction = 1 if code == 66 else -1
        if val:
            mouse_wheel(direction, "LB" if code == 66 else "RB")
            scroll_state[code] = (direction, time.monotonic() + WHEEL_INITIAL_DELAY)
        else:
            scroll_state.pop(code, None)
        return True
    if code in (59, 60):
        key = e.KEY_ESC if code == 59 else e.KEY_ENTER
        mouse_set_kbd_key(key, val, "LT" if code == 59 else "RT")
        return True
    arrows = {
        103: (e.KEY_UP, "UP"),
        108: (e.KEY_DOWN, "DOWN"),
        105: (e.KEY_LEFT, "LEFT"),
        106: (e.KEY_RIGHT, "RIGHT"),
    }
    if code in arrows:
        key, reason = arrows[code]
        mouse_set_kbd_key(key, val, reason)
        return True
    return code in (28, 67, 158)

def start_hold_tick():
    global start_long_fired
    if (
        mouse_allowed
        and start_down_at is not None
        and not start_long_fired
        and time.monotonic() - start_down_at >= MOUSE_START_HOLD
    ):
        start_long_fired = True
        if mouse_mode:
            exit_mouse_mode("start_long")
        else:
            enter_mouse_mode()

def wheel_tick():
    if not mouse_mode:
        return
    now = time.monotonic()
    for code, (direction, next_at) in list(scroll_state.items()):
        if now >= next_at:
            mouse_wheel(direction, "repeat")
            scroll_state[code] = (direction, now + WHEEL_REPEAT)

def refresh_mouse_context():
    global mouse_allowed, start_down_at, start_long_fired
    mouse_allowed = mouse_context_ok()
    if not mouse_allowed and mouse_mode:
        exit_mouse_mode("context_lost")
    if not mouse_allowed:
        start_down_at = None
        start_long_fired = False

def stick_loop():
    lx = ly = None
    accum_x = accum_y = 0.0
    last_t = None
    while True:
        rx, ry = read_iio(1), read_iio(3)
        now = time.monotonic()
        dt = (
            MOUSE_POLL_INTERVAL
            if last_t is None
            else max(0.005, min(0.03, now - last_t))
        )
        last_t = now
        if rx is not None and ry is not None:
            vx, vy = STICK_CENTER - ry, STICK_CENTER - rx  # swapped + inverted (measured)  # axes swapped: ch3=X, ch1=Y (measured)
            if -STICK_DEADZONE < vx < STICK_DEADZONE: vx = 0
            if -STICK_DEADZONE < vy < STICK_DEADZONE: vy = 0
            vx = max(-32767, min(32767, vx * 32767 // STICK_SCALE))
            vy = max(-32767, min(32767, vy * 32767 // STICK_SCALE))
            with lock:
                if mouse_mode and mouse is not None:
                    lx = ly = None
                    nx, ny = vx / 32767.0, vy / 32767.0
                    mag = math.hypot(nx, ny)
                    if mag > MOUSE_DEADZONE:
                        scaled = min(1.0, (mag - MOUSE_DEADZONE) / (1.0 - MOUSE_DEADZONE))
                        speed = MOUSE_MAX_SPEED * (scaled ** MOUSE_CURVE) * dt
                        if precision:
                            speed *= MOUSE_PRECISION
                        ux, uy = nx / mag, ny / mag
                        accum_x += ux * speed
                        accum_y += uy * speed
                        dx, dy = int(accum_x), int(accum_y)
                        if dx or dy:
                            mouse.write(e.EV_REL, e.REL_X, dx)
                            mouse.write(e.EV_REL, e.REL_Y, dy)
                            mouse.syn()
                            accum_x -= dx
                            accum_y -= dy
                    else:
                        accum_x = accum_y = 0.0
                else:
                    accum_x = accum_y = 0.0
                    dirty = False
                    if vx != lx:
                        pad.write(e.EV_ABS, e.ABS_X, vx); lx = vx; dirty = True
                    if vy != ly:
                        pad.write(e.EV_ABS, e.ABS_Y, vy); ly = vy; dirty = True
                    if dirty:
                        pad.syn()
        time.sleep(MOUSE_POLL_INTERVAL if mouse_mode else 0.02)

def emit_key(code, val):
    with lock:
        pad.write(e.EV_KEY, code, val)
        pad.syn()

def frontend_is_es():
    try:
        with open(UI_STATE, encoding="utf-8") as stream:
            return json.load(stream).get("frontend") == "es"
    except (OSError, ValueError):
        return False

def ui_request(command):
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        sock.settimeout(5.0)
        sock.connect(UI_SOCKET)
        sock.sendall((command + "\n").encode("ascii"))
        return sock.recv(256).decode("ascii", "replace").strip()
    except OSError:
        return ""
    finally:
        sock.close()

def adjust_es_volume(code):
    response = ui_request("GET")
    parts = response.split()
    if len(parts) < 4 or parts[0] != "OK":
        return False
    try:
        value = int(parts[1])
        muted = int(parts[2])
    except ValueError:
        return False
    if code == 113:
        command = f"SETMUTE {1 - muted}"
    elif code == 114:
        command = f"SETVOL {max(0, value - 13)}"
    elif code == 115:
        command = f"SETVOL {min(255, value + 13)}"
    else:
        return False
    result = ui_request(command)
    print(f"es_system_key code={code} result={result}", flush=True)
    return result.startswith("OK")

def route_system_key(code, value):
    if code not in ES_VOLUME_CODES:
        return False
    if value == 1:
        if frontend_is_es():
            es_down.add(code)
            threading.Thread(
                target=adjust_es_volume,
                args=(code,),
                daemon=True,
            ).start()
            return True
        return False
    if value == 0 and code in es_down:
        es_down.discard(code)
        return True
    return False

# D-pad state: track pressed directions per axis
hat_x = set()   # codes currently pressed on X axis
hat_y = set()   # codes currently pressed on Y axis

def update_hat(code, val):
    global hat_x, hat_y
    axis, v = DPAD[code]
    s = hat_x if axis == e.ABS_HAT0X else hat_y
    if val == 1:
        s.add(code)
    elif val == 0:
        s.discard(code)
    # value = last pressed direction, or 0 if none
    final = v if s else 0
    with lock:
        pad.write(e.EV_ABS, axis, final)
        pad.syn()

def main():
    global pad, syskb, devs, mouse_allowed, start_down_at, start_long_fired
    pad = build_uinput()
    syskb = build_syskb()
    time.sleep(0.3)  # let js/input subsystem register before neutral
    print("A20 standard gamepad up (buttons+hat+stick + LordOS mouse mode)", flush=True)
    # Initialize everything to NEUTRAL: some kernels report declared EV_KEY
    # bits as pressed until explicitly released. Without this SDL/libinput
    # see all buttons "on" and hat stuck at bottom-right, hiding real input.
    for _ in range(3):
        with lock:
            for code in KEYMAP.values():
                pad.write(e.EV_KEY, code, 0)
            pad.write(e.EV_ABS, e.ABS_HAT0X, 0)
            pad.write(e.EV_ABS, e.ABS_HAT0Y, 0)
            pad.write(e.EV_ABS, e.ABS_X, 0)
            pad.write(e.EV_ABS, e.ABS_Y, 0)
            pad.write(e.EV_ABS, e.ABS_Z, 0)
            pad.write(e.EV_ABS, e.ABS_RX, 0)
            pad.write(e.EV_ABS, e.ABS_RY, 0)
            pad.write(e.EV_ABS, e.ABS_RZ, 0)
            pad.syn()
        time.sleep(0.1)
    print("neutral state written", flush=True)
    for name in ("gpio-keys-polled", "adc-keys"):
        d = find_dev(name)
        if d is None:
            print("WARN: %s not found" % name, flush=True)
            continue
        if not NO_GRAB:
            d.grab()
            print("grabbed %s (%s)" % (name, d.path), flush=True)
        devs.append(d)
    for d in devs:
        threading.Thread(target=device_reader, args=(d,), daemon=True).start()
    threading.Thread(target=stick_loop, daemon=True).start()
    refresh_mouse_context()
    refresh_power_context()
    def cleanup(*a):
        try:
            exit_mouse_mode("cleanup")
        except Exception:
            pass
        for d in devs:
            try: d.ungrab()
            except Exception: pass
        try: syskb.close()
        except Exception: pass
        try: pad.close()
        except Exception: pass
        os._exit(0)
    signal.signal(signal.SIGTERM, cleanup)
    signal.signal(signal.SIGINT, cleanup)
    while True:
        refresh_mouse_context()
        refresh_power_context()
        start_hold_tick()
        power_hold_tick()
        wheel_tick()
        menu_repeat_tick()
        try:
            c, val, event_ts = event_queue.get(timeout=0.05)
        except queue.Empty:
            continue
        if power_key_event(c, val, event_ts):
            continue
        if c in SYS:
            if route_system_key(c, val):
                continue
            with lock:
                syskb.write(e.EV_KEY, c, val); syskb.syn()
            continue   # volume/power - never into gamepad
        if menu_input_event(c, val, event_ts):
            continue
        if power_blocked():
            continue
        if c == 28 and mouse_allowed:
            if val == 1:
                start_down_at = time.monotonic()
                start_long_fired = False
            elif val == 0:
                if start_down_at is not None and not start_long_fired and not mouse_mode:
                    emit_key(e.BTN_START, 1)
                    emit_key(e.BTN_START, 0)
                start_down_at = None
                start_long_fired = False
            continue
        if mouse_mode:
            handle_mouse_key(c, val)
            continue
        if c in DPAD:
            update_hat(c, val)
        elif c in TRIGGERS:
            with lock:
                pad.write(e.EV_ABS, TRIGGERS[c], 32767 if val else 0)
                pad.syn()
        elif c in KEYMAP:
            emit_key(KEYMAP[c], val)

if __name__ == "__main__":
    main()
