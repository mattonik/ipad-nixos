#!/usr/bin/env python3
"""Request 55: pixel output partition variants of request 45's g2-clear32.gfx.
  g2q4   td_block32[10] (RGX 0xfd8, partition count) = 4 instead of 8; the eight 0x3c3 words unchanged
  g2q4z  as g2q4, and td_block64[28..31] (0xe080 entries 4-7, the second cluster group) = 0
usage: g2q.py g2-clear32.gfx OUTDIR"""
import os
import sys

base, out = sys.argv[1], sys.argv[2]
lines = open(base).read().splitlines()
os.makedirs(out, exist_ok=True)
for name, zero_hi, why in (('g2q4', False, 'pixel output partition count (RGX 0xfd8) 4 instead of 8'),
                           ('g2q4z', True, 'partition count 4 and 0xe080 entries 4-7 = 0 (first cluster group only)')):
    res = []
    for l in lines:
        k = l.split(' ', 1)[0]
        if k == 'name':
            l = f'name {name}'
        elif k == 'td_block32_at_W+0x3a0':
            t = l.split(' ', 1)[1].split()
            assert len(t) == 11 and t[10] == '00000008'
            t[10] = '00000004'
            l = k + ' ' + ' '.join(t)
        elif k == 'td_block64_at_W+0x58' and zero_hi:
            t = [int(x, 16) for x in l.split(' ', 1)[1].split()]
            assert len(t) == 49 and t[24:32] == [0x3C3] * 8
            t[28:32] = [0] * 4
            l = k + ' ' + ' '.join(f'{v:016x}' for v in t)
        res.append(l)
    res.insert(2, f'change {why}')
    open(f'{out}/{name}.gfx', 'w').write('\n'.join(res) + '\n')
    open(f'{out}/{name}.gfx.expect', 'w').write(open(base + '.expect').read())
    print(name, why)
