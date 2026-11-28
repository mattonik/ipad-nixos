#!/usr/bin/env python3
"""Request 49: one-change variants of request 45's g2-clear32.gfx (the 3D record's two register blocks).

td_block32_at_W+0x3a0: 11 words -> RGX 0xf18 0xf80 0xf88 (0xf08) 0x6d0 0x618 0x620 0x628 0xf38 0x4070 0xfd8
td_block64_at_W+0x58: 49 u64 -> ... [16..23] 0xe020 x8, [24..31] 0xe080 x8 (output partitions), [32..47] PBE pairs, [48] 0xfd0
usage: g2var.py BASE.gfx OUTDIR"""
import os
import sys

base, out = sys.argv[1], sys.argv[2]
lines = open(base).read().splitlines()
kv = {l.split(' ', 1)[0]: l.split(' ', 1)[1] if ' ' in l else '' for l in lines}
t32 = [int(x, 16) for x in kv['td_block32_at_W+0x3a0'].split()]
t64 = [int(x, 16) for x in kv['td_block64_at_W+0x58'].split()]
assert len(t32) == 11 and len(t64) == 49 and t32[8] == 0x0023000F and t32[9] == 0x408 and t32[10] == 8 and t64[24] == 0x3C3


def a8_output(b32, b64):      # Orchard's A8 record: 0x4070 <- 0x1fc, 0xfd8 <- 0, no output partition words
    b32[9], b32[10] = 0x1FC, 0
    b64[24:32] = [0] * 8


def a8_ispctl(b32, b64):      # the A8's ISP_CTL: upass 15, sample_pos, process_empty_tiles, pipe_enable 7
    b32[8] = 0x0003700F


VARIANTS = [('g2a', 'the A8 pixel-output words: RGX 0x4070 = 0x1fc, 0xfd8 = 0, the eight 0xe080 partition words = 0', [a8_output]),
            ('g2b', 'the A8 ISP_CTL 0x0003700f (pipe_enable 7) instead of the A9 0x0023000f', [a8_ispctl]),
            ('g2c', 'g2a and g2b together (every A8 value)', [a8_output, a8_ispctl])]
os.makedirs(out, exist_ok=True)
for name, why, fns in VARIANTS:
    b32, b64 = list(t32), list(t64)
    for f in fns:
        f(b32, b64)
    res = []
    for l in lines:
        k = l.split(' ', 1)[0]
        if k == 'name':
            l = f'name {name}'
        elif k == 'td_block32_at_W+0x3a0':
            l = 'td_block32_at_W+0x3a0 ' + ' '.join(f'{v:08x}' for v in b32)
        elif k == 'td_block64_at_W+0x58':
            l = 'td_block64_at_W+0x58 ' + ' '.join(f'{v:016x}' for v in b64)
        res.append(l)
    res.insert(2, f'change {why}')
    open(f'{out}/{name}.gfx', 'w').write('\n'.join(res) + '\n')
    open(f'{out}/{name}.gfx.expect', 'w').write(open(base + '.expect').read() if os.path.exists(base + '.expect') else 'rt_words 1024 all 0xff0000ff\n')
    print(name, 'td32', ' '.join(f'{v:08x}' for v in b32))
