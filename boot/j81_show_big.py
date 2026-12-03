#!/usr/bin/env python3
"""Show the module's 256 x 256 render target (binary sysfs attribute /sys/devices/j81-gpu/f3_tgt, h118) on the iPad's panel through /dev/fb0 (the console layer keeps what is written there), one row per dd pair, as is (the target's raw bytes R, G, B, A are the display's B, G, R, X: use the .gfx --rgb option of j81_gfx_resize.py so red stays red).
usage: j81_show_big.py [X0=64] [Y0=1152] [SIZE=256 | WxH]
Run it right after the batch, while the iPad still runs the module (a reboot loses the target)."""
import sys
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from ipad_console import IPadShell

x0 = int(sys.argv[1]) if len(sys.argv) > 1 else 64
y0 = int(sys.argv[2]) if len(sys.argv) > 2 else 1152
dim = sys.argv[3].lower() if len(sys.argv) > 3 else "256"
w, h = (int(a) for a in dim.split("x")) if "x" in dim else (int(dim), int(dim))
c = IPadShell()
try:
    print(c.run(f"ls -l /sys/devices/j81-gpu/f3_tgt", 10))
    cmd = (f"y=0; while [ $y -lt {h} ]; do dd if=/sys/devices/j81-gpu/f3_tgt bs={4 * w} skip=$y count=1 2>/dev/null | "
           f"dd of=/dev/fb0 bs=4 seek=$(( ({y0} + y) * 1536 + {x0} )) conv=notrunc 2>/dev/null; y=$((y + 1)); done; echo done")
    print(c.run(cmd, 120 + h // 4))
finally:
    c.close()
