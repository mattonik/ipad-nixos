#!/usr/bin/env python3
"""Request 58: vertex-program variants of request 57's g5.gfx (only the vertex USC program at programs page +0x500
changes; the VDM stream, PDS kick, PPP blocks and fragment side are g5's).

  g5m   marker first: [0x203FC0 + 4 * r0] = 0x600D7E50 + r0 (the compute output page, words 1008..1010), then g5's
        program (fetch x, y from +0xC00; z = 0, w = 1; vout register form)
  g5a   ALU only, no memory access: x = -1.0 + (i & 1) * (3.0 - -1.0), y = -1.0 + (i >> 1) * (3.0 - -1.0) as bit
        patterns (imul by 0x80C00000 mod 2^32), z = 0, w = 1.0; vertex 0 (-1,-1), 1 (3,-1), 2 (-1,3)
  g5am  marker, then g5a
  g5amt g5am with the vout temp form
Encodings: the A8 forms of the request 36-51 compute library (shift, mov_imm, iadd, and, imul, U32 load/store,
wait; all J81-tested in compute), g5p_usc_vout (Orchard g5p_usc.c).
usage: g5var.py g5.gfx OUTDIR"""
import os
import struct
import sys

PROG_VS = 0x500
VTX_VA_LO = 0x1C00                 # 0x3_00001C00, the g5 vertex data
MARK_VA = 0x203FC0                 # compute output page (VA 0x203000) word 1008
MARK = 0x600D7E50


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


def add_imm(dst, src, imm):
    return [0x1199, 0x0300 | 2 * dst, 0x0101 | imm << 1 | src << 10, 0x0120, 0x09A1, 0x0070]


def mem(store, reg, pair):
    return [4 << 11 | 0x0510, 0x0500 | reg << 1, (0x8100 if store else 0x0100) | pair << 1, 0x4020 if store else 0x0020]


WAIT = [0x004D]


def vout(src_half, slot, temp, last):
    b1 = 0x15 if temp else 0x11
    if last:
        raw = [0x5E, b1, src_half, 0xC1, slot, 0]
    elif slot == 0 and src_half == 0:
        raw = [0x1E, 0x14 if temp else 0x10]
    elif slot == 0:
        raw = [0x1E, b1, src_half, 0]
    else:
        raw = [0x1E, b1, src_half, 1, slot, 0]
    return bytes(raw)


def W(ws):
    return struct.pack(f'<{len(ws)}H', *ws)


MARKER = [shift_imm(1, 0, 2), mov_imm(2, MARK_VA), alu2(IADD, 2, 2, 1), mov_imm(3, 0), mov_imm(4, MARK),
          alu2(IADD, 4, 4, 0), mem(True, 4, 2)]
FETCH = [shift_imm(1, 0, 3), mov_imm(2, VTX_VA_LO), alu2(IADD, 2, 2, 1), mov_imm(3, 3), mem(False, 4, 2), WAIT,
         add_imm(2, 2, 4), mem(False, 5, 2), WAIT, mov_imm(6, 0), mov_imm(7, 0x3F800000)]
ALU = [mov_imm(1, 1), alu2(AND, 2, 0, 1), shift_imm(3, 0, 1, right=True), mov_imm(5, 0x80C00000),
       alu2(IMUL, 2, 2, 5), alu2(IMUL, 3, 3, 5), mov_imm(6, 0xBF800000), alu2(IADD, 4, 2, 6), alu2(IADD, 5, 3, 6),
       mov_imm(6, 0), mov_imm(7, 0x3F800000)]


def program(parts, temp):
    code = b''.join(W(w) for w in parts)
    code += vout(8, 0, temp, False) + vout(10, 1, temp, False) + vout(12, 2, temp, False) + vout(14, 3, temp, True)
    end = (len(code) + 2 + 63) // 64 * 64
    return code + W([0xC000] * ((end - len(code)) // 2)) + W([0x8000])


def main():
    base, out = sys.argv[1], sys.argv[2]
    lines = open(base).read().splitlines()
    kv = {l.split(' ', 1)[0]: l.split(' ', 1)[1] for l in lines if ' ' in l}
    pg = bytearray.fromhex(kv['prog_hex'])
    old_end = pg.index(b'\x00\x80', PROG_VS) + 2
    os.makedirs(out, exist_ok=True)
    rows = []
    for name, parts, temp, why in (
            ('g5m', MARKER + FETCH, False, 'vertex marker at compute output page words 1008+i, then the g5 program'),
            ('g5a', ALU, False, 'ALU-only vertex positions from the index, no memory access'),
            ('g5am', MARKER + ALU, False, 'marker, then the ALU-only positions'),
            ('g5amt', MARKER + ALU, True, 'g5am with the vout temp form')):
        code = program(parts, temp)
        assert PROG_VS + len(code) <= 0xC00
        p = bytearray(pg)
        p[PROG_VS:old_end] = bytes(old_end - PROG_VS)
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
        open(f'{out}/{name}.gfx.expect', 'w').write(
            '# vertex-task probe: compute output page words 1008..1010 = 0x600D7E50..52 if three vertex tasks ran '
            '(marker variants); region headers/TPC/PM pool change if the triangle was binned; target green if drawn\n'
            + open(base + '.expect').read())
        rows.append((name, len(code), code.hex()))
        print(name, len(code))
    with open(f'{out}/g5var-words.txt', 'w') as f:
        for name, n, h in rows:
            f.write(f'{name} vertex USC ({n} bytes) at programs page +0x500: {h}\n')


main()
