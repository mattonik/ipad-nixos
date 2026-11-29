#!/usr/bin/env python3
"""Request 50: one-change diagnostic variants of request 45's g2-clear32.gfx (the A9 pixel-output words kept:
g2a's A8 words made the render go less far, run of request 50).

td_block32 [7] = EVENT_PIXEL_PDS_INFO (RGX 0x628): 0 = "pixel event task is skipped" (cr.xml) -> g2d
td_block64 [14] = PDS_BGRND3_SIZEINFO: pds_uniformsize 0 = the uniform/DMA program "will not be run" (cr.xml) -> g2e
usage: g2var50.py BASE.gfx OUTDIR"""
import os
import sys

base, out = sys.argv[1], sys.argv[2]
lines = open(base).read().splitlines()
kv = {l.split(' ', 1)[0]: l.split(' ', 1)[1] if ' ' in l else '' for l in lines}
t32 = [int(x, 16) for x in kv['td_block32_at_W+0x3a0'].split()]
t64 = [int(x, 16) for x in kv['td_block64_at_W+0x58'].split()]
assert t32[7] == 0x202 and t64[14] == 0x0080000000800000 and t32[9] == 0x408


def no_eot(b32, b64):
    b32[7] = 0


def no_clear_dma(b32, b64):
    b64[14] = 0x0080000000000000      # usc_sharedsize 1 kept, pds_uniformsize 0


VARIANTS = [('g2d', 'EVENT_PIXEL_PDS_INFO = 0: the end-of-tile (pixel event) task is skipped; expect the job to finish with the target untouched if the EOT/PBE path is the hang', no_eot,
             'rt_words 1024 all 0xdead0001 (no end-of-tile store); PASS = 3D stamp 1\n'),
            ('g2e', 'PDS_BGRND3 pds_uniformsize = 0: the clear-colour DMA program is not run (the background program still runs)', no_clear_dma,
             'rt_words 1024: any value (the colour is not loaded); PASS = 3D stamp 1\n')]
os.makedirs(out, exist_ok=True)
for name, why, f, exp in VARIANTS:
    b32, b64 = list(t32), list(t64)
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
    open(f'{out}/{name}.gfx.expect', 'w').write(exp)
    print(name, 'ok')
