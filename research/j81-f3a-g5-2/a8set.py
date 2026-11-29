#!/usr/bin/env python3
"""Request 56: apply A8 values to a .gfx: --psg (TA TE_PSG 0x22000), --isp (ISP_CTL 0x0003700f),
--pix (A8 pixel-output words: 0x4070 = 0x1fc, 0xfd8 = 0, the eight 0xe080 words = 0).
usage: a8set.py IN.gfx OUT.gfx NAME [--psg] [--isp] [--pix]"""
import sys

src, dst, name, flags = sys.argv[1], sys.argv[2], sys.argv[3], set(sys.argv[4:])
lines = open(src).read().splitlines()
res = []
for l in lines:
    k = l.split(' ', 1)[0]
    if k == 'name':
        l = f'name {name}'
    elif k == 'change':
        continue
    elif k == 'ta_block32_at_W+0x3a4' and '--psg' in flags:
        t = l.split(' ', 1)[1].split()
        t[7] = '00022000'
        l = k + ' ' + ' '.join(t)
    elif k == 'td_block32_at_W+0x3a0':
        t = l.split(' ', 1)[1].split()
        if '--isp' in flags:
            t[8] = '0003700f'
        if '--pix' in flags:
            t[9], t[10] = '000001fc', '00000000'
        l = k + ' ' + ' '.join(t)
    elif k == 'td_block64_at_W+0x58' and '--pix' in flags:
        t = [int(x, 16) for x in l.split(' ', 1)[1].split()]
        t[24:32] = [0] * 8
        l = k + ' ' + ' '.join(f'{v:016x}' for v in t)
    res.append(l)
res.insert(2, 'change A8 values: ' + ' '.join(sorted(flags)))
open(dst, 'w').write('\n'.join(res) + '\n')
open(dst + '.expect', 'w').write(open(src + '.expect').read())
print(name, sorted(flags))
