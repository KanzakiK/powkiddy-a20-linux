#!/usr/bin/env python3
"""A20 uinput injection server v4: batched syn (fewer syscalls, smoother mouse)."""
import socket, sys, select
from evdev import UInput, ecodes as e

def make_keyboard():
    return UInput({e.EV_KEY: list(range(0, 0x2c0)), e.EV_SYN: []}, name="A20 Deskflow Keyboard", vendor=0x1d6b, product=0x0104, version=1)

def make_mouse():
    btns = [e.BTN_LEFT, e.BTN_RIGHT, e.BTN_MIDDLE, e.BTN_SIDE, e.BTN_EXTRA]
    return UInput({e.EV_KEY: btns, e.EV_REL: [e.REL_X, e.REL_Y, e.REL_WHEEL, e.REL_HWHEEL], e.EV_SYN: []}, name="A20 Deskflow Mouse", vendor=0x1d6b, product=0x0104, version=1)

def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 24801
    kbd = make_keyboard(); mouse = make_mouse()
    print(f"uinput devices created, listening on :{port}", flush=True)
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("0.0.0.0", port)); srv.listen(1)
    conn, addr = srv.accept()
    conn.settimeout(0.05)
    print(f"client {addr} connected", flush=True)
    buf = b""
    nev = 0
    while True:
        try:
            data = conn.recv(65536)
        except socket.timeout:
            continue
        except OSError:
            break
        if not data: break
        buf += data
        lines = buf.split(b"\n")
        buf = lines.pop()  # incomplete tail
        k_dirty = m_dirty = False
        for raw in lines:
            p = raw.split()
            if not p: continue
            nev += 1
            if nev % 200 == 0: print(f"events so far: {nev}", flush=True)
            try:
                if p[0] == b"K":
                    kbd.write(e.EV_KEY, int(p[1]), int(p[2])); k_dirty = True
                elif p[0] == b"M":
                    dx, dy = int(p[1]), int(p[2])
                    if dx: mouse.write(e.EV_REL, e.REL_X, dx); m_dirty = True
                    if dy: mouse.write(e.EV_REL, e.REL_Y, dy); m_dirty = True
                    if len(p) > 3 and int(p[3]): mouse.write(e.EV_REL, e.REL_WHEEL, int(p[3])); m_dirty = True
                elif p[0] == b"B":
                    mouse.write(e.EV_KEY, int(p[1]), int(p[2])); m_dirty = True
            except Exception as ex:
                print("ev error:", ex, flush=True)
        # drain any immediately-available data into the same frame before syn
        while True:
            conn.settimeout(0.001)
            try:
                more = conn.recv(65536)
            except (socket.timeout, OSError):
                break
            if not more: break
            buf += more
            lines = buf.split(b"\n"); buf = lines.pop()
            for raw in lines:
                p = raw.split()
                if not p: continue
                try:
                    if p[0] == b"K":
                        kbd.write(e.EV_KEY, int(p[1]), int(p[2])); k_dirty = True
                    elif p[0] == b"M":
                        dx, dy = int(p[1]), int(p[2])
                        if dx: mouse.write(e.EV_REL, e.REL_X, dx); m_dirty = True
                        if dy: mouse.write(e.EV_REL, e.REL_Y, dy); m_dirty = True
                        if len(p) > 3 and int(p[3]): mouse.write(e.EV_REL, e.REL_WHEEL, int(p[3])); m_dirty = True
                    elif p[0] == b"B":
                        mouse.write(e.EV_KEY, int(p[1]), int(p[2])); m_dirty = True
                except Exception as ex:
                    print("ev error:", ex, flush=True)
        conn.settimeout(0.05)
        if k_dirty: kbd.syn()
        if m_dirty: mouse.syn()
    print("client disconnected", flush=True)

if __name__ == "__main__":
    main()
