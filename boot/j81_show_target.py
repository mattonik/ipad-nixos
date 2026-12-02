#!/usr/bin/env python3
"""Print the 32x32 render target of a 3D shot (word 'mK|' of the g2tgt steps) as ASCII, decoded from the A8X's Morton-twiddled layout (x on the even bits, y on the odd bits; batch PF2/PG, 2026-12-02).
usage: j81_show_target.py LOGDIR [SHOT_INDEX] [linear]      (shots counted from 1; 'linear' skips the untwiddle)
Needs a run whose shots include the g2tgt steps (kinds v, w, ... ff: level >= 3)."""
import re, sys
from collections import Counter

log = sys.argv[1].rstrip("/") + "/result.txt"
shot = int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2].isdigit() else 1
linear = "linear" in sys.argv
words = []
for l in open(log):
    if l.startswith("stage=after-write-g2tgt"):
        m = re.search(r" mK\|=([0-9a-f,]+)", l)
        if m:
            words += [int(x, 16) for x in m.group(1).split(",")]
img = words[(shot - 1) * 1024:shot * 1024]
if len(img) < 1024:
    sys.exit(f"shot {shot}: only {len(img)} target words in {log}")
cols = {}
sym = ".#o+*@%&"
grid = [["?"] * 32 for _ in range(32)]
for i, v in enumerate(img):
    if linear:
        x, y = i % 32, i // 32
    else:
        x = y = 0
        for b in range(5):
            x |= ((i >> (2 * b)) & 1) << b
            y |= ((i >> (2 * b + 1)) & 1) << b
    if v not in cols:
        cols[v] = sym[len(cols) % len(sym)] if v != 0xdead0001 else "?"
    grid[y][x] = cols[v]
for r in grid:
    print("".join(r))
print({hex(v): (c, n) for (v, c), n in zip(cols.items(), [Counter(img)[v] for v in cols])})
