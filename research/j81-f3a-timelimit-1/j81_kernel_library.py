#!/usr/bin/env python3
"""J81 (A8X) compute kernel library, request 36 (request 37: + lid4b2, ldk6_outpg; request 38: + ldcombo4, vaddgid4x64, cfcombo32; request 40: + forms32, lim48r16, saxpy256, matmul16, mandel32; request 41: + the ladder and kernel offsets): USC kernels, PDS programs and CDM streams.

usage:
  j81_kernel_library.py list                       print the tests in their safe order
  j81_kernel_library.py dump TEST                  print every word with its byte offset and meaning
  j81_kernel_library.py payload TEST OUT_FILE      write a payload file in j81_j2c_payload.py's format
  j81_kernel_library.py grid                       print the encoder grid (to diff against Orchard's C encoders)

Encodings are transcribed (not copied as binaries) from public MIT sources:
  OrchardLinux/mesa 7df85604e5 src/imagination/g9p/g9p_isa.h (the A8 forms behind g5p_usc_g4p),
  src/imagination/g5p/g5p_cdm.h, src/imagination/vulkan/pvr_arch_g5p_compute.c;
  OrchardLinux/gpu e03c572de2 tools/a10/tools/isa/g9p.py and gen-tests.py (the A10 forms and test shapes).
Constants that Orchard quotes from Apple's A8 output are small field values (e.g. the store 2510 0504 8100 4020).

Heap layout (VA 0x3_00000000, the A8's single PDS/USC execution base, offsets below are from it):
  +0x040 empty USC kernel (66 bytes)          +0x100 end-of-pass PDS data   +0x120 end-of-pass PDS code
  +0x140 fence PDS data (zero)                +0x160 fence PDS code
  +0x180 binding PDS data (<= 16 dwords)      +0x1c0 binding PDS code (<= 8 words)
  +0x1e0 kernel PDS data (4 dwords)           +0x200 kernel PDS code (<= 8 words)
  +0x240 argument table (u64 buffer VAs)      +0x280 thread-count block {N | N << 16, 0, 0, 0} (own 64-byte line)
  +0x300 the test kernel (USC code, 64-byte aligned, up to +0x800)
  +0x800 input A (0x400 bytes)                +0xc00 input B (0x400 bytes)     image size 0x1000
Output: the page at OUT_VA (0x203000), every word pre-filled with SENTINEL.
"""
import struct
import sys

HEAP_VA = 0x300000000
OUT_VA = 0x203000
SENTINEL = 0xDEAD0001

OFF = dict(empty=0x040, eop_data=0x100, eop_code=0x120, fence_data=0x140, fence_code=0x160,
           bind_data=0x180, bind_code=0x1C0, kdata=0x1E0, kcode=0x200, args=0x240, count=0x280,
           kernel=0x300, in_a=0x800, in_b=0xC00, size=0x1000)

# ---------------------------------------------------------------- USC encoders (A8 compute forms)
# Each returns one instruction as a list of 16-bit words. Register numbers are 32-bit registers.


def prologue(nbuf, common):
    """Program entry: compare r0 (local index) with the thread count at common dword 2*nbuf, disable lanes past it.
    The A8 clears W1 bit 15 when the kernel record has a common store (it reads the workgroup ID)."""
    return [0x1181, (0x0181 if common else 0x8181) | 2 * (4 * nbuf), 0x4100, 0xACB7]


def push_init(st):
    return [0x01C8, 0x0300 | 2 * st, 0x0101, 0x0120, 0x46D1]


def pop_final(st):
    """The program's last stack operation (g9p_pop: last-read bit 7 set)."""
    return [0x21C8, 0x0300 | 2 * st, 0x0180 | st << 2, 0x46D2]


def pop_levels(st, levels):
    """An intermediate pop, A9/A8 compute rule (a9_stack): no last-read bit."""
    return [0x21C8, 0x0300 | 2 * st, 0x0100 | st << 2, 0x0600 | 0xD2 | levels << 14]


def push_if(st, invert=False):
    return [0x21C8, 0x0300 | 2 * st, 0x0100 | st << 2, 0x46D1 | invert << 13]


def else_(st):
    return [0x21C8, 0x0300 | 2 * st, 0x0100 | st << 2, 0x46D4]


def loop_begin(st):
    return [0x21C8, 0x0300 | 2 * st, 0x0100 | st << 2, 0x86D0]


def loop_break(st, when_true):
    return [0x21C8, 0x0300 | 2 * st, 0x0100 | st << 2, 0x86D7 | when_true << 13]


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
    """dst = common-store dword u (Apple's A8 common-store move)."""
    return [0x0198, 0x0300 | 2 * dst, 0x0181 | (u & 31) << 2, 0x4100 | ((u >> 5) & 7) << 1, 0x0154, 0x0038]


def shift_imm(dst, a, n, right=False):
    """dst = a << n (or >> n, logical): the A8's literal shift."""
    return [0x519E if right else 0x119A, (0 if right else 0x8000) | 0x0300 | 2 * dst, 0x0101 | a << 10, 0x0120,
            0x0101 | (n & 31) << 1, 0x0120, 0x14F4 if right else 0x14F0]


def srcs(a, b, kill):
    return 0x0100 | a << 2 | b << 10 | (0x8080 if kill else 0)


IADD, IMUL, ISUB, AND, OR, XOR = 0xA1, 0xA2, 0xA5, 0xC8, 0xCE, 0xC6
ULT, UGT, EQ, SLT, SGT = 0xB6, 0xB7, 0xBD, 0xBE, 0xBF


def alu2(op, dst, a, b, kill=False):
    return [0x3199, 0x0300 | 2 * dst, srcs(a, b, kill), op]


def add_imm(dst, src, imm):
    assert 0 <= imm < 0x40 and src < 16
    return [0x1199, 0x0300 | 2 * dst, 0x0101 | imm << 1 | src << 10, 0x0120, 0x09A1, 0x0070]


def cmp_imm(cond, reg, imm):
    assert 0 <= imm < 0x400 and reg < 16
    return [0x1181 | ((imm >> 9) & 1) << 13, 0x0101 | (imm & 0x3F) << 1 | reg << 10,
            0x0120 | ((imm >> 6) & 7) << 1, 0xA100 | cond, 0x0070]


ISHR = 0xFC


def sel(cond, dst, a, b, c):
    """dst = c where (a COND b) (Mesa g9p_sel, no last-use bits); follow with movf for the other lanes."""
    return [0x399E, 0x0300 | 2 * dst, srcs(a, b, False), 0x0180 | c << 2, 0x6000 | cond]


def movf(dst, d):
    """dst = d where the preceding sel's compare failed (Mesa g9p_movf)."""
    return [0x21F8, 0x0300 | 2 * dst, 0x0180 | d << 2, 0x0154, 0x0038]


def cmp_reg(cond, a, b):
    return [0x3181, srcs(a, b, False), 0xA000 | cond]


def addr(dst, u, idx, kill=False):
    """r[dst]:r[dst+1] = (common dwords u, u+1) + r[idx] (32-bit byte offset), the A8 carry build, 4 instructions."""
    hi = dst + 1
    assert idx not in (dst, hi) and idx < 16 and hi < 16
    ue, u1e = 0x4100 | ((u >> 5) & 7) << 1, 0x4100 | (((u + 1) >> 5) & 7) << 1
    return [[0x119D, 0x0300 | 2 * hi, 0x0101 | (u & 31) << 2 | idx << 10, ue, 0x00A5],
            [0x0198, 0x0300 | 2 * dst, 0x0181 | ((u + 1) & 31) << 2, u1e, 0x0154, 0x0038],
            [0x3199, 0x0300 | 2 * hi, (0x81 | (2 * hi + 1) << 1) << 8 | 0x80 | (2 * dst) << 1, 0x08A1],
            [0x1199, 0x0300 | 2 * dst, 0x0181 | (u & 31) << 2 | idx << 10 | (0x8000 if kill else 0), ue, IADD]]


U8, U16, U32, U32X2 = 1, 2, 4, 5


def mem(store, size, reg, pair):
    """The A8 compute load/store through the address pair r[pair]:r[pair+1]."""
    return [size << 11 | 0x0510, 0x0500 | reg << 1, (0x8100 if store else 0x0100) | pair << 1, 0x4020 if store else 0x0020]


WAIT = [0x004D]


def tg_load(dst):
    """dst = threadgroup word 0 (workgroup ID x, written by the kernel task's PDS); follow with WAIT."""
    return [0x1516, 2 * dst]


def jump(op, off):
    off &= 0xFFFFFFFF
    return [op, (off & 0xFEFE) | 0x0100 | (off >> 8 & 1), (off >> 16 & 0xFEFE) | (off >> 24 & 1)]


JMP, JMP_NONE, JMP_ANY = 0x0100, 0x0900, 0x0101

# ---------------------------------------------------------------- assembler


