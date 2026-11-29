#!/usr/bin/env python3
"""Request 53: g3a = request 45's g3-clear64.gfx with Apple's captured A8 PBE pair for one 64x64 BGRA8
twiddled target (0x0200000168800000 / 0x6000003f6000003f) in td_block64 [32]/[33]; nothing else changes.
usage: g3var.py g3-clear64.gfx OUTDIR"""
import os
import sys

base, out = sys.argv[1], sys.argv[2]
lines = open(base).read().splitlines()
res = []
for l in lines:
    k = l.split(' ', 1)[0]
    if k == 'name':
        l = 'name g3a'
    elif k == 'td_block64_at_W+0x58':
        t64 = [int(x, 16) for x in l.split(' ', 1)[1].split()]
        assert len(t64) == 49 and t64[32] == 0x0200007C68800000 and t64[33] == 0x0000003F0000003F
        t64[32], t64[33] = 0x0200000168800000, 0x6000003F6000003F
        l = 'td_block64_at_W+0x58 ' + ' '.join(f'{v:016x}' for v in t64)
    res.append(l)
res.insert(2, 'change the PBE pair of target 0 = Apple captured twiddled 64x64 BGRA8 words (was linear)')
os.makedirs(out, exist_ok=True)
open(f'{out}/g3a.gfx', 'w').write('\n'.join(res) + '\n')
open(f'{out}/g3a.gfx.expect', 'w').write(open(base + '.expect').read())
