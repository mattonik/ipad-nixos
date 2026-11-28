#!/usr/bin/env python3
"""Request 41: an emulator for the A8 compute subset the library uses. It decodes the 16-bit words themselves
(instruction length from bit 8, fields as documented in ISA.md / g9p_isa.h), not the generator's notes, runs every
lane of every workgroup with a per-lane mask-stack counter (a lane runs while its counter is 0), and returns the
output page. The CDM/PDS side is modelled from the payload: binding (common dwords from the DMA), thread count,
workgroup count, local index in r0, workgroup ID in threadgroup word 0."""
import struct
import sys

M = 0xFFFFFFFF


def split(words):
    ins, cur = [], []
    for w in words:
        cur.append(w)
        if not w & 0x100:
            ins.append(cur)
            cur = []
    return ins


def mov_imm_value(ws):
    w0, w2, w3 = ws[0], ws[2], ws[3]
    v = (w2 >> 1) & 0x3F | ((w3 >> 1) & 7) << 6 | ((w0 >> 13) & 1) << 9 | ((w3 >> 4) & 1) << 10 | ((w3 >> 12) & 7) << 11
    v |= ((w3 >> 6) & 1) << 14 | ((w3 >> 7) & 1) << 15
    if w3 & 1:
        w4 = ws[4]
        v |= (w4 & 0xFF) << 16 | ((w3 >> 15) & 1) << 24 | ((w4 >> 9) & 0x7F) << 25
    return v


def jump_off(ws):
    w1, w2 = ws[1], ws[2]
    lo = (w1 & 0xFEFE) | (w1 & 1) << 8
    hi = (w2 & 0xFEFF) | ((w2 >> 9) & 1) << 8   # bits 16..31: bit 16 in bit 0 (Apple's A9 form), bit 24 = bit 25
    off = lo | hi << 16
    return off - (1 << 32) if off >> 31 else off


class Fail(Exception):
    pass


