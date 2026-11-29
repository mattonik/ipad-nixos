#!/usr/bin/env python3
"""Request 54: marker variants of request 45's g2-clear32.gfx, and the A8 TE_PSG variant.

The encoders are the request 36-51 kernel library's A8 forms (mov_cs, mov_imm, the U32 store), transcribed here.
  g2me  end-of-tile program: r0 = s0, r1 = s1 (the target address its PDS DOUTD put in common dwords 0-1),
        r2 = 0x600DE071, store r2 -> [r0:r1] (target word 0), then Apple's A8 end-of-tile instructions; end word at +64 as before
  g2mc  clear (background) program: r0 = rt_va + 4, r1 = rt_va >> 32, r2 = 0x600DC1EA, store -> target word 1, then the clear program
  g2mb  both
  g2psg the TA's TE_PSG word = 0x00022000 (Orchard n102: the A8's value, completeonterminate | forcenewstate; ours the A9's 0x20000)
usage: g2mark.py g2-clear32.gfx OUTDIR"""
import os
import struct
import sys

PG_EOT, PG_CLR, PG_TA = 0x280, 0x200, 0x300
APPLE_EOT = bytes.fromhex('1e010070' + '00013c010000')
EOT_MARK, CLR_MARK = 0x600DE071, 0x600DC1EA


def mov_imm(dst, imm):
    imm &= 0xFFFFFFFF
    w0 = 0x0198 | ((imm >> 9) & 1) << 13
    w2 = 0x0101 | (imm & 0x3F) << 1
    w3 = (0x0120 | ((imm >> 6) & 7) << 1 | ((imm >> 10) & 1) << 4 | ((imm >> 14) & 1) << 6 |
          ((imm >> 15) & 1) << 7 | ((imm >> 11) & 7) << 12)
    words = [w0, 0x0300 | 2 * dst, w2, w3]
    if imm >> 16:
        words[3] |= 1 | ((imm >> 24) & 1) << 15
        words.append(0x0100 | ((imm >> 16) & 0xFF) | ((imm >> 25) & 0x7F) << 9)
    return words + [0x0154, 0x0038]


def mov_cs(dst, u):
    return [0x0198, 0x0300 | 2 * dst, 0x0181 | (u & 31) << 2, 0x4100 | ((u >> 5) & 7) << 1, 0x0154, 0x0038]


def store_u32(reg, pair):
    return [4 << 11 | 0x0510, 0x0500 | reg << 1, 0x8100 | pair << 1, 0x4020]


def b(words):
    return struct.pack(f'<{len(words)}H', *words)


def eot_program():
    head = b(mov_cs(0, 0) + mov_cs(1, 1) + mov_imm(2, EOT_MARK) + store_u32(2, 0)) + APPLE_EOT
    assert len(head) <= 64
    return head + b([0xC000] * ((64 - len(head)) // 2)) + b([0x8000])


def clear_program(pg, rt_va):
    old = pg[PG_CLR:PG_CLR + 72]
    assert old.endswith(b'\x00\x80')
    new = b(mov_imm(0, (rt_va + 4) & 0xFFFFFFFF) + mov_imm(1, rt_va >> 32) + mov_imm(2, CLR_MARK) + store_u32(2, 0)) + old
    assert PG_CLR + len(new) <= PG_EOT, len(new)
    return new


def main():
    base, out = sys.argv[1], sys.argv[2]
    lines = open(base).read().splitlines()
    kv = {l.split(' ', 1)[0]: l.split(' ', 1)[1] for l in lines if ' ' in l}
    rt_va = int(kv['rt_va'], 0)
    pg0 = bytearray.fromhex(kv['prog_hex'])
    assert pg0[PG_EOT:PG_EOT + 10] == APPLE_EOT and len(pg0) == 0x1000
    variants = []
    for name, eot, clr, why in (('g2me', True, False, 'end-of-tile program stores 0x600DE071 to target word 0 first'),
                                ('g2mc', False, True, 'clear program stores 0x600DC1EA to target word 1 first'),
                                ('g2mb', True, True, 'both markers')):
        pg = bytearray(pg0)
        if eot:
            p = eot_program()
            assert len(p) == 66
            pg[PG_EOT:PG_EOT + 66] = p
        if clr:
            p = clear_program(pg0, rt_va)
            pg[PG_CLR:PG_CLR + len(p)] = p
        variants.append((name, why, {'prog_hex': pg.hex()}))
    ta = kv['ta_block32_at_W+0x3a4'].split()
    assert ta[7] == '00020000'
    ta[7] = '00022000'
    variants.append(('g2psg', 'TA TE_PSG 0x00022000 (the A8 value) instead of 0x00020000', {'ta_block32_at_W+0x3a4': ' '.join(ta)}))
    os.makedirs(out, exist_ok=True)
    for name, why, rep in variants:
        res = []
        for l in lines:
            k = l.split(' ', 1)[0]
            if k == 'name':
                l = f'name {name}'
            elif k in rep:
                l = f'{k} {rep[k]}'
            res.append(l)
        res.insert(2, f'change {why}')
        open(f'{out}/{name}.gfx', 'w').write('\n'.join(res) + '\n')
        open(f'{out}/{name}.gfx.expect', 'w').write(open(base + '.expect').read())
        print(name, why)


if __name__ == '__main__':
    main()
