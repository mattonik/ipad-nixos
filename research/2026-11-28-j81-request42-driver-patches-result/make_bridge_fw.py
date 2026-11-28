#!/usr/bin/env python3
"""Request 42: write apple/gfx-t7001-bridges.bin for the patched driver from the j81-gpu module's bridge plan.

usage: make_bridge_fw.py kernel/j81-gpu/gfx-bridge-plan.h OUT.bin

The plan (generated from the device's own ADT by gen_bridge_header.py) is
bridge_plan[2][N][2] = {offset, value} pairs for the two bridges the module maps at
0x2_01f00000 and 0x2_01f80000. The driver's "bridges" range starts at the first, so
bridge t's offset becomes t * 0x80000 + offset. Output: little-endian {u32 offset,
u32 value} pairs in the module's order (bridge 0 first). The file is device data:
keep it out of every repository, as the plan header's ADT source.
"""
import re
import struct
import sys

text = open(sys.argv[1]).read()
body = text[text.index('{', text.index('bridge_plan')):]
pairs = [(int(a, 0), int(b, 0)) for a, b in re.findall(r'\{\s*(0x[0-9a-fA-F]+|\d+)\s*,\s*(0x[0-9a-fA-F]+|\d+)\s*\}', body)]
n = len(pairs) // 2
assert len(pairs) == 2 * n and n, len(pairs)
out = [(t * 0x80000 + off, val) for t in range(2) for off, val in pairs[t * n:(t + 1) * n]]
assert all(off % 4 == 0 and off < 0x101000 for off, _ in out)
with open(sys.argv[2], 'xb') as f:
    for off, val in out:
        f.write(struct.pack('<II', off, val))
print(f'{len(out)} stores written')