def assemble(items):
    """items: (note, words) | 'label' | (note, op, 'label'). The label 'end' is the end word at the next 64-byte
    boundary after the last instruction. Returns [(byte offset, words, note)] including padding and the end word."""
    def size(it):
        return 0 if isinstance(it, str) else 6 if len(it) == 3 else 2 * len(it[1])
    pos, at = 0, {}
    for it in items:
        if isinstance(it, str):
            at[it] = pos
        pos += size(it)
    at['end'] = (pos + 63) // 64 * 64
    out, pos = [], 0
    for it in items:
        if isinstance(it, str):
            continue
        if len(it) == 3:
            note, op, label = it
            words = jump(op, at[label] - pos)
            note = f"{note} (to +{at[label]:#x})"
        else:
            note, words = it
        out.append((pos, words, note))
        pos += 2 * len(words)
    if at['end'] > pos:
        out.append((pos, [0xC000] * ((at['end'] - pos) // 2), 'padding'))
    out.append((at['end'], [0x8000], 'end'))
    return out


def flat(listing):
    return [w for _, ws, _ in listing for w in ws]


def code_bytes(listing):
    return struct.pack(f"<{len(flat(listing))}H", *flat(listing))


def address(dst, u, idx, what):
    return [(f"{what}: r{dst + 1} = carry(s{u} + r{idx}) (result's high half)", a) if i == 0 else
            (f"{what}: r{dst} = s{u + 1}", a) if i == 1 else
            (f"{what}: r{dst + 1} = r{dst} + r{dst + 1}.hi", a) if i == 2 else
            (f"{what}: r{dst} = s{u} + r{idx}", a) for i, a in enumerate(addr(dst, u, idx))]


def store_tail(data, pair, st):
    st_ins = mem(True, U32, data, pair)
    return [(f"skip the store when no lane is active", jump(JMP_NONE, 2 * (3 + len(st_ins)))),
            (f"store r{data} -> [r{pair}:r{pair + 1}]", st_ins),
            (f"epilogue: pop the mask stack r{st} (last-read)", pop_final(st)),
            ("jump to the end word", JMP, 'end')]


def log2(n):
    assert n & (n - 1) == 0 and n > 0, "power of two"
    return n.bit_length() - 1

# ---------------------------------------------------------------- kernels


def k_store1(imm=0xCAFE0001):
    """Request 34/35 store kernel, the run-99 regression: out[0] = imm (one buffer)."""
    return [("prologue (thread count at dword 2)", prologue(1, False)), ("start the mask stack in r3", push_init(3)),
            ("r0 = s0 (out low)", mov_cs(0, 0)), ("r1 = s1 (out high)", mov_cs(1, 1)), (f"r2 = {imm:#x}", mov_imm(2, imm)),
            *store_tail(2, 0, 3)], 4


def k_lid(_n=None):
    """out[i] = i, one workgroup (plain launch: r0 = local index)."""
    st = 4
    return [("prologue (thread count at dword 2)", prologue(1, False)), (f"start the mask stack in r{st}", push_init(st)),
            ("r1 = r0 << 2 (byte offset)", shift_imm(1, 0, 2)), *address(2, 0, 1, "out + r1"),
            *store_tail(0, 2, st)], 5


def k_lid_b2(_n=None):
    """out[i] = i with two buffers bound (buffer 0 unused, out = buffer 1 at dwords 2-3, count at dword 4): the
    three-transfer binding and the 8191 prologue without a load."""
    st = 4
    return [("prologue (thread count at dword 4)", prologue(2, False)), (f"start the mask stack in r{st}", push_init(st)),
            ("r1 = r0 << 2 (byte offset)", shift_imm(1, 0, 2)), *address(2, 2, 1, "out + r1"),
            *store_tail(0, 2, st)], 5


def k_gid(n):
    """out[wg*N + i] = wg*N + i (workgroup ID from threadgroup word 0)."""
    st = 6
    return [("prologue, common-store form (thread count at dword 2)", prologue(1, True)),
            (f"start the mask stack in r{st}", push_init(st)),
            ("r1 = threadgroup word 0 (workgroup ID x)", tg_load(1)), ("wait for the load", WAIT),
            (f"r1 = r1 << {log2(n)} (wg * N)", shift_imm(1, 1, log2(n))), ("r1 = r1 + r0 (global index)", alu2(IADD, 1, 1, 0)),
            ("r2 = r1 << 2 (byte offset)", shift_imm(2, 1, 2)), *address(4, 0, 2, "out + r2"),
            *store_tail(1, 4, st)], 7


def k_ldcopy(_n=None):
    """out[i] = in[i] (in: dwords 0-1, out: dwords 2-3)."""
    st = 6
    return [("prologue (thread count at dword 4)", prologue(2, False)), (f"start the mask stack in r{st}", push_init(st)),
            ("r1 = r0 << 2", shift_imm(1, 0, 2)), *address(2, 0, 1, "in + r1"),
            ("load r4 <- [r2:r3]", mem(False, U32, 4, 2)), ("wait for the load", WAIT),
            *address(2, 2, 1, "out + r1"), *store_tail(4, 2, st)], 7


def k_ldk(k):
    """out[i] = in[i] + k: k < 64 uses the add-immediate form, else a move-immediate and a register add."""
    st = 6
    body = [("prologue (thread count at dword 4)", prologue(2, False)), (f"start the mask stack in r{st}", push_init(st)),
            ("r1 = r0 << 2", shift_imm(1, 0, 2)), *address(2, 0, 1, "in + r1"),
            ("load r4 <- [r2:r3]", mem(False, U32, 4, 2)), ("wait for the load", WAIT)]
    if k < 0x40:
        body.append((f"r4 = r4 + {k:#x} (add immediate)", add_imm(4, 4, k)))
    else:
        body += [(f"r5 = {k:#x}", mov_imm(5, k)), ("r4 = r4 + r5 (last use of both)", alu2(IADD, 4, 4, 5, True))]
    return body + [*address(2, 2, 1, "out + r1"), *store_tail(4, 2, st)], 7


def k_vadd(n, wgid=True):
    """c[g] = a[g] + b[g], g = wg*N + i (a: dwords 0-1, b: 2-3, c: 4-5, thread count at dword 6)."""
    st = 7
    body = [(f"prologue{', common-store form' if wgid else ''} (thread count at dword 6)", prologue(3, wgid)),
            (f"start the mask stack in r{st}", push_init(st))]
    if wgid:
        body += [("r1 = threadgroup word 0 (workgroup ID x)", tg_load(1)), ("wait for the load", WAIT),
                 (f"r1 = r1 << {log2(n)} (wg * N)", shift_imm(1, 1, log2(n))), ("r1 = r1 + r0 (global index)", alu2(IADD, 1, 1, 0)),
                 ("r2 = r1 << 2 (byte offset)", shift_imm(2, 1, 2))]
    else:
        body += [("r2 = r0 << 2 (byte offset)", shift_imm(2, 0, 2))]
    body += [*address(4, 0, 2, "a + r2"), ("load r3 <- [r4:r5]", mem(False, U32, 3, 4)), ("wait for the load", WAIT),
             *address(4, 2, 2, "b + r2"), ("load r6 <- [r4:r5]", mem(False, U32, 6, 4)), ("wait for the load", WAIT),
             ("r3 = r3 + r6 (last use of both)", alu2(IADD, 3, 3, 6, True)), *address(4, 4, 2, "c + r2"),
             *store_tail(3, 4, st)]
    return body, 8


def k_loop(count, divergent=False):
    """out[i] = number of loop iterations: count (uniform) or (i & 3) + 1 (divergent: lanes leave at different
    iterations). The A10 countdown shape (gen-tests.py), with the compiler's exit jump after the break."""
    st = 7
    body = [("prologue (thread count at dword 2)", prologue(1, False)), (f"start the mask stack in r{st}", push_init(st)),
            ("r1 = r0 << 2", shift_imm(1, 0, 2)), *address(2, 0, 1, "out + r1")]
    if divergent:
        body += [("r4 = 3", mov_imm(4, 3)), ("r4 = r0 & r4", alu2(AND, 4, 0, 4)), ("r4 = r4 + 1 (count)", add_imm(4, 4, 1))]
    else:
        body += [(f"r4 = {count} (count)", mov_imm(4, count))]
    body += [("r5 = 0 (iterations)", mov_imm(5, 0)), ("r6 = 0xffffffff (-1: no register subtract on the A8)", mov_imm(6, 0xFFFFFFFF)),
             ("loop start: two mask levels", loop_begin(st)), 'body',
             ("r5 = r5 + 1", add_imm(5, 5, 1)), ("r4 = r4 + r6 (count - 1)", alu2(IADD, 4, 4, 6)),
             ("compare r4 >u 0", cmp_imm(UGT, 4, 0)), ("break the lanes whose compare failed (r4 == 0)", loop_break(st, False)),
             ("leave when no lane is left", JMP_NONE, 'after'), ("back to the body while any lane is active", JMP_ANY, 'body'),
             'after', ("after the loop: pop both levels (no last-read)", pop_levels(st, 2)),
             *store_tail(5, 2, st)]
    return body, 8


def k_condodd(_n=None):
    """if (i & 1) out[i] = i (the compiler's if/else shape with an empty else)."""
    st = 6
    st_ins = mem(True, U32, 0, 2)
    return [("prologue (thread count at dword 2)", prologue(1, False)), (f"start the mask stack in r{st}", push_init(st)),
            ("r1 = r0 << 2", shift_imm(1, 0, 2)), *address(2, 0, 1, "out + r1"),
            ("r4 = 1", mov_imm(4, 1)), ("r4 = r0 & r4", alu2(AND, 4, 0, 4)), ("compare r4 == 1", cmp_imm(EQ, 4, 1)),
            ("push: disable the lanes whose compare failed", push_if(st)), ("to the else when no lane is active", JMP_NONE, 'else'),
            ("store r0 -> [r2:r3]", st_ins), 'else', ("else: flip the lanes", else_(st)),
            ("to the pop when no lane is active", JMP_NONE, 'pop'), 'pop', ("pop the if level (no last-read)", pop_levels(st, 1)),
            (f"epilogue: pop the mask stack r{st} (last-read)", pop_final(st)), ("jump to the end word", JMP, 'end')], 7


def k_carry(_n=None):
    """out[0] = 0xc0ffee01 through base 0xffffffff_ffffff00 + offset 0x203100: lands on 0x203000 only if the carry
    reaches the high word (wraps to 0). Argument table entry 0 = 0xffffffffffffff00 instead of the output VA."""
    st = 4
    return [("prologue (thread count at dword 2)", prologue(1, False)), (f"start the mask stack in r{st}", push_init(st)),
            ("r1 = 0x203100 (offset)", mov_imm(1, 0x203100)), *address(2, 0, 1, "base + r1"),
            ("r0 = 0xc0ffee01", mov_imm(0, 0xC0FFEE01)), *store_tail(0, 2, st)], 5


def k_wgidraw(_n=None):
    """out[i] = workgroup ID (every group writes the same N slots: any non-zero value proves the ID arrives)."""
    st = 4
    return [("prologue, common-store form (thread count at dword 2)", prologue(1, True)),
            (f"start the mask stack in r{st}", push_init(st)),
            ("r5 = threadgroup word 0 (workgroup ID x)", tg_load(5)), ("wait for the load", WAIT),
            ("r1 = r0 << 2", shift_imm(1, 0, 2)), *address(2, 0, 1, "out + r1"), *store_tail(5, 2, st)], 6


def k_reg(r, alloc):
    """out[i] = 0x5a5a0000 | r through register r (r >= 5); the record allocates `alloc` registers."""
    st = 4
    return [("prologue (thread count at dword 2)", prologue(1, False)), (f"start the mask stack in r{st}", push_init(st)),
            ("r1 = r0 << 2", shift_imm(1, 0, 2)), *address(2, 0, 1, "out + r1"),
            (f"r{r} = {0x5A5A0000 | r:#x}", mov_imm(r, 0x5A5A0000 | r)), *store_tail(r, 2, st)], alloc


def k_ldcombo(_n=None):
    """Four results in one dispatch, no branches (request 38): out[i] = i (two-buffer binding), out[N+i] = in[i] (the load),
    out[2N+i] = in[i] + 0x2a (add immediate), out[3N+i] = in[i] + 0x01008000 (register add). The region offsets come
    from a move-immediate and the register add (Orchard's compute64k uses it), so a broken add-immediate spoils only
    region 2. N = 4: regions 16 bytes apart."""
    st = 7
    n = 4
    body = [("prologue (thread count at dword 4)", prologue(2, False)), (f"start the mask stack in r{st}", push_init(st)),
            ("r1 = r0 << 2", shift_imm(1, 0, 2)),
            *address(2, 2, 1, "out + r1"), ("region 0: store r0 (local ID)", mem(True, U32, 0, 2)),
            *address(2, 0, 1, "in + r1"), ("load r4 <- [r2:r3]", mem(False, U32, 4, 2)), ("wait for the load", WAIT)]
    for k, what in ((1, None), (2, 'imm'), (3, 'reg')):
        body += [(f"r5 = {4 * n * k:#x} (region {k} offset)", mov_imm(5, 4 * n * k)), (f"r6 = r1 + r5", alu2(IADD, 6, 1, 5))]
        if what == 'imm':
            body += [("r5 = r4 + 0x2a (add immediate)", add_imm(5, 4, 0x2A))]
        elif what == 'reg':
            body += [("r5 = 0x01008000", mov_imm(5, 0x01008000)), ("r5 = r4 + r5", alu2(IADD, 5, 4, 5))]
        body += [*address(2, 2, 6, f"out + r6 (region {k})"),
                 (f"region {k}: store r{4 if what is None else 5}", mem(True, U32, 4 if what is None else 5, 2))]
    body += [(f"epilogue: pop the mask stack r{st} (last-read)", pop_final(st)), ("jump to the end word", JMP, 'end')]
    return body, 8


def k_vaddgid(n):
    """c[g] = a[g] + b[g] and c[G*N + g] = g in one dispatch (request 38): region 1 (the workgroup-ID launch, no load)
    is stored first, so a load failure still leaves it. G = 4 (region 1 offset 4 * 256 bytes for N = 64)."""
    st = 7
    g_total = 4 * n
    return [("prologue, common-store form (thread count at dword 6)", prologue(3, True)), (f"start the mask stack in r{st}", push_init(st)),
            ("r1 = threadgroup word 0 (workgroup ID x)", tg_load(1)), ("wait for the load", WAIT),
            (f"r1 = r1 << {log2(n)} (wg * N)", shift_imm(1, 1, log2(n))), ("r1 = r1 + r0 (global index)", alu2(IADD, 1, 1, 0)),
            ("r2 = r1 << 2 (byte offset)", shift_imm(2, 1, 2)),
            ("skip the stores when no lane is active", JMP_NONE, 'epi'),
            (f"r3 = {4 * g_total:#x} (region 1 offset)", mov_imm(3, 4 * g_total)), ("r3 = r2 + r3", alu2(IADD, 3, 2, 3)),
            *address(4, 4, 3, "c + r3 (region 1)"), ("region 1: store r1 (global index)", mem(True, U32, 1, 4)),
            *address(4, 0, 2, "a + r2"), ("load r3 <- [r4:r5]", mem(False, U32, 3, 4)), ("wait for the load", WAIT),
            *address(4, 2, 2, "b + r2"), ("load r6 <- [r4:r5]", mem(False, U32, 6, 4)), ("wait for the load", WAIT),
            ("r3 = r3 + r6 (last use of both)", alu2(IADD, 3, 3, 6, True)), *address(4, 4, 2, "c + r2 (region 0)"),
            ("region 0: store r3 (a + b)", mem(True, U32, 3, 4)),
            'epi', (f"epilogue: pop the mask stack r{st} (last-read)", pop_final(st)), ("jump to the end word", JMP, 'end')], 8


def k_cfcombo(_n=None):
    """if (i & 1) out[i] = i, then a uniform loop of 5 stored at out[32 + i] (request 38): the branch result is in
    memory before the loop runs, so a loop hang still leaves region 0 for a post-mortem read (if the readback runs)."""
    st = 7
    return [("prologue (thread count at dword 2)", prologue(1, False)), (f"start the mask stack in r{st}", push_init(st)),
            ("r1 = r0 << 2", shift_imm(1, 0, 2)), *address(2, 0, 1, "out + r1"),
            ("r4 = 1", mov_imm(4, 1)), ("r4 = r0 & r4", alu2(AND, 4, 0, 4)), ("compare r4 == 1", cmp_imm(EQ, 4, 1)),
            ("push: disable the lanes whose compare failed", push_if(st)), ("to the else when no lane is active", JMP_NONE, 'else'),
            ("region 0: store r0 (odd lanes)", mem(True, U32, 0, 2)), 'else', ("else: flip the lanes", else_(st)),
            ("to the pop when no lane is active", JMP_NONE, 'pop'), 'pop', ("pop the if level (no last-read)", pop_levels(st, 1)),
            ("r4 = 5 (count)", mov_imm(4, 5)), ("r5 = 0 (iterations)", mov_imm(5, 0)), ("r6 = 0xffffffff", mov_imm(6, 0xFFFFFFFF)),
            ("loop start: two mask levels", loop_begin(st)), 'body',
            ("r5 = r5 + 1", add_imm(5, 5, 1)), ("r4 = r4 + r6 (count - 1)", alu2(IADD, 4, 4, 6)),
            ("compare r4 >u 0", cmp_imm(UGT, 4, 0)), ("break the lanes whose compare failed", loop_break(st, False)),
            ("leave when no lane is left", JMP_NONE, 'after'), ("back to the body while any lane is active", JMP_ANY, 'body'),
            'after', ("after the loop: pop both levels (no last-read)", pop_levels(st, 2)),
            ("r4 = 0x80 (region 1 offset, 32 words)", mov_imm(4, 0x80)), ("r6 = r1 + r4", alu2(IADD, 6, 1, 4)),
            *address(2, 0, 6, "out + r6 (region 1)"),
            ("skip the store when no lane is active", JMP_NONE, 'epi'), ("region 1: store r5 (iterations)", mem(True, U32, 5, 2)),
            'epi', (f"epilogue: pop the mask stack r{st} (last-read)", pop_final(st)), ("jump to the end word", JMP, 'end')], 8


def select_mesa(st, cond, dst, a, b, x, y, what):
    """dst = (a COND b) ? x : y as Orchard's compute compiler builds it (g9p_compile.c emit_select): a move of y,
    the register compare, a push, a move of x, an intermediate pop."""
    return [(f"{what}: r{dst} = r{y}", add_imm(dst, y, 0)), (f"{what}: compare r{a}, r{b}", cmp_reg(cond, a, b)),
            (f"{what}: push (lanes where the compare holds)", push_if(st)), (f"{what}: r{dst} = r{x}", add_imm(dst, x, 0)),
            (f"{what}: pop the level (no last-read)", pop_levels(st, 1))]


def store_region(k, val, st, words=32):
    """out[k * words + i] = r[val]: r1 = r0 << 2, r6 = r1 + region offset, address, store (r2:r3 pair, r5 temp)."""
    return [(f"r1 = r0 << 2", shift_imm(1, 0, 2)), (f"r5 = {4 * words * k:#x} (region {k} offset)", mov_imm(5, 4 * words * k)),
            ("r6 = r1 + r5", alu2(IADD, 6, 1, 5)), *address(2, 0, 6, f"out + r6 (region {k})"),
            (f"region {k}: store r{val}", mem(True, U32, val, 2))]


def k_forms(_n=None):
    """Request 40 forms test, 32 lanes, one region of 32 words per form, no branches but Mesa's select:
    0 imul, 1 logical shift right (literal), 2 arithmetic shift right by the bias trick, 3 Mesa's register ishr,
    4 signed compare select (cmp_reg SLT), 5 unsigned min (cmp_reg ULT), 6 the sel/movf instruction pair (SLT)."""
    st = 7
    b = [("prologue (thread count at dword 2)", prologue(1, False)), (f"start the mask stack in r{st}", push_init(st))]
    # 0: imul
    b += [("r5 = 0x101", mov_imm(5, 0x101)), ("r4 = r0 + r5", alu2(IADD, 4, 0, 5)),
          ("r5 = 0x01000193", mov_imm(5, 0x01000193)), ("r4 = r4 * r5 (imul)", alu2(IMUL, 4, 4, 5))] + store_region(0, 4, st)
    # 1: lsr literal
    b += [("r4 = 0xf0000000", mov_imm(4, 0xF0000000)), ("r5 = r0 << 8", shift_imm(5, 0, 8)), ("r4 = r4 + r5", alu2(IADD, 4, 4, 5)),
          ("r4 = r4 >> 12 (logical, literal)", shift_imm(4, 4, 12, right=True))] + store_region(1, 4, st)
    # 2: asr by the bias trick: x = (i - 16) * 0x1234; floor(x / 4096)
    xseq = [("r5 = 0xfffffff0", mov_imm(5, 0xFFFFFFF0)), ("r4 = r0 + r5 (i - 16)", alu2(IADD, 4, 0, 5)),
            ("r5 = 0x1234", mov_imm(5, 0x1234)), ("r4 = r4 * r5 (x)", alu2(IMUL, 4, 4, 5))]
    b += xseq + [("r5 = 0x80000000 (bias)", mov_imm(5, 0x80000000)), ("r4 = r4 + r5", alu2(IADD, 4, 4, 5)),
                 ("r4 = r4 >> 12 (logical)", shift_imm(4, 4, 12, right=True)), ("r5 = 0xfff80000 (-2^19)", mov_imm(5, 0xFFF80000)),
                 ("r4 = r4 + r5 (= x >> 12 arithmetic)", alu2(IADD, 4, 4, 5))] + store_region(2, 4, st)
    # 3: Mesa's register ishr (3199 .. 00fc)
    b += xseq + [("r5 = 12", mov_imm(5, 12)), ("r4 = r4 >> r5 (ishr, register)", alu2(ISHR, 4, 4, 5))] + store_region(3, 4, st)
    # 4: signed select: (i - 16) <s 0 ? 0x1111 : 0x2222
    b += [("r5 = 0xfffffff0", mov_imm(5, 0xFFFFFFF0)), ("r4 = r0 + r5 (i - 16)", alu2(IADD, 4, 0, 5)), ("r5 = 0", mov_imm(5, 0)),
          ("r6 = 0x1111", mov_imm(6, 0x1111)), ("r1 = 0x2222", mov_imm(1, 0x2222)),
          *select_mesa(st, SLT, 2, 4, 5, 6, 1, "select"), ("r4 = r2 (result)", add_imm(4, 2, 0))] + store_region(4, 4, st)
    # 5: unsigned min(i * 0x9e3779b9, 0x80000000)
    b += [("r5 = 0x9e3779b9", mov_imm(5, 0x9E3779B9)), ("r4 = r0 * r5", alu2(IMUL, 4, 0, 5)), ("r5 = 0x80000000", mov_imm(5, 0x80000000)),
          *select_mesa(st, ULT, 2, 4, 5, 4, 5, "umin"), ("r4 = r2 (result)", add_imm(4, 2, 0))] + store_region(5, 4, st)
    # 6: the sel/movf pair, signed: (i - 16) <s 0 ? 0x3333 : 0x4444
    b += [("r5 = 0xfffffff0", mov_imm(5, 0xFFFFFFF0)), ("r4 = r0 + r5 (i - 16)", alu2(IADD, 4, 0, 5)), ("r5 = 0", mov_imm(5, 0)),
          ("r6 = 0x3333", mov_imm(6, 0x3333)), ("r1 = 0x4444", mov_imm(1, 0x4444)),
          ("sel: r2 = r6 where r4 <s r5", sel(SLT, 2, 4, 5, 6)), ("movf: r2 = r1 elsewhere", movf(2, 1)),
          ("r4 = r2 (result)", add_imm(4, 2, 0))] + store_region(6, 4, st)
    b += [(f"epilogue: pop the mask stack r{st} (last-read)", pop_final(st)), ("jump to the end word", JMP, 'end')]
    return b, 8


def forms_expect(i):
    if i >= 7 * 32:
        return None
    k, j = divmod(i, 32)
    m = 0xFFFFFFFF
    x = ((j - 16) * 0x1234) & m
    xs = x - (1 << 32) if x >> 31 else x
    return [((j + 0x101) * 0x01000193) & m, ((0xF0000000 + 256 * j) & m) >> 12, (xs >> 12) & m, (xs >> 12) & m,
            0x1111 if j < 16 else 0x2222, min((j * 0x9E3779B9) & m, 0x80000000), 0x3333 if j < 16 else 0x4444][k]


def k_lim48r16(_n=None):
    """48 lanes (two 32-lane tasks, lanes 48-63 masked by the prologue) and r11 with a 16-register allocation:
    out[i] = 0x5a5a0000 + i through r11."""
    st = 4
    return [("prologue (thread count at dword 2)", prologue(1, False)), (f"start the mask stack in r{st}", push_init(st)),
            ("r1 = r0 << 2", shift_imm(1, 0, 2)), *address(2, 0, 1, "out + r1"),
            ("r11 = 0x5a5a0000", mov_imm(11, 0x5A5A0000)), ("r11 = r11 + r0", alu2(IADD, 11, 11, 0)), *store_tail(11, 2, st)], 16


SAXPY_A = 47


def k_saxpy(n, variant=''):
    """Request 41 ladder variants (all compute the same z): 'r16' = 16-register allocation, same code;
    'st12' = 16 registers and the mask stack in r12; 'hi' = 16 registers, the result copied through r9 and r10
    with one-source forms (add immediate 0) before the store."""
    st = 12 if variant == 'st12' else 7
    nregs = 8 if variant == '' else 16
    tail = ([("r9 = r3 + 0 (one-source write of r9)", add_imm(9, 3, 0)), ("r10 = r9 + 0 (one-source read of r9)", add_imm(10, 9, 0))]
            if variant == 'hi' else [])
    data = 10 if variant == 'hi' else 3
    return [("prologue, common-store form (thread count at dword 6)", prologue(3, True)), (f"start the mask stack in r{st}", push_init(st)),
            ("r1 = threadgroup word 0 (workgroup ID x)", tg_load(1)), ("wait for the load", WAIT),
            (f"r1 = r1 << {log2(n)} (wg * N)", shift_imm(1, 1, log2(n))), ("r1 = r1 + r0 (global index)", alu2(IADD, 1, 1, 0)),
            ("r2 = r1 << 2 (byte offset)", shift_imm(2, 1, 2)),
            *address(4, 0, 2, "x + r2"), ("load r3 <- [r4:r5]", mem(False, U32, 3, 4)), ("wait for the load", WAIT),
            *address(4, 2, 2, "y + r2"), ("load r6 <- [r4:r5]", mem(False, U32, 6, 4)), ("wait for the load", WAIT),
            (f"r1 = {SAXPY_A}", mov_imm(1, SAXPY_A)), ("r3 = r3 * r1 (imul)", alu2(IMUL, 3, 3, 1)),
            ("r3 = r3 + r6", alu2(IADD, 3, 3, 6, True)), *tail, *address(4, 4, 2, "z + r2"), *store_tail(data, 4, st)], nregs


def mm_a(i, k):
    return ((i * 5 + k * 3) % 13) - 6


def mm_b(k, j):
    return ((k * 7 + j * 11) % 17) - 8


def mm_c(g, kcount=16):
    i, j = divmod(g, 16)
    return sum(mm_a(i, k) * mm_b(k, j) for k in range(kcount)) & 0xFFFFFFFF


def k_matmul(n, kcount=16):
    """C = A * B, 16 x 16 int32, one lane per C[i][j] (g = 16 i + j), 8 groups of 32: A at dwords 0-1 (row-major),
    B at 2-3, C at 4-5, thread count at dword 6. Inner loop over k (16, uniform), 16 registers."""
    st = 12
    return [("prologue, common-store form (thread count at dword 6)", prologue(3, True)), (f"start the mask stack in r{st}", push_init(st)),
            ("r1 = threadgroup word 0 (workgroup ID x)", tg_load(1)), ("wait for the load", WAIT),
            (f"r1 = r1 << {log2(n)}", shift_imm(1, 1, log2(n))), ("r1 = r1 + r0 (g)", alu2(IADD, 1, 1, 0)),
            ("r6 = r1 >> 4 (i)", shift_imm(6, 1, 4, right=True)), ("r6 = r6 << 6 (A row offset, bytes)", shift_imm(6, 6, 6)),
            ("r5 = 15", mov_imm(5, 15)), ("r7 = r1 & r5 (j)", alu2(AND, 7, 1, 5)), ("r7 = r7 << 2 (B column offset)", shift_imm(7, 7, 2)),
            ("r8 = 0 (acc)", mov_imm(8, 0)), (f"r9 = {kcount} (count)", mov_imm(9, kcount)), ("r10 = 0xffffffff", mov_imm(10, 0xFFFFFFFF)),
            ("r11 = 64 (B row stride)", mov_imm(11, 64)),
            ("loop start: two mask levels", loop_begin(st)), 'body',
            *address(2, 0, 6, "A + r6"), ("load r4 <- A", mem(False, U32, 4, 2)), ("wait", WAIT),
            *address(2, 2, 7, "B + r7"), ("load r5 <- B", mem(False, U32, 5, 2)), ("wait", WAIT),
            ("r4 = r4 * r5 (imul)", alu2(IMUL, 4, 4, 5)), ("r8 = r8 + r4", alu2(IADD, 8, 8, 4)),
            ("r6 = r6 + 4", add_imm(6, 6, 4)), ("r7 = r7 + r11", alu2(IADD, 7, 7, 11)), ("r9 = r9 + r10 (count - 1)", alu2(IADD, 9, 9, 10)),
            ("compare r9 >u 0", cmp_imm(UGT, 9, 0)), ("break the lanes whose compare failed", loop_break(st, False)),
            ("leave when no lane is left", JMP_NONE, 'after'), ("back to the body", JMP_ANY, 'body'),
            'after', ("after the loop: pop both levels (no last-read)", pop_levels(st, 2)),
            ("r2 = r1 << 2", shift_imm(2, 1, 2)), *address(4, 4, 2, "C + r2"), *store_tail(8, 4, st)], 16


MANDEL_MAXIT = 32


def mandel_ref(g, maxit=MANDEL_MAXIT):
    """The kernel's own arithmetic in Python: Q12, 32-bit wraparound, floor shifts."""
    m = 0xFFFFFFFF
    px, py = g & 31, g >> 5
    cr = (px * 320 - 8192) & m
    ci = (py * 320 - 5120) & m
    zr = zi = it = 0
    cnt = maxit
    while True:
        zr2 = ((zr * zr) & m) >> 12
        zi2 = ((zi * zi) & m) >> 12
        e = ((zr2 + zi2) & m) >> 14
        e = (e + (((cnt - 1) & m) >> 31)) & m
        if e:
            return it
        p = (zr * zi) & m
        zi = ((((p + 0x80000000) & m) >> 11) + 0xFFF00000 + ci) & m
        zr = (zr2 + ((zi2 * m) & m) + cr) & m
        it += 1
        cnt = (cnt - 1) & m


def k_mandel(n, maxit=MANDEL_MAXIT):
    """A 32 x 32 Mandelbrot tile, one lane per pixel (px = local index, py = workgroup ID), Q12 fixed point,
    c = (-2.0 + px * 0.078125, -1.25 + py * 0.078125), at most 32 iterations, escape when |z|^2 >= 4.
    No multiply-high, no signed shift (bias trick), no subtract (multiply by -1); 16 registers."""
    st = 15
    t = [("prologue, common-store form (thread count at dword 2)", prologue(1, True)), (f"start the mask stack in r{st}", push_init(st)),
         ("r1 = threadgroup word 0 (py)", tg_load(1)), ("wait for the load", WAIT),
         ("r8 = r0 << 8", shift_imm(8, 0, 8)), ("r9 = r0 << 6", shift_imm(9, 0, 6)), ("r2 = r8 + r9 (px * 320)", alu2(IADD, 2, 8, 9)),
         ("r8 = 0xffffe000 (-2.0)", mov_imm(8, 0xFFFFE000)), ("r2 = r2 + r8 (cr)", alu2(IADD, 2, 2, 8)),
         ("r8 = r1 << 8", shift_imm(8, 1, 8)), ("r9 = r1 << 6", shift_imm(9, 1, 6)), ("r3 = r8 + r9 (py * 320)", alu2(IADD, 3, 8, 9)),
         ("r8 = 0xffffec00 (-1.25)", mov_imm(8, 0xFFFFEC00)), ("r3 = r3 + r8 (ci)", alu2(IADD, 3, 3, 8)),
         ("r4 = 0 (zr)", mov_imm(4, 0)), ("r5 = 0 (zi)", mov_imm(5, 0)), ("r10 = 0 (it)", mov_imm(10, 0)),
         (f"r11 = {maxit} (count)", mov_imm(11, maxit)), ("r12 = 0xffffffff (-1)", mov_imm(12, 0xFFFFFFFF)),
         ("r13 = 0x80000000 (bias)", mov_imm(13, 0x80000000)), ("r14 = 0xfff00000 (-2^20)", mov_imm(14, 0xFFF00000)),
         ("loop start: two mask levels", loop_begin(st)), 'body',
         ("r8 = r4 * r4", alu2(IMUL, 8, 4, 4)), ("r6 = r8 >> 12 (zr^2)", shift_imm(6, 8, 12, right=True)),
         ("r8 = r5 * r5", alu2(IMUL, 8, 5, 5)), ("r7 = r8 >> 12 (zi^2)", shift_imm(7, 8, 12, right=True)),
         ("r8 = r6 + r7", alu2(IADD, 8, 6, 7)), ("r8 = r8 >> 14 (escape: |z|^2 >= 4)", shift_imm(8, 8, 14, right=True)),
         ("r9 = r11 + r12 (count - 1)", alu2(IADD, 9, 11, 12)), ("r9 = r9 >> 31 (1 when count was 0)", shift_imm(9, 9, 31, right=True)),
         ("r8 = r8 + r9", alu2(IADD, 8, 8, 9)), ("compare r8 == 0", cmp_imm(EQ, 8, 0)),
         ("break the lanes whose compare failed (escaped or done)", loop_break(st, False)), ("leave when no lane is left", JMP_NONE, 'after'),
         ("r8 = r4 * r5", alu2(IMUL, 8, 4, 5)), ("r8 = r8 + r13 (bias)", alu2(IADD, 8, 8, 13)),
         ("r8 = r8 >> 11", shift_imm(8, 8, 11, right=True)), ("r8 = r8 + r14 (= 2 zr zi in Q12)", alu2(IADD, 8, 8, 14)),
         ("r5 = r8 + r3 (zi)", alu2(IADD, 5, 8, 3)),
         ("r7 = r7 * r12 (-zi^2)", alu2(IMUL, 7, 7, 12)), ("r4 = r6 + r7", alu2(IADD, 4, 6, 7)), ("r4 = r4 + r2 (zr)", alu2(IADD, 4, 4, 2)),
         ("r10 = r10 + 1 (it)", add_imm(10, 10, 1)), ("r11 = r11 + r12 (count - 1)", alu2(IADD, 11, 11, 12)),
         ("back to the body", JMP_ANY, 'body'),
         'after', ("after the loop: pop both levels (no last-read)", pop_levels(st, 2)),
         ("r1 = threadgroup word 0 again", tg_load(1)), ("wait for the load", WAIT),
         (f"r1 = r1 << {log2(n)}", shift_imm(1, 1, log2(n))), ("r1 = r1 + r0 (g)", alu2(IADD, 1, 1, 0)),
         ("r8 = r1 << 2", shift_imm(8, 1, 2)), *address(6, 0, 8, "out + r8"), *store_tail(10, 6, st)]
    return t, 16


def k_looplong(_n=None):
    """loop5x4 with its body padded by ten add-immediates of 0 and two waits, so that its backward jump is -168
    bytes (offset bit 7 clear), as matmul16's: the long backward jump alone, in a plain 8-register launch."""
    items, nregs = k_loop(5, False)
    i = items.index('body')
    pad = [("pad: r5 = r5 + 0", add_imm(5, 5, 0)) for _ in range(10)] + [("pad: wait", WAIT), ("pad: wait", WAIT)]
    return items[:i + 1] + pad + items[i + 1:], nregs


def k_loop_self(_n=None):
    """Request 35 t3a: jump to self (never ends; the watchdog test)."""
    return None, 0

# ---------------------------------------------------------------- PDS, records, stream


def pds_dout_a8(typ, src64, space, ctrl, end=False, cc=False):
    """A8 DOUT, Rogue layout: src1 (control-word data dword) in bits 16-23, src0 (space << 5 | 64-bit reg) in 8-14."""
    return 0xF0000000 | (1 << 26 if end else 0) | (1 << 27 if cc else 0) | ctrl << 16 | (space << 5 | src64) << 8 | typ


DOUTD, DOUTW, DOUTU, DOUTC = 0, 1, 2, 5
DATA, TEMPS = 0, 2
HALT = 0xD3000000


def bra_not_if1(t):
    return 0xC2C00000 | t


def binding(nbuf):
    """Binding DMA task: one DOUTD per buffer (2 dwords to common dword 2k), then the count (1 dword to dword
    2*nbuf). Apple's slot layout: 64-bit sources in data dwords 0..2T-1, control word of transfer k at 2T + 2k."""
    t = nbuf + 1
    data = [0] * (4 * t)
    code = []
    for k in range(t):
        src = HEAP_VA + OFF['args'] + 8 * k if k < nbuf else HEAP_VA + OFF['count']
        data[2 * k], data[2 * k + 1] = src & 0xFFFFFFFF, src >> 32
        last = k == t - 1
        data[2 * t + 2 * k] = (0x80000000 if last else 0) | 0x10000000 | (2 * k) << 13 | (1 if last else 2)
        code.append(pds_dout_a8(DOUTD, k, DATA, 2 * t + 2 * k, end=last))
    code.append(HALT)
    units = (len(data) + 3) // 4
    common = (2 * nbuf + 1 + 15) // 16
    return data, code, units, common


def kernel_pds(wgid, nregs, koff=None):
    koff = OFF['kernel'] if koff is None else koff
    temps = 0x10 * ((max(nregs, 1) + 7) // 8)
    if wgid:
        data = [koff, temps, 0x90000002, 0x80000000]
        code = [bra_not_if1(3), pds_dout_a8(DOUTW, 0, TEMPS, 2), HALT, pds_dout_a8(DOUTW, 0, TEMPS, 3),
                pds_dout_a8(DOUTU, 0, DATA, 0, end=True, cc=True), HALT]
    else:
        data = [koff, temps, 0x80000000, 0]
        code = [bra_not_if1(2), HALT, pds_dout_a8(DOUTW, 0, TEMPS, 2), pds_dout_a8(DOUTU, 0, DATA, 0, end=True, cc=True), HALT]
    return data, code


def max_instances_a8(threads, one_wg_per_task=False, shared_bytes=0):
    if threads >= 32:
        return 0
    wgs = 1 if one_wg_per_task else (8 if threads < 5 else 32 // threads)
    m = (shared_bytes + 63) // 64
    if m and not one_wg_per_task:
        wgs = min(wgs, (m + 0x13F) // (2 * m - 1))
    return (wgs * threads) & 31


def hw_threads(n):
    return (n + 31) & ~31 if n > 32 else n


def kernel_k0(nregs, wgid):
    return (1 if wgid else 0) << 18 | (2 * ((nregs + 7) // 8)) << 12 | 0x100 | 1 << 2 | 0x2


def kernel8(n, wgid):
    return max_instances_a8(n, False, 16 if wgid else 0) << 27 | (hw_threads(n) - 1) << 18


def stream(nbuf, nregs, wgid, groups, n):
    _, _, units, common = binding(nbuf)
    rec = lambda k0, k1, k2, x=0, k8=0x40000000: [k0, k1, k2, x, 0, 0, k8]
    words = (rec(common << 18 | units << 2, OFF['bind_data'] | 0x2, OFF['bind_code']) +
             rec(kernel_k0(nregs, wgid), OFF['kdata'], OFF['kcode'], groups - 1, kernel8(n, wgid)) +
             rec(0x4, OFF['eop_data'] | 0xA, OFF['eop_code']) + rec(0x7, OFF['fence_data'] | 0x4, OFF['fence_code']) +
             [0x80000000])
    return words

# ---------------------------------------------------------------- tests


def a_val(k):
    return (0x10008000 + k) & 0xFFFFFFFF


def b_val(k):
    return (0x01008000 + 0x100 * k) & 0xFFFFFFFF


def empty_kernel():
    return [0x0100, 0x0140, 0x0000] + [0xC000] * 29 + [0x8000]


TESTS = []  # (name, risk, kernel fn, arg, nbuf, wgid, groups, N, inputs, expected fn, note)


def T(name, risk, fn, arg, nbuf, wgid, groups, n, inputs, expect, note):
    TESTS.append(dict(name=name, risk=risk, fn=fn, arg=arg, nbuf=nbuf, wgid=wgid, groups=groups, n=n,
                      inputs=inputs, expect=expect, note=note))


T("store1", 0, k_store1, 0xCAFE0001, 1, False, 1, 1, (), lambda i: 0xCAFE0001 if i == 0 else None,
  "run 99 regression in the new layout")
T("lid1", 1, k_lid, None, 1, False, 1, 1, (), lambda i: 0 if i == 0 else None, "shift + carry address build, one lane")
for n in (4, 16, 32, 64, 128):
    T(f"lid{n}", 2 if n <= 32 else 3, k_lid, None, 1, False, 1, n, (), (lambda n: lambda i: i if i < n else None)(n),
      f"one workgroup of {n}")
T("lid4b2", 2, k_lid_b2, None, 2, False, 1, 4, ('o',), lambda i: i if i < 4 else None,
  "two buffers bound, no load: the three-transfer binding and prologue 8191 (run before ldcopy4)")
T("ldcopy4", 2, k_ldcopy, None, 2, False, 1, 4, ('a',), lambda i: a_val(i) if i < 4 else None, "the A8 load + wait")
T("ldk6_4", 2, k_ldk, 0x2A, 2, False, 1, 4, ('a',), lambda i: (a_val(i) + 0x2A) & 0xFFFFFFFF if i < 4 else None,
  "add immediate")
T("ldk6_outpg", 2.5, k_ldk, 0x2A, 2, False, 1, 4, ('o',), lambda i: (SENTINEL + 0x2A) & 0xFFFFFFFF if i < 4 else None,
  "discriminator if ldcopy4 fails: loads the sentinel from the output page (out + 0x800), which stores proved mapped")
T("ldk32_4", 2, k_ldk, 0x01008000, 2, False, 1, 4, ('a',), lambda i: (a_val(i) + 0x01008000) & 0xFFFFFFFF if i < 4 else None,
  "move immediate + register add, carry across bit 16")
for g in (1, 2, 4, 16):
    T(f"gid{g}x32", 3, k_gid, 32, 1, True, g, 32, (), (lambda g: lambda i: i if i < 32 * g else None)(g),
      f"{g} workgroup(s) of 32: workgroup-ID launch (Orchard's compute64k shape)")
for g in (2, 4, 16, 64):
    T(f"gid{g}x4", 3.5, k_gid, 4, 1, True, g, 4, (), (lambda g: lambda i: i if i < 4 * g else None)(g),
      f"{g} workgroups of 4: several workgroups per task (max_instances 0 = 32 lanes)")
T("vadd1x32", 3, k_vadd, (32, False), 3, False, 1, 32, ('a', 'b'),
  lambda i: (a_val(i) + b_val(i)) & 0xFFFFFFFF if i < 32 else None, "two loads, register add, three buffers")
for g, n in ((4, 32), (8, 32), (4, 64)):
    T(f"vadd{g}x{n}", 4, k_vadd, (n, True), 3, True, g, n, ('a', 'b'),
      (lambda m: lambda i: (a_val(i) + b_val(i)) & 0xFFFFFFFF if i < m else None)(g * n), f"vector add, {g * n} elements")
T("loop5x4", 4, k_loop, (5, False), 1, False, 1, 4, (), lambda i: 5 if i < 4 else None, "uniform bounded loop")
T("loopdiv32", 5, k_loop, (0, True), 1, False, 1, 32, (), lambda i: (i & 3) + 1 if i < 32 else None,
  "divergent loop: lanes leave at iterations 1-4")
T("condodd32", 4, k_condodd, None, 1, False, 1, 32, (), lambda i: i if i < 32 and i & 1 else None, "if (i & 1) store")
T("wgidraw4x32", 3, k_wgidraw, None, 1, True, 4, 32, (), lambda i: 'any of 0..3' if i < 32 else None,
  "diagnostic: all zeros means the workgroup ID never arrives")
T("lid48", 3, k_lid, None, 1, False, 1, 48, (), lambda i: i if i < 48 else None, "48 lanes: the prologue masks lanes 48-63")
T("lid256", 6, k_lid, None, 1, False, 1, 256, (), lambda i: i if i < 256 else None, "limit: 256 lanes")
T("lid512", 6, k_lid, None, 1, False, 1, 512, (), lambda i: i if i < 512 else None, "limit: 512 lanes (Apple's A8 maximum)")
T("reg7a8", 6, k_reg, (7, 8), 1, False, 1, 4, (), lambda i: 0x5A5A0007 if i < 4 else None, "limit: r7 with 8 registers (field 2)")
T("reg11a16", 6, k_reg, (11, 16), 1, False, 1, 4, (), lambda i: 0x5A5A000B if i < 4 else None,
  "limit: r11 with 16 registers (field 4, temps 0x20)")
T("reg11a8", 7, k_reg, (11, 8), 1, False, 1, 4, (), lambda i: 0x5A5A000B if i < 4 else None,
  "limit, expected to fail: r11 beyond an 8-register allocation (wrong value, no fault)")
T("ldcombo4", 2, k_ldcombo, None, 2, False, 1, 4, ('a',),
  lambda i: i if i < 4 else a_val(i - 4) if i < 8 else (a_val(i - 8) + 0x2A) & 0xFFFFFFFF if i < 12 else
  (a_val(i - 12) + 0x01008000) & 0xFFFFFFFF if i < 16 else None,
  "request 38 combined boot A: lid4b2 + ldcopy4 + ldk6_4 + ldk32_4, one region each, no branches")
T("vaddgid4x64", 4, k_vaddgid, 64, 3, True, 4, 64, ('a', 'b'),
  lambda i: (a_val(i) + b_val(i)) & 0xFFFFFFFF if i < 256 else i - 256 if i < 512 else None,
  "request 38 combined boot B: vadd4x64 (region 0) + the global index (region 1, stored first)")
T("cfcombo32", 4, k_cfcombo, None, 1, False, 1, 32, (),
  lambda i: (i if i & 1 else None) if i < 32 else 5 if i < 64 else None,
  "request 38 combined boot C: condodd32 (region 0) + loop5 (region 1)")
T("forms32", 2.6, k_forms, None, 1, False, 1, 32, (), forms_expect,
  "request 40: imul, lsr literal, bias asr, register ishr, signed select, umin, sel/movf; one region each")
T("lim48r16", 3.2, k_lim48r16, None, 1, False, 1, 48, (), lambda i: (0x5A5A0000 + i) if i < 48 else None,
  "request 40: 48 lanes (lanes 48-63 masked) and r11 with 16 registers")
T("saxpy256", 4.1, k_saxpy, 32, 3, True, 8, 32, ('a', 'b'),
  lambda i: (SAXPY_A * a_val(i) + b_val(i)) & 0xFFFFFFFF if i < 256 else None, "request 40 demo a: z = 47 x + y, 256 elements")
T("matmul16", 4.2, k_matmul, 32, 3, True, 8, 32, ('A', 'B'), lambda i: mm_c(i) if i < 256 else None,
  "request 40 demo c: 16 x 16 integer matrix multiply")
T("mandel32", 4.3, k_mandel, 32, 1, True, 32, 32, (), lambda i: mandel_ref(i) if i < 1024 else None,
  "request 40 demo b: 32 x 32 Mandelbrot tile, Q12, 32 iterations")
T("saxr16", 4.01, k_saxpy, (32, 'r16'), 3, True, 8, 32, ('a', 'b'),
  lambda i: (SAXPY_A * a_val(i) + b_val(i)) & 0xFFFFFFFF if i < 256 else None,
  "request 41 ladder 1: saxpy256 with the 16-register allocation (K0 0x44106, temps 0x20), same code")
T("saxst12", 4.02, k_saxpy, (32, 'st12'), 3, True, 8, 32, ('a', 'b'),
  lambda i: (SAXPY_A * a_val(i) + b_val(i)) & 0xFFFFFFFF if i < 256 else None,
  "request 41 ladder 2: + the mask stack in r12")
T("saxhi", 4.03, k_saxpy, (32, 'hi'), 3, True, 8, 32, ('a', 'b'),
  lambda i: (SAXPY_A * a_val(i) + b_val(i)) & 0xFFFFFFFF if i < 256 else None,
  "request 41 ladder 3: + one-source forms writing and reading r9/r10")
T("looplong", 4.04, k_looplong, None, 1, False, 1, 4, (), lambda i: 5 if i < 4 else None,
  "request 41 ladder 4: loop5x4 with a -168-byte backward jump (bit 7 clear)")
T("matk1", 4.05, k_matmul, (32, 1), 3, True, 8, 32, ('A', 'B'), lambda i: mm_c(i, 1) if i < 256 else None,
  "request 41 ladder 5: matmul16 with one iteration (no backward jump taken)")
T("matk2", 4.06, k_matmul, (32, 2), 3, True, 8, 32, ('A', 'B'), lambda i: mm_c(i, 2) if i < 256 else None,
  "request 41 ladder 6: matmul16 with two iterations (one backward jump)")
T("mandit1", 4.07, k_mandel, (32, 1), 1, True, 32, 32, (), lambda i: 1 if i < 1024 else None,
  "request 41 ladder 8: mandel32 with one iteration (every pixel 1)")
TESTS.append(dict(TESTS[[t['name'] for t in TESTS].index('mandel32')], name='mandel32k7', koff=0x700,
                  note="request 41: mandel32 with its kernel at heap +0x700 (no inputs), for multi-job runs after kernels at +0x300"))
TESTS.append(dict(TESTS[[t['name'] for t in TESTS].index('matmul16')], name='matmul16k5', koff=0x500,
                  note="request 41: matmul16 with its kernel at heap +0x500, for multi-job runs after a kernel at +0x300"))
T("mand0", 4.065, k_mandel, (32, 0), 1, True, 32, 32, (), lambda i: 0 if i < 1024 else None,
  "request 41 ladder 7b: mandel32's setup with zero iterations (every pixel 0, no backward jump)")
TESTS.append(dict(TESTS[[t['name'] for t in TESTS].index('saxr16')], name='saxk0r16', pds_nregs=8,
                  note="request 41 split of ladder 1: K0 for 16 registers (0x44106), DOUTU temps for 8 (0x10)"))
TESTS.append(dict(TESTS[[t['name'] for t in TESTS].index('saxr16')], name='saxtr16', k0_nregs=8,
                  note="request 41 split of ladder 1: K0 for 8 registers (0x42106), DOUTU temps for 16 (0x20)"))
T("carry1", 5, k_carry, None, 1, False, 1, 1, (), lambda i: 0xC0FFEE01 if i == 0 else None,
  "argument entry 0 = 0xffffffffffffff00: the store lands on the page only if the carry is right")


# ---------------------------------------------------------------- request 44: loops with loads
def _mm_setup(n, st, counter=None, kcount=None):
    """matmul16's set-up words (k_matmul's, unchanged), optionally without the loop registers."""
    t = [("prologue, common-store form (thread count at dword 6)", prologue(3, True)), (f"start the mask stack in r{st}", push_init(st)),
         ("r1 = threadgroup word 0 (workgroup ID x)", tg_load(1)), ("wait for the load", WAIT),
         (f"r1 = r1 << {log2(n)}", shift_imm(1, 1, log2(n))), ("r1 = r1 + r0 (g)", alu2(IADD, 1, 1, 0)),
         ("r6 = r1 >> 4 (i)", shift_imm(6, 1, 4, right=True)), ("r6 = r6 << 6 (A row offset, bytes)", shift_imm(6, 6, 6)),
         ("r5 = 15", mov_imm(5, 15)), ("r7 = r1 & r5 (j)", alu2(AND, 7, 1, 5)), ("r7 = r7 << 2 (B column offset)", shift_imm(7, 7, 2)),
         ("r8 = 0 (acc)", mov_imm(8, 0))]
    if counter is not None:
        t += [(f"r{counter} = {kcount} (count)", mov_imm(counter, kcount)), ("r10 = 0xffffffff", mov_imm(10, 0xFFFFFFFF))]
    t += [("r11 = 64 (B row stride)", mov_imm(11, 64))]
    return t


def _mm_body(loads=2, mul=True):
    """One k step of matmul16's loop body (k_matmul's words): A load, wait, B load, wait, multiply-add, pointer steps.
    loads=1: the A load only, acc += A; mul=False: both loads, acc += A (the B value unused)."""
    t = [*address(2, 0, 6, "A + r6"), ("load r4 <- A", mem(False, U32, 4, 2)), ("wait", WAIT)]
    if loads == 2:
        t += [*address(2, 2, 7, "B + r7"), ("load r5 <- B", mem(False, U32, 5, 2)), ("wait", WAIT)]
    if loads == 2 and mul:
        t += [("r4 = r4 * r5 (imul)", alu2(IMUL, 4, 4, 5))]
    t += [("r8 = r8 + r4", alu2(IADD, 8, 8, 4)), ("r6 = r6 + 4", add_imm(6, 6, 4))]
    if loads == 2:
        t += [("r7 = r7 + r11", alu2(IADD, 7, 7, 11))]
    return t


def _mm_tail(st):
    return [("r2 = r1 << 2", shift_imm(2, 1, 2)), *address(4, 4, 2, "C + r2"), *store_tail(8, 4, st)]


def k_matmul_v(n, kcount, loads=2, mul=True, counter=9):
    """k_matmul's loop with variants: loads per iteration (1 or 2), without the multiply, the count in another register
    (r0 is free after g = r1 + r0). The words are k_matmul's otherwise."""
    st = 12
    return [*_mm_setup(n, st, counter, kcount), ("loop start: two mask levels", loop_begin(st)), 'body', *_mm_body(loads, mul),
            (f"r{counter} = r{counter} + r10 (count - 1)", alu2(IADD, counter, counter, 10)),
            (f"compare r{counter} >u 0", cmp_imm(UGT, counter, 0)), ("break the lanes whose compare failed", loop_break(st, False)),
            ("leave when no lane is left", JMP_NONE, 'after'), ("back to the body", JMP_ANY, 'body'),
            'after', ("after the loop: pop both levels (no last-read)", pop_levels(st, 2)), *_mm_tail(st)], 16


def k_matmul_unrolled(n, kcount):
    """matmul16's loop body repeated kcount times with no loop, no jump and no loop stack levels: the same words
    (address builds, loads, waits, multiply-add) in a straight line."""
    st = 12
    body = []
    for k in range(kcount):
        body += [(f"k = {k}: {c}", w) for c, w in _mm_body()]
    return [*_mm_setup(n, st), *body, *_mm_tail(st)], 16


def k_matmul16_compact(n):
    """The demo: matmul16 unrolled with the A and B address pairs built once and stepped in their low words
    (A and B sit in one page, so no step carries into the high word): 32 loads, no loop. 16 registers."""
    st = 12
    t = [*_mm_setup(n, st)]
    t += [*address(2, 0, 6, "A + r6 into r2:r3"), *address(4, 2, 7, "B + r7 into r4:r5")]
    for k in range(16):
        t += [(f"k = {k}: load r9 <- [r2:r3] (A)", mem(False, U32, 9, 2)), ("wait", WAIT),
              (f"k = {k}: load r10 <- [r4:r5] (B)", mem(False, U32, 10, 4)), ("wait", WAIT),
              ("r9 = r9 * r10 (imul)", alu2(IMUL, 9, 9, 10)), ("r8 = r8 + r9", alu2(IADD, 8, 8, 9))]
        if k < 15:
            t += [("r2 = r2 + 4 (next A column)", add_imm(2, 2, 4)), ("r4 = r4 + r11 (next B row)", alu2(IADD, 4, 4, 11))]
    t += [("r6 = r1 << 2", shift_imm(6, 1, 2)), *address(2, 4, 6, "C + r6"), *store_tail(8, 2, st)]
    return t, 16


def _rowsum(g, kcount):
    i = g // 16
    return sum(mm_a(i, k) for k in range(kcount)) & 0xFFFFFFFF


T("matmul16u", 4.70, k_matmul16_compact, 32, 3, True, 8, 32, ('A', 'B'), lambda i: mm_c(i) if i < 256 else None,
  "request 44 ladder 0: matmul16 unrolled, pointers stepped, 32 loads, no loop (the demo)")
T("matu4", 4.71, k_matmul_unrolled, (32, 4), 3, True, 8, 32, ('A', 'B'), lambda i: mm_c(i, 4) if i < 256 else None,
  "request 44 ladder 1: matk4's body four times in a straight line: 8 loads, no loop")
T("matk3", 4.72, k_matmul, (32, 3), 3, True, 8, 32, ('A', 'B'), lambda i: mm_c(i, 3) if i < 256 else None,
  "request 44 ladder 2: 3 iterations (6 loads, 2 backward jumps)")
T("ldloop3", 4.725, k_matmul_v, (32, 3, 1), 3, True, 8, 32, ('A', 'B'), lambda i: _rowsum(i, 3) if i < 256 else None,
  "request 44 ladder: one load per iteration, 3 iterations (3 loads, 2 backward jumps)")
T("ldloop4", 4.73, k_matmul_v, (32, 4, 1), 3, True, 8, 32, ('A', 'B'), lambda i: _rowsum(i, 4) if i < 256 else None,
  "request 44 ladder 3: the loop with one load per iteration, 4 iterations (4 loads, 3 backward jumps)")
T("ldloop8", 4.74, k_matmul_v, (32, 8, 1), 3, True, 8, 32, ('A', 'B'), lambda i: _rowsum(i, 8) if i < 256 else None,
  "request 44 ladder 4: one load per iteration, 8 iterations (8 loads, 7 backward jumps)")
T("matk4nm", 4.75, k_matmul_v, (32, 4, 2, False), 3, True, 8, 32, ('A', 'B'), lambda i: _rowsum(i, 4) if i < 256 else None,
  "request 44 ladder 5: matk4 without the multiply (acc += A; the B load stays)")
T("matk4lo", 4.76, k_matmul_v, (32, 4, 2, True, 0), 3, True, 8, 32, ('A', 'B'), lambda i: mm_c(i, 4) if i < 256 else None,
  "request 44 ladder 6: matk4 with the count in r0 instead of r9")


# ---------------------------------------------------------------- request 46: the load limit
def _ld_setup(n, st, acc=8):
    """g, i and the A row offset as matmul16 computes them (r1 = g, r6 = 64 i), acc = 0."""
    return [("prologue, common-store form (thread count at dword 6)", prologue(3, True)), (f"start the mask stack in r{st}", push_init(st)),
            ("r1 = threadgroup word 0 (workgroup ID x)", tg_load(1)), ("wait for the load", WAIT),
            (f"r1 = r1 << {log2(n)}", shift_imm(1, 1, log2(n))), ("r1 = r1 + r0 (g)", alu2(IADD, 1, 1, 0)),
            ("r6 = r1 >> 4 (i)", shift_imm(6, 1, 4, right=True)), ("r6 = r6 << 6 (A row offset, bytes)", shift_imm(6, 6, 6)),
            (f"r{acc} = 0 (sum)", mov_imm(acc, 0))]


def k_ldn(n, nloads, same=False, pairs=False):
    """Straight line: nloads loads of A[i][0..nloads-1] (or nloads times A[i][0] when same), each waited for (pairs:
    two loads through two address pairs, one wait per pair), summed in r8, stored at C[g]. 16 registers, matmul16's
    launch; the words are matmul16's (address build, load, wait, add)."""
    st = 12
    t = _ld_setup(n, st)
    m = 0
    while m < nloads:
        if pairs and m + 1 < nloads:
            t += [*address(2, 0, 6, f"A + r6 (load {m})"), (f"load r4 <- A (load {m})", mem(False, U32, 4, 2))]
            if not same:
                t += [("r6 = r6 + 4", add_imm(6, 6, 4))]
            t += [*address(10, 0, 6, f"A + r6 (load {m + 1}) into r10:r11"), (f"load r5 <- A (load {m + 1})", mem(False, U32, 5, 10)),
                  ("wait (both loads)", WAIT), ("r8 = r8 + r4", alu2(IADD, 8, 8, 4)), ("r8 = r8 + r5", alu2(IADD, 8, 8, 5))]
            if not same:
                t += [("r6 = r6 + 4", add_imm(6, 6, 4))]
            m += 2
            continue
        t += [*address(2, 0, 6, f"A + r6 (load {m})"), (f"load r4 <- A (load {m})", mem(False, U32, 4, 2)), ("wait", WAIT),
              ("r8 = r8 + r4", alu2(IADD, 8, 8, 4))]
        if not same:
            t += [("r6 = r6 + 4", add_imm(6, 6, 4))]
        m += 1
    return [*t, ("r2 = r1 << 2", shift_imm(2, 1, 2)), *address(4, 4, 2, "C + r2"), *store_tail(8, 4, st)], 16


def k_ldn_r8(n, nloads):
    """k_ldn in 8 registers (K0 0x42106, PDS temps 0x10): r0 lid, r1 g, r2:r3 address, r4 load, r5 sum, r6 offset,
    stack in r7 (as every 8-register kernel)."""
    st = 7
    t = [("prologue, common-store form (thread count at dword 6)", prologue(3, True)), (f"start the mask stack in r{st}", push_init(st)),
         ("r1 = threadgroup word 0 (workgroup ID x)", tg_load(1)), ("wait for the load", WAIT),
         (f"r1 = r1 << {log2(n)}", shift_imm(1, 1, log2(n))), ("r1 = r1 + r0 (g)", alu2(IADD, 1, 1, 0)),
         ("r6 = r1 >> 4 (i)", shift_imm(6, 1, 4, right=True)), ("r6 = r6 << 6 (A row offset, bytes)", shift_imm(6, 6, 6)),
         ("r5 = 0 (sum)", mov_imm(5, 0))]
    for m in range(nloads):
        t += [*address(2, 0, 6, f"A + r6 (load {m})"), (f"load r4 <- A (load {m})", mem(False, U32, 4, 2)), ("wait", WAIT),
              ("r5 = r5 + r4", alu2(IADD, 5, 5, 4)), ("r6 = r6 + 4", add_imm(6, 6, 4))]
    return [*t, ("r6 = r1 << 2", shift_imm(6, 1, 2)), *address(2, 4, 6, "C + r6"), *store_tail(5, 2, st)], 8


def k_ld8split(n):
    """4 loads, store the partial sum at C[g], 4 more loads, store the full sum at C[256 + g]: does a store between
    them reset whatever counts the loads?"""
    st = 12
    t = _ld_setup(n, st)
    for half in range(2):
        for m in range(4):
            t += [*address(2, 0, 6, f"A + r6 (load {4 * half + m})"), ("load r4 <- A", mem(False, U32, 4, 2)), ("wait", WAIT),
                  ("r8 = r8 + r4", alu2(IADD, 8, 8, 4)), ("r6 = r6 + 4", add_imm(6, 6, 4))]
        t += [("r2 = r1 << 2", shift_imm(2, 1, 2))]
        if half:
            t += [("r2 = r2 + 1024 (second result block)", add_imm(2, 2, 1024))] if False else [("r5 = 1024", mov_imm(5, 1024)), ("r2 = r2 + r5 (C + 1024 bytes: words 256..511)", alu2(IADD, 2, 2, 5))]
        st_ins = mem(True, U32, 8, 4)
        t += [*address(4, 4, 2, "C + r2")]
        if not half:
            t += [("store the partial sum r8 -> [r4:r5] (no skip: every lane is active here)", st_ins)]
        else:
            t += [*store_tail(8, 4, st)]
    return t, 16


def k_ldw2(n):
    """One two-dword load (size 5 = U32X2, Orchard's encoder field size << 11; A10's 2b12 'loading two words'):
    r4:r5 <- A[i][0..1], C[g] = r4 + r5. Whether the A8 has this form is unknown."""
    st = 12
    t = _ld_setup(n, st)
    t += [*address(2, 0, 6, "A + r6"), ("load r4:r5 <- A (two dwords)", mem(False, U32X2, 4, 2)), ("wait", WAIT),
          ("r8 = r4 + r5", alu2(IADD, 8, 4, 5))]
    return [*t, ("r2 = r1 << 2", shift_imm(2, 1, 2)), *address(4, 4, 2, "C + r2"), *store_tail(8, 4, st)], 16


def k_spin(n, iters):
    """No loads: a loop of iters rounds (sum += count; count -= 1), matmul16's launch, loop words and 16
    registers; C[g] = iters (iters + 1) / 2. Long kernels without loads: is the limit time rather than loads?"""
    st = 12
    return [("prologue, common-store form (thread count at dword 6)", prologue(3, True)), (f"start the mask stack in r{st}", push_init(st)),
            ("r1 = threadgroup word 0 (workgroup ID x)", tg_load(1)), ("wait for the load", WAIT),
            (f"r1 = r1 << {log2(n)}", shift_imm(1, 1, log2(n))), ("r1 = r1 + r0 (g)", alu2(IADD, 1, 1, 0)),
            ("r8 = 0 (sum)", mov_imm(8, 0)), (f"r9 = {iters} (count)", mov_imm(9, iters)), ("r10 = 0xffffffff", mov_imm(10, 0xFFFFFFFF)),
            ("loop start: two mask levels", loop_begin(st)), 'body',
            ("r8 = r8 + r9", alu2(IADD, 8, 8, 9)), ("r9 = r9 + r10 (count - 1)", alu2(IADD, 9, 9, 10)),
            ("compare r9 >u 0", cmp_imm(UGT, 9, 0)), ("break the lanes whose compare failed", loop_break(st, False)),
            ("leave when no lane is left", JMP_NONE, 'after'), ("back to the body", JMP_ANY, 'body'),
            'after', ("after the loop: pop both levels (no last-read)", pop_levels(st, 2)),
            ("r2 = r1 << 2", shift_imm(2, 1, 2)), *address(4, 4, 2, "C + r2"), *store_tail(8, 4, st)], 16


def k_mmjob(n, k):
    """Multi-job matmul16, job k (one k per job): C[g] = (k ? C[g] : 0) + A[i][k] * B[k][j]: two loads (three with the
    previous partial sum). The output page must survive from job k - 1 to job k (module change, see RESULT)."""
    st = 12
    t = [("prologue, common-store form (thread count at dword 6)", prologue(3, True)), (f"start the mask stack in r{st}", push_init(st)),
         ("r1 = threadgroup word 0 (workgroup ID x)", tg_load(1)), ("wait for the load", WAIT),
         (f"r1 = r1 << {log2(n)}", shift_imm(1, 1, log2(n))), ("r1 = r1 + r0 (g)", alu2(IADD, 1, 1, 0)),
         ("r6 = r1 >> 4 (i)", shift_imm(6, 1, 4, right=True)), ("r6 = r6 << 6 (A row offset, bytes)", shift_imm(6, 6, 6)),
         ("r5 = 15", mov_imm(5, 15)), ("r7 = r1 & r5 (j)", alu2(AND, 7, 1, 5)), ("r7 = r7 << 2 (B column offset)", shift_imm(7, 7, 2))]
    if k:
        t += [(f"r6 = r6 + {4 * k} (column k of A)", add_imm(6, 6, 4 * k)) if 4 * k < 64 else
              (f"r5 = {4 * k}", mov_imm(5, 4 * k)), ]
        if 4 * k >= 64:
            t += [("r6 = r6 + r5", alu2(IADD, 6, 6, 5))]
        t += [(f"r5 = {64 * k} (row k of B)", mov_imm(5, 64 * k)), ("r7 = r7 + r5", alu2(IADD, 7, 7, 5))]
    t += [*address(2, 0, 6, "A + r6"), ("load r4 <- A[i][k]", mem(False, U32, 4, 2)), ("wait", WAIT),
          *address(2, 2, 7, "B + r7"), ("load r5 <- B[k][j]", mem(False, U32, 5, 2)), ("wait", WAIT),
          ("r8 = r4 * r5 (imul)", alu2(IMUL, 8, 4, 5)), ("r9 = r1 << 2", shift_imm(9, 1, 2)), *address(2, 4, 9, "C + r9")]
    if k:
        t += [("load r4 <- C[g] (job k - 1's partial sum)", mem(False, U32, 4, 2)), ("wait", WAIT), ("r8 = r8 + r4", alu2(IADD, 8, 8, 4))]
    return [*t, *store_tail(8, 2, st)], 16


def _ldsum(g, nl, same=False):
    i = g // 16
    return sum(mm_a(i, 0 if same else m) for m in range(nl)) & 0xFFFFFFFF


for _nl in (4, 5, 6):
    T(f"ld{_nl}s", 4.80 + _nl / 100, k_ldn, (32, _nl), 3, True, 8, 32, ('A', 'B'), (lambda nl: lambda i: _ldsum(i, nl) if i < 256 else None)(_nl),
      f"request 46: {_nl} loads in a straight line, summed (16 registers)")
T("ld6same", 4.87, k_ldn, (32, 6, True), 3, True, 8, 32, ('A', 'B'), lambda i: _ldsum(i, 6, True) if i < 256 else None,
  "request 46: 6 loads of one address")
T("ld6r8", 4.88, k_ldn_r8, (32, 6), 3, True, 8, 32, ('A', 'B'), lambda i: _ldsum(i, 6) if i < 256 else None,
  "request 46: ld6s in 8 registers (K0 0x42106)")
T("ld6pair", 4.89, k_ldn, (32, 6, False, True), 3, True, 8, 32, ('A', 'B'), lambda i: _ldsum(i, 6) if i < 256 else None,
  "request 46: 6 loads, one wait per pair (two address pairs)")
T("ld8split", 4.90, k_ld8split, 32, 3, True, 8, 32, ('A', 'B'),
  lambda i: _ldsum(i, 4) if i < 256 else _ldsum(i - 256, 8) if i < 512 else None,
  "request 46: 4 loads, a store, 4 loads, a store")
T("ldw2", 4.91, k_ldw2, 32, 3, True, 8, 32, ('A', 'B'), lambda i: (mm_a(i // 16, 0) + mm_a(i // 16, 1)) & 0xFFFFFFFF if i < 256 else None,
  "request 46: one two-dword load (size 5): encoding inferred")
for _it in (256, 4096):
    T(f"spin{_it}", 4.92 + _it / 1e6, k_spin, (32, _it), 3, True, 8, 32, ('A', 'B'),
      (lambda it: lambda i: (it * (it + 1) // 2) & 0xFFFFFFFF if i < 256 else None)(_it), f"request 46: no loads, {_it} loop rounds")
for _k in range(16):
    T(f"mmj{_k:02d}", 5.0 + _k / 100, k_mmjob, (32, _k), 3, True, 8, 32, ('A', 'B'), (lambda k: lambda i: mm_c(i, k + 1) if i < 256 else None)(_k),
      f"request 46: multi-job matmul16, job {_k} (expects job {_k - 1}'s output page kept)" if _k else "request 46: multi-job matmul16, job 0")


# ---------------------------------------------------------------- request 47: the end of the job
# Image slots free in every payload: 0x090-0x0ff and 0x290-0x2ff (the empty kernel ends at 0x082, the count block at 0x290).
FLUSH = dict(data=0x090, code=0x0B0, src=0x0C0, usc=0x2A0)
FENCE_OPERAND = (0x40, 0x10, 0, 0)    # iOS's A9 flush-task source (Orchard pvr_arch_g5p_compute.c); the A8's 12-dword K2 source is unknown


def flush_program():
    """The compute flush program (Orchard g5p_end_barrier.h, iOS's on A9 and A10): r1 = common dword 1, r0 = common
    dword 0 (our tested mov_cs form), device fence on r0:r1 in the flush form (c310 0100 0100 1000), wait, fence,
    zero-word emit with code 0xb (011c b800), wait, branch to +64, padding, END."""
    w = [0x0198, 0x0302, 0x0185, 0x4100, 0x0154, 0x0038,      # r1 = s1 (as address()'s 'r = s(u+1)' word, dst r1)
         0x0198, 0x0300, 0x0181, 0x4100, 0x0154, 0x0038,      # r0 = s0
         0xC310, 0x0100, 0x0100, 0x1000, 0x004D, 0xC310, 0x0100, 0x0100, 0x1000, 0x011C, 0xB800, 0x004D]
    at = 2 * len(w)
    w += [0x0100, ((64 - at) & 0xFE) | 0x0100 | (((64 - at) >> 8) & 1), 0x0000]
    w += [0xC000] * ((64 - 2 * len(w)) // 2) + [0x8000]
    assert 2 * len(w) == 66 and w[-1] == 0x8000
    return w


def c401_program():
    """iPadOS's fenced tail kernel on the A10 (a10/COMPUTE.md, driver shader 38): c401, the jump to the end word at
    +0x40, padding, END. On the A8 the word is unknown."""
    w = [0xC401, 0x0100, 0x013E, 0x0000]
    w += [0xC000] * ((64 - 2 * len(w)) // 2) + [0x8000]
    return w


def tail_variant(kind, img, s):
    """Stream words 14-20 are K3 (all clusters, empty USC program), 21-27 K4 (fenced PDS DOUTC)."""
    if kind == 'flush':      # K3 kicks the flush program (with its DMA) instead of the empty program
        src = HEAP_VA + FLUSH['src']
        struct.pack_into("<4I", img, FLUSH['src'], *FENCE_OPERAND)
        struct.pack_into("<8I", img, FLUSH['data'], src & 0xFFFFFFFF, src >> 32, 0x90000004, 0, FLUSH['usc'], 0x10, 0, 0)
        struct.pack_into("<3I", img, FLUSH['code'], pds_dout_a8(DOUTD, 0, DATA, 2), pds_dout_a8(DOUTU, 2, DATA, 0, end=True), HALT)
        struct.pack_into("<33H", img, FLUSH['usc'], *flush_program())
        s[14:17] = [1 << 18 | 1 << 2, FLUSH['data'] | 0xA, FLUSH['code']]   # K0 common 1, data 1, ALL; K1 USC + shared
    elif kind == 'c401k3':   # K3's empty program becomes the c401 program
        struct.pack_into("<33H", img, OFF['empty'], *c401_program())
    elif kind == 'c401k4':   # K4 (fenced, any cluster) kicks the c401 program through a DOUTU, as iPadOS's A10 tail
        struct.pack_into("<33H", img, FLUSH['data'], *c401_program())          # 0x090..0x0d2
        struct.pack_into("<IIII", img, OFF['fence_data'], FLUSH['data'], 0x10, 0, 0)
        struct.pack_into("<IIII", img, OFF['fence_code'], bra_not_if1(2), HALT, pds_dout_a8(DOUTU, 0, DATA, 0, end=True, cc=True), HALT)
    elif kind == 'k3fence':  # request 51: the all-cluster empty USC task K3 gets the fence bit (K0 0x4 -> 0x5)
        s[14] = 0x5
    elif kind == 'k4all':    # request 51: the fenced DOUTC task K4 runs on all clusters (K0 0x7 -> 0x5)
        s[21] = 0x5
    else:
        raise ValueError(kind)


def k_spin_fence(n, iters):
    """k_spin plus a device fence after the store, in Apple's kernel form (c330, pair, 0900, 1000) on the store's
    address pair r4:r5, then a wait (Orchard: threadgroup_barrier(mem_device); the operand of compiler-built kernels
    is the driver's fence address, here the store address: inferred)."""
    items, nregs = k_spin(n, iters)
    i = next(k for k, x in enumerate(items) if isinstance(x, tuple) and x[0].startswith('store r8'))
    items[i + 1:i + 1] = [("device fence on r4:r5 (kernel form)", [0xC330, 0x0100 | 2 << 10, 0x0900, 0x1000]), ("wait", WAIT)]
    return items, nregs


def k_spin_early(n, iters):
    """Diagnostic: a marker 0x5eed0000 + g stored at C[256 + g] before the loop, the sum at C[g] after it. Marker
    and no sum: running tasks are cut off; neither: stores are lost on the way to memory."""
    items, nregs = k_spin(n, iters)
    i = next(k for k, x in enumerate(items) if isinstance(x, tuple) and x[0].startswith('loop start'))
    early = [("r2 = r1 << 2", shift_imm(2, 1, 2)), ("r5 = 1024", mov_imm(5, 1024)), ("r2 = r2 + r5 (words 256..511)", alu2(IADD, 2, 2, 5)),
             *address(4, 4, 2, "C + r2"), ("r11 = 0x5eed0000", mov_imm(11, 0x5EED0000)), ("r11 = r11 + r1", alu2(IADD, 11, 11, 1)),
             ("store the marker r11 -> [r4:r5] (every lane is active here)", mem(True, U32, 11, 4))]
    items[i:i] = early
    return items, nregs


def _spin_sum(it):
    return (it * (it + 1) // 2) & 0xFFFFFFFF


T("spin256early", 4.93, k_spin_early, (32, 256), 3, True, 8, 32, ('A', 'B'),
  lambda i: _spin_sum(256) if i < 256 else (0x5EED0000 + i - 256) if i < 512 else None,
  "request 47 ladder 0 (diagnostic): a marker stored before the 256-round loop, the sum after it")
TESTS.append(dict(TESTS[[t['name'] for t in TESTS].index('spin256')], name='spin256f1', tail='flush',
                  note='request 47 ladder 1: spin256 with K3 kicking the compute flush program (fences, emit 0xb)'))
T("spin256f2", 4.935, k_spin_fence, (32, 256), 3, True, 8, 32, ('A', 'B'), lambda i: _spin_sum(256) if i < 256 else None,
  "request 47 ladder 2: spin256 with a device fence after the store (kernel form)")
TESTS.append(dict(TESTS[[t['name'] for t in TESTS].index('spin256')], name='spin256f3', tail='c401k3',
                  note='request 47 ladder 3: spin256 with K3 running c401 (A10 form) instead of the empty program'))
TESTS.append(dict(TESTS[[t['name'] for t in TESTS].index('spin256')], name='spin256f4', tail='c401k4',
                  note='request 47 ladder 4: spin256 with the fenced K4 kicking c401 (iPadOS A10 tail)'))
for _b in ('matu4', 'matmul16u', 'matmul16', 'spin4096'):
    TESTS.append(dict(TESTS[[t['name'] for t in TESTS].index(_b)], name=f'{_b}f1', tail='flush',
                      note=f'request 47: {_b} with the flush-program tail (run after spin256f1 passes)'))


# ---------------------------------------------------------------- request 48: how far a long kernel gets
def k_spin_prog(n, iters):
    """k_spin with a progress counter: r11 = rounds done, stored at C[256 + g] in every round; the sum at C[g] after
    the loop. The last value in memory is how many rounds ran before the kernel was cut off."""
    items, nregs = k_spin(n, iters)
    i = next(k for k, x in enumerate(items) if isinstance(x, tuple) and x[0].startswith('loop start'))
    pre = [("r2 = r1 << 2", shift_imm(2, 1, 2)), ("r5 = 1024", mov_imm(5, 1024)), ("r2 = r2 + r5 (words 256..511)", alu2(IADD, 2, 2, 5)),
           *address(6, 4, 2, "C + r2 into r6:r7"), ("r11 = 0 (rounds done)", mov_imm(11, 0))]
    items[i:i] = pre
    j = next(k for k, x in enumerate(items) if isinstance(x, tuple) and x[0].startswith('r8 = r8 + r9'))
    items[j:j] = [("r11 = r11 + 1", add_imm(11, 11, 1)), ("store r11 -> [r6:r7] (progress)", mem(True, U32, 11, 6))]
    return items, nregs


def k_line(n, nops, early=False):
    """No loop and no load: nops two-source adds (r8 += r1) in a straight line, then C[g] = nops * g. early: a marker
    0x5eed0000 + g stored at C[256 + g] first. One buffer (C at dwords 0-1, count at dword 2), 16 registers."""
    st = 12
    t = [("prologue, common-store form (thread count at dword 2)", prologue(1, True)), (f"start the mask stack in r{st}", push_init(st)),
         ("r1 = threadgroup word 0 (workgroup ID x)", tg_load(1)), ("wait for the load", WAIT),
         (f"r1 = r1 << {log2(n)}", shift_imm(1, 1, log2(n))), ("r1 = r1 + r0 (g)", alu2(IADD, 1, 1, 0)), ("r8 = 0", mov_imm(8, 0))]
    if early:
        t += [("r2 = r1 << 2", shift_imm(2, 1, 2)), ("r5 = 1024", mov_imm(5, 1024)), ("r2 = r2 + r5", alu2(IADD, 2, 2, 5)),
              *address(4, 0, 2, "C + r2"), ("r11 = 0x5eed0000", mov_imm(11, 0x5EED0000)), ("r11 = r11 + r1", alu2(IADD, 11, 11, 1)),
              ("store the marker r11 -> [r4:r5]", mem(True, U32, 11, 4))]
    t += [(f"add {k}: r8 = r8 + r1", alu2(IADD, 8, 8, 1)) for k in range(nops)]
    return [*t, ("r2 = r1 << 2", shift_imm(2, 1, 2)), *address(4, 0, 2, "C + r2"), *store_tail(8, 4, st)], 16


T("spin256prog", 4.94, k_spin_prog, (32, 256), 3, True, 8, 32, ('A', 'B'),
  lambda i: _spin_sum(256) if i < 256 else 256 if i < 512 else None, "request 48: spin256 with a per-round progress store")
for _it in (8, 16, 32, 64, 128):
    T(f"spin{_it}", 4.9 + _it / 1e4, k_spin, (32, _it), 3, True, 8, 32, ('A', 'B'),
      (lambda it: lambda i: _spin_sum(it) if i < 256 else None)(_it), f"request 48: no loads, {_it} loop rounds")
for _nl in (50, 100, 200, 380):
    T(f"line{_nl}", 4.95 + _nl / 1e5, k_line, (32, _nl), 1, True, 8, 32, (),
      (lambda k: lambda i: (k * i) & 0xFFFFFFFF if i < 256 else None)(_nl), f"request 48: {_nl} adds in a straight line, no jump")
T("line360early", 4.96, k_line, (32, 360, True), 1, True, 8, 32, (),
  lambda i: (360 * i) & 0xFFFFFFFF if i < 256 else (0x5EED0000 + i - 256) if i < 512 else None, "request 48: 360 adds with a marker first")
for _nm, _w, _why in (('spin256q1', 0x10900004, 'usc_seq_dep'), ('spin256q2', 0x30900004, 'pds_seq_dep + usc_seq_dep'),
                      ('spin256q3', 0x00900005, 'fence')):
    TESTS.append(dict(TESTS[[t['name'] for t in TESTS].index('spin256')], name=_nm, w244=_w,
                      note=f'request 48: spin256 with the store/terminate descriptor W+0x244 = {_w:#010x} ({_why})'))


def k_spin_1buf(n, iters):
    """k_spin with one buffer (C at dwords 0-1, count at dword 2): room for 1024 lanes in the output page."""
    st = 12
    return [("prologue, common-store form (thread count at dword 2)", prologue(1, True)), (f"start the mask stack in r{st}", push_init(st)),
            ("r1 = threadgroup word 0 (workgroup ID x)", tg_load(1)), ("wait for the load", WAIT),
            (f"r1 = r1 << {log2(n)}", shift_imm(1, 1, log2(n))), ("r1 = r1 + r0 (g)", alu2(IADD, 1, 1, 0)),
            ("r8 = 0 (sum)", mov_imm(8, 0)), (f"r9 = {iters} (count)", mov_imm(9, iters)), ("r10 = 0xffffffff", mov_imm(10, 0xFFFFFFFF)),
            ("loop start: two mask levels", loop_begin(st)), 'body',
            ("r8 = r8 + r9", alu2(IADD, 8, 8, 9)), ("r9 = r9 + r10 (count - 1)", alu2(IADD, 9, 9, 10)),
            ("compare r9 >u 0", cmp_imm(UGT, 9, 0)), ("break the lanes whose compare failed", loop_break(st, False)),
            ("leave when no lane is left", JMP_NONE, 'after'), ("back to the body", JMP_ANY, 'body'),
            'after', ("after the loop: pop both levels (no last-read)", pop_levels(st, 2)),
            ("r2 = r1 << 2", shift_imm(2, 1, 2)), *address(4, 0, 2, "C + r2"), *store_tail(8, 4, st)], 16


T("spin256g32", 4.97, k_spin_1buf, (32, 256), 1, True, 32, 32, (), lambda i: _spin_sum(256) if i < 1024 else None,
  "request 48: spin256 over 32 workgroups (1024 lanes, one buffer): which groups finish?")


# ---------------------------------------------------------------- request 51: the time limit
def k_spin_prog_1buf(n, iters):
    """One buffer, any number of groups: r11 = rounds done, stored at C[g] in every round (no sum). The final value
    per lane shows how many rounds each group ran: equal everywhere = a per-task budget; falling with the group
    index = a fixed time from the job's start."""
    st = 12
    return [("prologue, common-store form (thread count at dword 2)", prologue(1, True)), (f"start the mask stack in r{st}", push_init(st)),
            ("r1 = threadgroup word 0 (workgroup ID x)", tg_load(1)), ("wait for the load", WAIT),
            (f"r1 = r1 << {log2(n)}", shift_imm(1, 1, log2(n))), ("r1 = r1 + r0 (g)", alu2(IADD, 1, 1, 0)),
            ("r2 = r1 << 2", shift_imm(2, 1, 2)), *address(4, 0, 2, "C + r2"),
            ("r11 = 0 (rounds done)", mov_imm(11, 0)), (f"r9 = {iters} (count)", mov_imm(9, iters)), ("r10 = 0xffffffff", mov_imm(10, 0xFFFFFFFF)),
            ("loop start: two mask levels", loop_begin(st)), 'body',
            ("r11 = r11 + 1", add_imm(11, 11, 1)), ("store r11 -> [r4:r5] (progress)", mem(True, U32, 11, 4)),
            ("r9 = r9 + r10 (count - 1)", alu2(IADD, 9, 9, 10)),
            ("compare r9 >u 0", cmp_imm(UGT, 9, 0)), ("break the lanes whose compare failed", loop_break(st, False)),
            ("leave when no lane is left", JMP_NONE, 'after'), ("back to the body", JMP_ANY, 'body'),
            'after', ("after the loop: pop both levels (no last-read)", pop_levels(st, 2)),
            ("skip the end when no lane is active", jump(JMP_NONE, 2 * 4)), ("epilogue: pop the mask stack (last-read)", pop_final(st)),
            ("jump to the end word", JMP, 'end')], 16


T("spin256g32prog", 4.98, k_spin_prog_1buf, (32, 256), 1, True, 32, 32, (), lambda i: 256 if i < 1024 else None,
  "request 51: 32 workgroups, per-round progress at C[g]: rounds per group")
for _nm, _kind, _why in (('spin256f5', 'k3fence', 'K3 (empty USC task on all clusters) with the fence bit'),
                         ('spin256f6', 'k4all', 'K4 (fenced DOUTC) on all clusters')):
    TESTS.append(dict(TESTS[[t['name'] for t in TESTS].index('spin256')], name=_nm, tail=_kind, note=f'request 51: spin256 with {_why}'))
TESTS.append(dict(TESTS[[t['name'] for t in TESTS].index('spin256prog')], name='spin256progf4', tail='c401k4',
                  note='request 51: spin256prog with request 47 f4 (K4 kicks c401): how far it gets'))


def build(t):
    fn = t['fn']
    arg = t['arg']
    items, nregs = fn(*arg) if isinstance(arg, tuple) else fn(arg)
    listing = assemble(items)
    code = code_bytes(listing)
    koff = t.get('koff', OFF['kernel'])
    assert OFF['kernel'] <= koff and koff % 64 == 0
    assert koff + len(code) <= (OFF['in_a'] if t['inputs'] else OFF['size']), "kernel too long for its slot"
    img = bytearray(OFF['size'])
    img[OFF['empty']:OFF['empty'] + 66] = struct.pack("<33H", *empty_kernel())
    struct.pack_into("<IIII", img, OFF['eop_data'], OFF['empty'], 0x10, 0, 0)
    struct.pack_into("<IIII", img, OFF['eop_code'], bra_not_if1(2), HALT, pds_dout_a8(DOUTU, 0, DATA, 0, end=True, cc=True), HALT)
    struct.pack_into("<IIII", img, OFF['fence_code'], bra_not_if1(2), HALT, pds_dout_a8(DOUTC, 0, DATA, 0), HALT)
    bdata, bcode, _, _ = binding(t['nbuf'])
    assert len(bdata) <= 16 and len(bcode) <= 8
    struct.pack_into(f"<{len(bdata)}I", img, OFF['bind_data'], *bdata)
    struct.pack_into(f"<{len(bcode)}I", img, OFF['bind_code'], *bcode)
    kdata, kcode = kernel_pds(t['wgid'], t.get('pds_nregs', nregs), koff)
    struct.pack_into("<4I", img, OFF['kdata'], *kdata)
    struct.pack_into(f"<{len(kcode)}I", img, OFF['kcode'], *kcode)
    m = t['groups'] * t['n']
    vas = {'a': HEAP_VA + OFF['in_a'], 'b': HEAP_VA + OFF['in_b'], 'A': HEAP_VA + OFF['in_a'], 'B': HEAP_VA + OFF['in_b'], 'o': OUT_VA + 0x800}
    bufs = [vas[x] for x in t['inputs']] + [OUT_VA]
    if t['name'].startswith('carry'):
        bufs = [0xFFFFFFFFFFFFFF00]
    assert len(bufs) == t['nbuf']
    struct.pack_into(f"<{len(bufs)}Q", img, OFF['args'], *bufs)
    struct.pack_into("<IIII", img, OFF['count'], t['n'] | t['n'] << 16, 0, 0, 0)
    for x in (x for x in t['inputs'] if x != 'o'):
        assert 4 * m <= 0x400, "inputs larger than their slot: place them in their own pages"
        if x in ('A', 'B'):
            f = (lambda k: mm_a(k // 16, k % 16) & 0xFFFFFFFF) if x == 'A' else (lambda k: mm_b(k // 16, k % 16) & 0xFFFFFFFF)
            struct.pack_into("<256I", img, OFF['in_a' if x == 'A' else 'in_b'], *[f(k) for k in range(256)])
            continue
        f = a_val if x == 'a' else b_val
        struct.pack_into(f"<{m}I", img, OFF['in_a' if x == 'a' else 'in_b'], *[f(k) for k in range(m)])
    img[koff:koff + len(code)] = code
    s = stream(t['nbuf'], t.get('k0_nregs', nregs), t['wgid'], t['groups'], t['n'])
    if t.get('tail'):
        tail_variant(t['tail'], img, s)
    return dict(listing=listing, nregs=nregs, img=bytes(img), stream=s, bdata=bdata, bcode=bcode, kdata=kdata, kcode=kcode,
                words=m, bufs=bufs)


def expected(t, count):
    return [t['expect'](i) for i in range(count)]


def payload(t, out):
    b = build(t)
    sb = struct.pack(f"<{len(b['stream'])}I", *b['stream'])
    assert len(sb) <= 0x80
    span = {'ldcombo4': 16, 'vaddgid4x64': 512, 'cfcombo32': 64, 'forms32': 224, 'lim48r16': 64, 'ld8split': 512, 'spin256early': 512, 'spin256prog': 512, 'line360early': 512, 'spin256g32': 1024, 'spin256g32prog': 1024, 'spin256progf4': 512}.get(t['name'], b['words'])
    readback = max(8, min(1024, (span + 7) // 8 * 8 + 8))
    exp = [SENTINEL if v is None else 0xFFFFFFFF if isinstance(v, str) else v for v in expected(t, readback)]
    lines = [f"stream_hex {sb.hex()}", "pds_hex 000000d3", f"usc_hex {b['img'].hex()}", f"usc_va {HEAP_VA:#x}",
             f"out_va {OUT_VA:#x}", f"out_init {SENTINEL:#x}", "pds_code_va 0x201000", "pds_data_va 0x201000",
             f"w244 {t.get('w244', 0x00900004):#010x}", "cmask 0xff"]
    with open(out, "x") as f:
        f.write("\n".join(lines) + "\n")
    # sidecar for the checker (the payload keeps j81_j2c_payload.py's keys): fill the whole output page with the
    # sentinel before the job, read back `read_words` words, compare with `expect_hex`
    with open(out + ".expect", "x") as f:
        f.write(f"fill_words 1024\nfill_value {SENTINEL:#x}\nread_words {readback}\n"
                "expect_hex " + struct.pack(f"<{readback}I", *exp).hex() + "\n")


def dump(t):
    b = build(t)
    print(f"# {t['name']}: {t['note']}; {t['groups']} workgroup(s) of {t['n']}; registers {b['nregs']}")
    for off, ws, note in b['listing']:
        if note == 'padding':
            print(f"+{off:#05x}  c000 x{len(ws)}  padding")
        else:
            print(f"+{off:#05x}  {' '.join(f'{w:04x}' for w in ws):<40} {note}")
    print("stream:", ' '.join(f"{w:08x}" for w in b['stream']))
    print("binding data:", ' '.join(f"{w:08x}" for w in b['bdata']), "| code:", ' '.join(f"{w:08x}" for w in b['bcode']))
    print("kernel data:", ' '.join(f"{w:08x}" for w in b['kdata']), "| code:", ' '.join(f"{w:08x}" for w in b['kcode']))


def grid():
    """Encoder grid for comparison against Orchard's C encoders (g9p_isa.h with g5p_usc_g4p = true)."""
    rows = []
    for st in (3, 4, 6, 7):
        rows += [("push_init", st, push_init(st)), ("pop", st, pop_final(st)), ("pop_levels1", st, pop_levels(st, 1)),
                 ("pop_levels2", st, pop_levels(st, 2)), ("push_if", st, push_if(st)), ("else", st, else_(st)),
                 ("loop_begin", st, loop_begin(st)), ("loop_break0", st, loop_break(st, False))]
    for imm in (0, 1, 3, 5, 0x2A, 0x203100, 0xCAFE0001, 0xFFFFFFFF, 0xC0FFEE01, 0x01008000):
        rows.append(("mov_imm2", imm, mov_imm(2, imm)))
    for dst, a, n in ((1, 0, 2), (2, 1, 2), (1, 1, 5), (1, 1, 2), (1, 1, 6)):
        rows.append(("shl", (dst, a, n), shift_imm(dst, a, n)))
    for dst, u, idx in ((2, 0, 1), (2, 2, 1), (4, 0, 2), (4, 2, 2), (4, 4, 2)):
        rows.append(("addr", (dst, u, idx), [w for i in addr(dst, u, idx) for w in i]))
    for store, reg, pair in ((True, 0, 2), (True, 2, 0), (True, 3, 4), (False, 4, 2), (False, 3, 4), (False, 6, 4), (True, 4, 2), (True, 1, 4), (True, 5, 2)):
        rows.append(("mem", (store, reg, pair), mem(store, U32, reg, pair)))
    rows += [("tg_load", 1, tg_load(1)), ("add_imm", (4, 4, 0x2A), add_imm(4, 4, 0x2A)), ("add_imm", (5, 5, 1), add_imm(5, 5, 1)),
             ("add_imm", (4, 4, 1), add_imm(4, 4, 1)), ("alu2", "iadd 1 1 0", alu2(IADD, 1, 1, 0)),
             ("alu2", "iadd 4 4 5 k", alu2(IADD, 4, 4, 5, True)), ("alu2", "iadd 3 3 6 k", alu2(IADD, 3, 3, 6, True)),
             ("alu2", "iadd 4 4 6", alu2(IADD, 4, 4, 6)), ("alu2", "and 4 0 4", alu2(AND, 4, 0, 4)),
             ("cmp_imm", "ugt 4 0", cmp_imm(UGT, 4, 0)), ("cmp_imm", "eq 4 1", cmp_imm(EQ, 4, 1)),
             ("prologue", "1 0", prologue(1, False)), ("prologue", "1 1", prologue(1, True)), ("prologue", "2 0", prologue(2, False)),
             ("prologue", "3 0", prologue(3, False)), ("prologue", "3 1", prologue(3, True))]
    for name, arg, ws in rows:
        print(name, arg if not isinstance(arg, tuple) else ','.join(map(str, arg)), ' '.join(f"{w:04x}" for w in ws))

T("matk4", 4.54, k_matmul, (32, 4), 3, True, 8, 32, ('A', 'B'), lambda i, k=4: mm_c(i, k) if i < 256 else None,
  "bisect (ours): matmul16 with 4 iterations")
T("matk8", 4.58, k_matmul, (32, 8), 3, True, 8, 32, ('A', 'B'), lambda i, k=8: mm_c(i, k) if i < 256 else None,
  "bisect (ours): matmul16 with 8 iterations")
T("matk12", 4.62, k_matmul, (32, 12), 3, True, 8, 32, ('A', 'B'), lambda i, k=12: mm_c(i, k) if i < 256 else None,
  "bisect (ours): matmul16 with 12 iterations")


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'list'
    if cmd == 'list':
        for t in sorted(TESTS, key=lambda t: t['risk']):
            print(f"{t['name']:<12} risk {t['risk']:<4} {t['groups']}x{t['n']:<5} {t['note']}")
    elif cmd == 'dump':
        dump(next(t for t in TESTS if t['name'] == sys.argv[2]))
    elif cmd == 'payload':
        payload(next(t for t in TESTS if t['name'] == sys.argv[2]), sys.argv[3])
    elif cmd == 'grid':
        grid()


if __name__ == '__main__':
    main()
