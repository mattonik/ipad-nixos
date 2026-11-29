#!/usr/bin/env python3
"""Request 56: g2all8 = request 49's g2c.gfx (Orchard's A8 pixel-output words: 0x4070 = 0x1fc, 0xfd8 = 0, no 0xe080
partition words; and the A8 ISP_CTL 0x0003700f) plus the A8 TA TE_PSG 0x00022000 (request 54's g2psg change).
usage: g2all8.py g2c.gfx OUTDIR"""
import os
import sys

base, out = sys.argv[1], sys.argv[2]
lines = open(base).read().splitlines()
res = []
for l in lines:
    k = l.split(' ', 1)[0]
    if k == 'name':
        l = 'name g2all8'
    elif k == 'ta_block32_at_W+0x3a4':
        t = l.split(' ', 1)[1].split()
        assert t[7] == '00020000'
        t[7] = '00022000'
        l = k + ' ' + ' '.join(t)
    elif k == 'td_block32_at_W+0x3a0':
        t = l.split(' ', 1)[1].split()
        assert t[8] == '0003700f' and t[9] == '000001fc' and t[10] == '00000000', t
    res.append(l)
res.insert(2, 'change every A8 value together: A8 pixel-output words, A8 ISP_CTL (g2c) and A8 TE_PSG 0x22000')
os.makedirs(out, exist_ok=True)
open(f'{out}/g2all8.gfx', 'w').write('\n'.join(res) + '\n')
open(f'{out}/g2all8.gfx.expect', 'w').write(open(base + '.expect').read())
