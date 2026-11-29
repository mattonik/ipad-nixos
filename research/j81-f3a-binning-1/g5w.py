#!/usr/bin/env python3
"""Request 59: temp-form (vout 0x15) vertex programs that remove clipping and depth edge cases. Built from request
58's g5amt.gfx; only the vertex USC program at programs page +0x500 changes (and, for the A8 variants, the record
words through a8set.py).

  g5i    marker, then ALU positions of a triangle INSIDE the target: (-0.5,-0.5) (0.5,-0.5) (-0.5,0.5), z = 0.5, w = 1
  g5f    marker, then g5amt's full-target triangle (-1,-1) (3,-1) (-1,3) but z = 0.5 (isolates z = 0 on the near plane)
  g5iz   g5i with z = 0 (isolates clipping: inside triangle at the near plane)
Position bits: v = base + (i & 1) * dx, (i >> 1) * dy, computed with imul mod 2^32 (the request 58 ALU form):
  inside: base 0xBF000000 (-0.5), step 0x80000000 (0.5 - -0.5 in bits); full: base 0xBF800000, step 0x80C00000.
usage: g5w.py g5amt.gfx OUTDIR"""
import os
import struct
import sys

PROG_VS = 0x500
MARK_VA, MARK = 0x203FC0, 0x600D7E50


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


def shift_imm(dst, a, n, right=False):
    return [0x519E if right else 0x119A, (0 if right else 0x8000) | 0x0300 | 2 * dst, 0x0101 | a << 10, 0x0120,
            0x0101 | (n & 31) << 1, 0x0120, 0x14F4 if right else 0x14F0]


IADD, IMUL, AND = 0xA1, 0xA2, 0xC8


def alu2(op, dst, a, b):
    return [0x3199, 0x0300 | 2 * dst, 0x0100 | a << 2 | b << 10, op]


def store(reg, pair):
    return [4 << 11 | 0x0510, 0x0500 | reg << 1, 0x8100 | pair << 1, 0x4020]


def vout(src_half, slot, last):               # temp form (0x15), Orchard g5p_usc_vout(temp = true)
    if last:
        return bytes([0x5E, 0x15, src_half, 0xC1, slot, 0])
    if slot == 0 and src_half == 0:
        return bytes([0x1E, 0x14])
    if slot == 0:
        return bytes([0x1E, 0x15, src_half, 0])
    return bytes([0x1E, 0x15, src_half, 1, slot, 0])


def W(ws):
    return struct.pack(f'<{len(ws)}H', *ws)


MARKER = [shift_imm(1, 0, 2), mov_imm(2, MARK_VA), alu2(IADD, 2, 2, 1), mov_imm(3, 0), mov_imm(4, MARK),
          alu2(IADD, 4, 4, 0), store(4, 2)]


def alu_positions(base, step, z):
    return [mov_imm(1, 1), alu2(AND, 2, 0, 1), shift_imm(3, 0, 1, right=True), mov_imm(5, step),
            alu2(IMUL, 2, 2, 5), alu2(IMUL, 3, 3, 5), mov_imm(6, base), alu2(IADD, 4, 2, 6), alu2(IADD, 5, 3, 6),
            mov_imm(6, z), mov_imm(7, 0x3F800000)]


def program(parts):
    code = b''.join(W(w) for w in parts)
    code += vout(8, 0, False) + vout(10, 1, False) + vout(12, 2, False) + vout(14, 3, True)
    end = (len(code) + 2 + 63) // 64 * 64
    return code + W([0xC000] * ((end - len(code)) // 2)) + W([0x8000])


def check(base, step, z):
    out = []
    for i in range(3):
        f = lambda b: struct.unpack('<f', struct.pack('<I', b & 0xFFFFFFFF))[0]
        out.append((f(base + (i & 1) * step), f(base + (i >> 1) * step), f(z)))
    return out


def main():
    src, out = sys.argv[1], sys.argv[2]
    lines = open(src).read().splitlines()
    kv = {l.split(' ', 1)[0]: l.split(' ', 1)[1] for l in lines if ' ' in l}
    pg = bytearray.fromhex(kv['prog_hex'])
    os.makedirs(out, exist_ok=True)
    rows = []
    for name, base, step, z, why in (
            ('g5i', 0xBF000000, 0x80000000, 0x3F000000, 'temp-form vout; triangle inside the target, z = 0.5'),
            ('g5f', 0xBF800000, 0x80C00000, 0x3F000000, 'temp-form vout; full-target triangle, z = 0.5'),
            ('g5iz', 0xBF000000, 0x80000000, 0x00000000, 'temp-form vout; triangle inside the target, z = 0')):
        code = program(MARKER + alu_positions(base, step, z))
        p = bytearray(pg)
        p[PROG_VS:0xC00] = bytes(0xC00 - PROG_VS)
        p[PROG_VS:PROG_VS + len(code)] = code
        res = []
        for l in lines:
            k = l.split(' ', 1)[0]
            if k == 'name':
                l = f'name {name}'
            elif k == 'prog_hex':
                l = f'prog_hex {p.hex()}'
            elif k == 'change':
                continue
            res.append(l)
        res.insert(2, f'change {why}')
        open(f'{out}/{name}.gfx', 'w').write('\n'.join(res) + '\n')
        open(f'{out}/{name}.gfx.expect', 'w').write(open(src + '.expect').read())
        rows.append((name, check(base, step, z), code.hex()))
        print(name, check(base, step, z))
    with open(f'{out}/g5w-words.txt', 'w') as f:
        for name, v, h in rows:
            f.write(f'{name} vertices {v}\n{name} vertex USC ({len(h) // 2} bytes) at +0x500: {h}\n')


main()
