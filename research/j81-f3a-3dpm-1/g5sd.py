#!/usr/bin/env python3
"""Request 61: point the 3D record's scissor and depth-bias table bases (W+0x60 -> RGX 0xfb0, W+0x68 -> 0xfb8, by the
19H394 3D loader; Orchard s8003_fill_3d: isp_scissor_base, isp_dbias_base) at zeroed, mapped memory instead of VA 0.
The tables go in the VDM page's unused tail (VA 0x231C00 scissor, 0x231C40 depth bias; that page is zero from +0xC00).
Only td_block64 entries 1 and 2 change.
usage: g5sd.py IN.gfx OUT.gfx NAME"""
import sys

SCISSOR, DBIAS = 0x231C00, 0x231C40
src, dst, name = sys.argv[1:4]
out = []
for line in open(src).read().splitlines():
    k = line.split(' ', 1)[0]
    if k == 'name':
        line = f'name {name}'
    elif k == 'change':
        line = (line + '; ' if len(line) > 7 else 'change ') + \
            f'3D scissor/depth-bias table bases {SCISSOR:#x}/{DBIAS:#x} (W+0x60/0x68)'
    elif k == 'td_block64_at_W+0x58':
        w = line.split(' ')[1:]
        assert int(w[1], 16) == 0 and int(w[2], 16) == 0, 'W+0x60/0x68 not zero in the input'
        w[1], w[2] = f'{SCISSOR:016x}', f'{DBIAS:016x}'
        line = ' '.join([k] + w)
    elif k == 'vdm_hex':
        b = bytes.fromhex(line.split(' ', 1)[1].strip())
        assert len(b) == 0x1000 and not any(b[0xC00:0xC80]), 'VDM page tail not zero'
    out.append(line)
open(dst, 'w').write('\n'.join(out) + '\n')
print(name, 'ok')
