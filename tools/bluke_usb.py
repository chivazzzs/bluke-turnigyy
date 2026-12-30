"""Turns Bluke (over a USB cable) into a virtual Xbox 360 controller on Windows.
Setup:  pip install vgamepad      (accept the ViGEmBus driver installer)
Run:    python bluke_usb.py       (adb must be on PATH, USB debugging enabled)"""
import socket, struct, subprocess, time
import vgamepad

PORT, FRAME = 27315, struct.Struct(">BIB5f")
# Bluke button index -> XInput bit (6 and 7 are the triggers)
BITS = {0: 0x1000, 1: 0x2000, 2: 0x4000, 3: 0x8000, 4: 0x100, 5: 0x200,
        8: 0x20, 9: 0x10, 10: 0x40, 11: 0x80, 16: 0x400}

pad = vgamepad.VX360Gamepad()

def apply(buttons, dpad, lx, ly, rx, ry):
    pad.report.wButtons = (dpad & 0x0F) | sum(b for i, b in BITS.items() if buttons >> i & 1)
    pad.left_trigger(255 if buttons >> 6 & 1 else 0)
    pad.right_trigger(255 if buttons >> 7 & 1 else 0)
    pad.left_joystick_float(lx, -ly)    # XInput: up is positive
    pad.right_joystick_float(rx, -ry)
    pad.update()

def read(sock, n):
    data = b""
    while len(data) < n:
        chunk = sock.recv(n - len(data))
        if not chunk:
            raise ConnectionError("closed")
        data += chunk
    return data

rest, linked = 0.0, False
print("Waiting for Bluke. Open the gamepad screen and turn USB on. Ctrl+C quits.")
while True:
    try:
        subprocess.run(["adb", "-d", "forward", f"tcp:{PORT}", "localabstract:bluke_gamepad"],
                       check=True, capture_output=True)
        with socket.create_connection(("127.0.0.1", PORT), timeout=0.5) as s:
            while True:
                magic, buttons, dpad, lx, ly, rx, ry, rest = FRAME.unpack(read(s, FRAME.size))
                if magic != 0xB1:
                    raise ConnectionError("bad data")
                if not linked:
                    linked = True
                    print("Connected.")
                apply(buttons, dpad, lx, ly, rx, ry)
    except (OSError, subprocess.CalledProcessError):
        apply(0, 0, 0, rest, 0, 0)      # failsafe: centred, RC throttle off
        if linked:
            linked = False
            print("Disconnected, retrying...")
        time.sleep(1)
