#!/usr/bin/env python3
"""A20 gamepad daemon v2 (evdev): SARADC ch1/ch3 stick -> uinput gamepad.
Keys remain on kernel gpio-keys-polled/adc-keys devices. Independent from
a20-uinput-server.py (TCP 24801 Deskflow forwarding)."""
import time
from evdev import UInput, ecodes as e

IIO = "/sys/bus/iio/devices/iio:device0"

def read_raw(chan):
    try:
        with open(f"{IIO}/in_voltage{chan}_raw") as f:
            return int(f.read().strip())
    except Exception:
        return None

def main():
    pad = UInput(
        {
            e.EV_ABS: [e.ABS_X, e.ABS_Y],
            e.EV_KEY: [e.BTN_SOUTH, e.BTN_EAST, e.BTN_WEST, e.BTN_NORTH,
                       e.BTN_TL, e.BTN_TR, e.BTN_TL2, e.BTN_TR2,
                       e.BTN_SELECT, e.BTN_START, e.BTN_MODE],
            e.EV_SYN: [],
        },
        name="A20 Gamepad (saradc stick)",
        vendor=0x0001, product=0x0002, version=1,
    )
    print("a20-gamepad-daemon up (evdev)", flush=True)
    cx = read_raw(1) or 512
    cy = read_raw(3) or 512
    print(f"center raw: X(ch1)={cx} Y(ch3)={cy}", flush=True)
    last_x = last_y = 0
    try:
        while True:
            rx = read_raw(1)
            ry = read_raw(3)
            if rx is not None and ry is not None:
                dx = rx - cx
                dy = ry - cy
                if abs(dx) < 12:
                    dx = 0
                if abs(dy) < 12:
                    dy = 0
                vx = int(max(-32767, min(32767, dx * 32767 // 180)))
                vy = int(max(-32767, min(32767, dy * 32767 // 180)))
                dirty = False
                if vx != last_x:
                    pad.write(e.EV_ABS, e.ABS_X, vx)
                    last_x = vx
                    dirty = True
                if vy != last_y:
                    pad.write(e.EV_ABS, e.ABS_Y, vy)
                    last_y = vy
                    dirty = True
                if dirty:
                    pad.syn()
            time.sleep(0.02)
    except KeyboardInterrupt:
        pass
    finally:
        pad.close()

if __name__ == "__main__":
    main()
