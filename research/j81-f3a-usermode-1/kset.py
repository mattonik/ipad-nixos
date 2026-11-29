#!/usr/bin/env python3
"""Request 62: apply the AGXG4G-kext-derived A8X 3D pixel words to a .gfx (td_block32 at W+0x3a0, td_block64 at W+0x58).
  --isp HEX   W+0x3c0 ISP_CTL            (kext: user bits | f << 12 | 0x10000 ...; f = 7 for width 2, 1x -> 0x0003700f)
  --pix HEX   W+0x3c4 -> RGX 0x4070      (kext: ((1 << s) - 1) << 3 | 4 | t; width 2, 1x: s = 6, t = 0 -> 0x1fc)
  --fd8 N     W+0x3c8 -> RGX 0xfd8       (kext: f + 1 > 3 ? (f + 1) >> 1 : 1; f = 7 -> 4, f = 5 -> 3, partition mode -> 1)
  --part zero|keep  W+0x118..0x150 -> 0xe080 x8 (kext, mode A: not written; zero = assume a zeroed record)
usage: kset.py IN.gfx OUT.gfx NAME [--isp H] [--pix H] [--fd8 N] [--part zero|keep]"""
import sys

src, dst, name = sys.argv[1:4]
opt = dict(zip(sys.argv[4::2], sys.argv[5::2]))
lines = open(src).read().splitlines()
res, desc = [], ' '.join(f'{k} {v}' for k, v in opt.items())
for l in lines:
    k = l.split(' ', 1)[0]
    if k == 'name':
        l = f'name {name}'
    elif k == 'change':
        continue
    elif k == 'td_block32_at_W+0x3a0':
        t = l.split(' ', 1)[1].split()
        assert len(t) == 11
        if '--isp' in opt:
            t[8] = '%08x' % int(opt['--isp'], 16)
        if '--pix' in opt:
            t[9] = '%08x' % int(opt['--pix'], 16)
        if '--fd8' in opt:
            t[10] = '%08x' % int(opt['--fd8'], 0)
        l = k + ' ' + ' '.join(t)
    elif k == 'td_block64_at_W+0x58' and opt.get('--part') == 'zero':
        t = [int(x, 16) for x in l.split(' ', 1)[1].split()]
        assert t[24:32] == [0x3c3] * 8, t[24:32]
        t[24:32] = [0] * 8
        l = k + ' ' + ' '.join(f'{v:016x}' for v in t)
    res.append(l)
res.insert(2, 'change AGXG4G-derived A8X pixel words: ' + desc)
open(dst, 'w').write('\n'.join(res) + '\n')
open(dst + '.expect', 'w').write(open(src + '.expect').read())
print(name, desc)