STAT={}
def run(payload_path, groups, threads, max_steps=2_000_000, out_words=None):
    STAT.clear(); STAT.update(loads=0, stores=0, back=0)
    kv = dict(l.split(None, 1) for l in open(payload_path).read().splitlines())
    img = bytearray(bytes.fromhex(kv['usc_hex'].strip()))
    stream = struct.unpack('<29I', bytes.fromhex(kv['stream_hex'].strip()))
    heap_va = int(kv['usc_va'], 0)
    out_va = int(kv['out_va'], 0)
    out = bytearray(struct.pack('<1024I', *([int(kv['out_init'], 0)] * 1024)))
    if out_words is not None:   # request 46: a multi-job chain keeps the previous job's output page
        out = bytearray(struct.pack('<1024I', *out_words))
    rd32 = lambda off: struct.unpack_from('<I', img, off)[0]
    # binding: data at K1 of record 0, code at K2: DOUTD src k -> common dwords (control word: dest << 13, dwords)
    bdata, bcode = stream[1] & ~0xF, stream[2]
    common = [0] * 64
    pc = bcode
    while True:
        w = rd32(pc)
        pc += 4
        if w == 0xD3000000:
            break
        ctrl = rd32(bdata + 4 * ((w >> 16) & 0xFF))
        src = rd32(bdata + 8 * ((w >> 8) & 0x1F)) | rd32(bdata + 8 * ((w >> 8) & 0x1F) + 4) << 32
        dest, n = (ctrl >> 13) & 0xFF, ctrl & 0xFFF
        for i in range(n):
            common[dest + i] = struct.unpack_from('<I', img, src - heap_va + 4 * i)[0]
    k0, kdata, kcode, wgx, k8 = stream[7], stream[8], stream[9], stream[10], stream[13]
    usc = rd32(kdata)
    assert wgx + 1 == groups and ((k8 >> 18) & 0x1FF) + 1 >= threads, (wgx, hex(k8))
    words = list(struct.unpack_from(f'<{(len(img) - usc) // 2}H', img, usc))
    ins, at, pos = [], {}, 0
    for i, w in enumerate(split(words)):
        at[pos] = i
        ins.append((pos, w))
        pos += 2 * len(w)
        if w == [0x8000]:
            break

    def mem(addr, store=None):
        if heap_va <= addr < heap_va + 0x1000:
            buf, o = img, addr - heap_va
        elif out_va <= addr < out_va + 0x1000:
            buf, o = out, addr - out_va
        else:
            raise Fail(f'access outside the mapped pages: {addr:#x}')
        if store is None:
            return struct.unpack_from('<I', buf, o)[0]
        struct.pack_into('<I', buf, o, store & M)

    for wg in range(groups):
        hw = (threads + 31) & ~31 if threads > 32 else threads
        R = [[0] * 32 for _ in range(hw)]
        for l in range(hw):
            R[l][0] = l
        C = [0] * hw          # mask-stack counters
        cond = [False] * hw
        i, steps = 0, 0
        while True:
            steps += 1
            if steps > max_steps:
                raise Fail('no end (loop?)')
            pos, w = ins[i]
            act = [l for l in range(hw) if C[l] == 0]
            w0 = w[0]
            nxt = i + 1
            if w == [0x8000]:
                break
            if w0 == 0xC000:
                pass
            elif w0 == 0x1181 and len(w) == 4:           # prologue: r0 <u count (common half)
                half = (w[1] & 0x7E) >> 1                # 0x81 | 2*half -> half
                cnt = common[half // 2] & 0xFFFF if half % 2 == 0 else common[half // 2] >> 16
                for l in range(hw):
                    cond[l] = R[l][0] < cnt
            elif w0 == 0x01C8:                            # push_init: lanes whose compare failed get 1
                for l in range(hw):
                    C[l] = 0 if cond[l] else 1
            elif w0 == 0x21C8:
                st = (w[1] & 0xFF) >> 1
                op = w[3]
                if op & 0x3F00 == 0x0600 and op & 0xFF == 0xD2:   # pop levels
                    n = op >> 14
                    for l in range(hw):
                        C[l] = max(0, C[l] - n)
                elif op in (0x46D1, 0x66D1):              # push_if
                    inv = op == 0x66D1
                    for l in range(hw):
                        C[l] = C[l] + 1 if C[l] else (0 if cond[l] != inv else 1)
                elif op == 0x46D4:                        # else
                    for l in range(hw):
                        C[l] = 1 if C[l] == 0 else 0 if C[l] == 1 else C[l]
                elif op == 0x86D0:                        # loop begin: two levels
                    for l in range(hw):
                        C[l] = C[l] + 2 if C[l] else 0
                elif op in (0x86D7, 0xA6D7):              # break lanes whose compare failed (passed)
                    passed = op == 0xA6D7
                    for l in act:
                        if cond[l] == passed:
                            C[l] = 2
                else:
                    raise Fail(f'stack op {op:#x} at +{pos:#x}')
            elif w0 in (0x0900, 0x0100, 0x0101):
                off = jump_off(w)
                tgt = pos + off
                take = (w0 == 0x0100) or (w0 == 0x0900 and not act) or (w0 == 0x0101 and act)
                if take:
                    if tgt not in at:
                        raise Fail(f'jump from +{pos:#x} to +{tgt:#x}: not an instruction')
                    nxt = at[tgt]
                    if tgt < pos: STAT['back'] += 1
            elif w0 in (0x0198, 0x2198) and len(w) == 6 and (w[2] & 0xFF) in range(0x81, 0x100) and w[3] & 0xFF00 == 0x4100:
                d = (w[1] & 0xFF) >> 1
                u = (w[2] >> 2) & 31 | ((w[3] >> 1) & 7) << 5
                for l in act:
                    R[l][d] = common[u]
            elif w0 in (0x0198, 0x2198):
                d = (w[1] & 0xFF) >> 1
                v = mov_imm_value(w)
                for l in act:
                    R[l][d] = v
            elif w0 in (0x3199,) and w[3] == 0x08A1:      # r[hi] = r[dst] + r[hi].hi
                d = (w[1] & 0xFF) >> 1
                a = (w[2] & 0x7E) >> 2
                bh = ((w[2] >> 8) & 0x7E) >> 1           # half index
                for l in act:
                    R[l][d] = (R[l][a] + (R[l][bh // 2] >> 16 if bh % 2 else R[l][bh // 2] & 0xFFFF)) & M
            elif w0 == 0x3199:
                d = (w[1] & 0xFF) >> 1
                a, b = (w[2] >> 2) & 31, (w[2] >> 10) & 31
                op = w[3] & 0xFF
                for l in act:
                    x, y = R[l][a], R[l][b]
                    R[l][d] = {0xA1: x + y, 0xA2: x * y, 0xC8: x & y, 0xCE: x | y, 0xC6: x ^ y,
                               0xFC: ((x - (1 << 32) if x >> 31 else x) >> (y & 31))}[op] & M
            elif w0 == 0x119D:                            # carry(s_u + r_idx) into the high half
                d = (w[1] & 0xFF) >> 1
                u = (w[2] >> 2) & 31
                idx = (w[2] >> 10) & 31
                for l in act:
                    R[l][d] = ((common[u] + R[l][idx]) >> 32) << 16
            elif w0 == 0x1199 and len(w) == 5:            # r = s_u + r_idx (uniform operand)
                d = (w[1] & 0xFF) >> 1
                u = (w[2] >> 2) & 31
                idx = (w[2] >> 10) & 31
                for l in act:
                    R[l][d] = (common[u] + R[l][idx]) & M
            elif w0 == 0x1199 and len(w) == 6:            # add immediate
                d = (w[1] & 0xFF) >> 1
                imm = (w[2] >> 1) & 0x3F
                src = (w[2] >> 10) & 31
                for l in act:
                    R[l][d] = (R[l][src] + imm) & M
            elif w0 in (0x119A, 0x519E):
                d = (w[1] & 0xFF) >> 1
                a = (w[2] >> 10) & 31
                n = (w[4] >> 1) & 31
                for l in act:
                    R[l][d] = (R[l][a] << n) & M if w0 == 0x119A else R[l][a] >> n
            elif w0 == 0x1181 and len(w) == 5:            # compare with an immediate
                reg = (w[1] >> 10) & 31
                imm = (w[1] >> 1) & 0x3F | ((w[2] >> 1) & 7) << 6
                cc = w[3] & 0xFF
                for l in act:
                    cond[l] = cmp(cc, R[l][reg], imm)
            elif w0 == 0x3181:
                a, b = (w[1] >> 2) & 31, (w[1] >> 10) & 31
                cc = w[2] & 0xFF
                for l in act:
                    cond[l] = cmp(cc, R[l][a], R[l][b])
            elif w0 == 0x399E:
                d = (w[1] & 0xFF) >> 1
                a, b = (w[2] >> 2) & 31, (w[2] >> 10) & 31
                c = (w[3] >> 2) & 31
                cc = w[4] & 0xFF
                for l in act:
                    cond[l] = cmp(cc, R[l][a], R[l][b])
                    if cond[l]:
                        R[l][d] = R[l][c]
            elif w0 == 0x21F8:
                d = (w[1] & 0xFF) >> 1
                s_ = (w[2] >> 2) & 31
                for l in act:
                    if not cond[l]:
                        R[l][d] = R[l][s_]
            elif w0 & 0x07FF == 0x0510:                  # A8 load/store
                reg = (w[1] & 0xFF) >> 1
                p = (w[2] & 0xFF) >> 1
                store = bool(w[2] & 0x8000)
                size = (w0 >> 11) & 0x1F
                for l in act:
                    a = R[l][p] | R[l][p + 1] << 32
                    if store:
                        STAT['stores'] += 1
                        mem(a, R[l][reg])
                    else:
                        STAT['loads'] += 1
                        R[l][reg] = mem(a)
                        if size == 5:                    # request 46: U32X2, two dwords into reg, reg + 1
                            R[l][reg + 1] = mem(a + 4)
            elif w == [0x004D]:
                pass
            elif w0 in (0xC330, 0xC310) and len(w) == 4:   # request 47: device memory fence (no effect in this model)
                pass
            elif w0 == 0x1516:
                d = w[1] >> 1
                for l in act:
                    R[l][d] = wg
            else:
                raise Fail(f'unknown instruction {" ".join(f"{x:04x}" for x in w)} at +{pos:#x}')
            i = nxt
    return list(struct.unpack('<1024I', out))


def cmp(cc, x, y):
    sx = x - (1 << 32) if x >> 31 else x
    sy = y - (1 << 32) if y >> 31 else y
    return {0xB6: x < y, 0xB7: x > y, 0xBD: x == y, 0xBE: sx < sy, 0xBF: sx > sy}[cc]


def expect(path):
    for line in open(path):
        if line.startswith('expect_hex'):
            b = bytes.fromhex(line.split()[1])
            return list(struct.unpack(f'<{len(b) // 4}I', b))


if __name__ == '__main__':
    d = sys.argv[1]
    for name, g, n in [x.split(':') for x in sys.argv[2:]]:
        g, n = int(g), int(n)
        try:
            got = run(f'{d}/{name}.payload', g, n)
            exp = expect(f'{d}/{name}.payload.expect')
            bad = [k for k, e in enumerate(exp) if e != 0xFFFFFFFF and got[k] != e]
            print(f'{name}: {"MATCH" if not bad else f"{len(bad)} words differ, first at {bad[0]}: {got[bad[0]]:#x} != {exp[bad[0]]:#x}"} ({len(exp)} words)')
        except Fail as e:
            print(f'{name}: {e}')
