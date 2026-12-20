#!/usr/bin/env python3
"""Daemon-proxy para el botón háptico del MX Master 4.
Hace EVIOCGRAB sobre el dispositivo virtual de logid, de forma que
NINGUNA tecla remapeada llegue directamente a GNOME. Luego:
  - KEY_F13 (botón háptico): emite Ctrl+Space MANTENIDO mientras se pulsa,
    soltando al release -> Fly-Pie marking mode.
  - resto de teclas (KEY_PRINT captura, scroll, etc.): se reinyectan vía uinput.

No toca HID++ directamente para no contender con Solaar/logiops.
"""
import fcntl
import glob
import os
import struct
import sys

EVIOCGRAB = 0x40044590
KEY_F13 = 183       # botón háptico (0x1a0)
KEY_LEFTCTRL = 29
KEY_SPACE = 57

# --- uinput ---
UI_SET_EVBIT = 0x40045564
UI_SET_KEYBIT = 0x40045565
UI_SET_RELBIT = 0x40045566
UI_DEV_SETUP = 0x405C5503
UI_DEV_CREATE = 0x5501
EV_KEY, EV_SYN, EV_REL = 0x01, 0x00, 0x02

def make_uinput():
    fd = os.open("/dev/uinput", os.O_RDWR | os.O_NONBLOCK)
    fcntl.ioctl(fd, UI_SET_EVBIT, EV_SYN)
    fcntl.ioctl(fd, UI_SET_EVBIT, EV_KEY)
    fcntl.ioctl(fd, UI_SET_EVBIT, EV_REL)
    for c in range(0x300):
        try: fcntl.ioctl(fd, UI_SET_KEYBIT, c)
        except OSError: pass
    for c in range(0x40):
        try: fcntl.ioctl(fd, UI_SET_RELBIT, c)
        except OSError: pass
    name = b"mx-haptic-proxy\x00"
    setup = struct.pack("@HHHH80s4s", 0x03, 0x046d, 0xc548, 1, name, b"\x00\x00\x00\x00")
    fcntl.ioctl(fd, UI_DEV_SETUP, setup)
    fcntl.ioctl(fd, UI_DEV_CREATE)
    return fd

def emit(uifd, typ, code, val):
    ev = struct.pack("QQHHi", 0, 0, typ, code, val)
    syn = struct.pack("QQHHi", 0, 0, EV_SYN, 0, 0)
    os.write(uifd, ev + syn)

def find_event():
    """Path of the virtual device logid creates, or None.

    There is deliberately no fallback path. The next thing main() does is an
    exclusive EVIOCGRAB, and guessing a device number means grabbing whatever
    happens to be there: on this machine event20 is an audio jack, on a laptop
    it can be the built-in keyboard.
    """
    for f in sorted(glob.glob("/dev/input/event*")):
        try:
            with open(f"/sys/class/input/{os.path.basename(f)}/device/name") as fh:
                name = fh.read().strip()
        except OSError:
            continue
        if name == "LogiOps Virtual Input":
            return f
    return None

def main():
    ev = find_event()
    if ev is None:
        # logid is a separate service and may not be up yet. Exiting lets the
        # unit's Restart=always try again in three seconds, which is what that
        # policy was written for, and leaves a reason in the journal.
        print("mx-haptic-btn: no LogiOps Virtual Input device, is logid running?",
              file=sys.stderr, flush=True)
        return 1
    efd = os.open(ev, os.O_RDWR)
    fcntl.ioctl(efd, EVIOCGRAB, 1)          # captura exclusiva
    uifd = make_uinput()
    print(f"mx-haptic-btn: proxy {ev} -> uinput (Fly-Pie on F13)", flush=True)
    ctrl_down = False
    while True:
        data = os.read(efd, 24)
        if len(data) < 24:
            continue
        _, _, typ, code, val = struct.unpack("QQHHi", data)
        if typ == EV_KEY and code == KEY_F13:
            if val == 1 and not ctrl_down:
                emit(uifd, EV_KEY, KEY_LEFTCTRL, 1)
                emit(uifd, EV_KEY, KEY_SPACE, 1)
                ctrl_down = True
            elif val == 0 and ctrl_down:
                emit(uifd, EV_KEY, KEY_SPACE, 0)
                emit(uifd, EV_KEY, KEY_LEFTCTRL, 0)
                ctrl_down = False
        elif typ == EV_KEY:
            emit(uifd, EV_KEY, code, val)    # reinyectar (PRINT, etc.)
        elif typ == EV_SYN:
            emit(uifd, EV_SYN, code, val)
        else:
            emit(uifd, typ, code, val)

if __name__ == "__main__":
    raise SystemExit(main())
