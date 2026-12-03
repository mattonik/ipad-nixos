#!/usr/bin/env python3
"""Run shell commands on the Orchard stage payload over its USB serial gadget (/dev/cu.usbmodemj81_gpu_stage1): j81_serial_shell.py CMD [CMD...] (stdlib termios, no pyserial); prints what each command printed."""
import os, sys, termios, time, select
dev = "/dev/cu.usbmodemj81_gpu_stage1"
cmds = sys.argv[1:]
fd = os.open(dev, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
a = termios.tcgetattr(fd)
a[0] = 0; a[1] = 0; a[2] = termios.CS8 | termios.CREAD | termios.CLOCAL; a[3] = 0
a[4] = a[5] = termios.B115200
termios.tcsetattr(fd, termios.TCSANOW, a)
def rd(quiet=4.0, maxt=120.0):
    out = b""; t0 = time.time(); last = time.time()
    while time.time() - t0 < maxt:
        r, _, _ = select.select([fd], [], [], 0.5)
        if r:
            try: d = os.read(fd, 4096)
            except BlockingIOError: d = b""
            if d: out += d; last = time.time()
        elif time.time() - last > quiet and out: break
        elif time.time() - last > quiet * 3: break
    return out.decode("utf8", "replace")
os.write(fd, b"\n"); print(rd(2.0, 6.0))
for c in cmds:
    os.write(fd, (c + "\n").encode()); print(rd(6.0, 150.0))
