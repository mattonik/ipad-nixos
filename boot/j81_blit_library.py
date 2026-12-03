#!/usr/bin/env python3
"""J81 compute 2D blit kernels (request 79 t2/t4): fill, copy-rect and premultiplied src-over blend on the output page.
Built on research/2026-11-28-j81-request48-cutoff-result/j81_kernel_library.py (the proven A8 encoders, binding, stream).
usage: j81_blit_library.py list | dump NAME | payload NAME OUT_FILE   (writes OUT_FILE and OUT_FILE.expect)
Every kernel is built only from forms proven on J81 (imul, add, shifts, and, mov-immediate, loads/stores with a 64-bit address pair)."""
import importlib.util, struct, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("kl", ROOT / "research/2026-11-28-j81-request48-cutoff-result/j81_kernel_library.py")
kl = importlib.util.module_from_spec(spec); spec.loader.exec_module(kl)
M32 = 0xFFFFFFFF
FILL_COLOUR = 0xFF3366CC


def k_blfill(n, k, stride, colour=FILL_COLOUR, groups=1):
    """dst[wg*stride + 4*(lane + n*j)] = colour for j in 0..k-1 (dst = common dwords 0,1 = the output page, stride in bytes)."""
    st = 7
    t = [("prologue, common-store form (thread count at dword 2)", kl.prologue(1, True)), (f"start the mask stack in r{st}", kl.push_init(st)),
         ("r1 = threadgroup word 0 (workgroup ID x)", kl.tg_load(1)), ("wait for the load", kl.WAIT),
         (f"r2 = {stride:#x} (row stride)", kl.mov_imm(2, stride)), ("r1 = r1 * r2 (row offset)", kl.alu2(kl.IMUL, 1, 1, 2)),
         ("r3 = r0 << 2", kl.shift_imm(3, 0, 2)), ("r1 = r1 + r3 (byte offset)", kl.alu2(kl.IADD, 1, 1, 3)),
         (f"r3 = {colour:#x} (colour)", kl.mov_imm(3, colour))]
    if k > 1:
        t.append((f"r2 = {4 * n:#x} (pixel step)", kl.mov_imm(2, 4 * n)))
    t.append(("skip the stores when no lane is active", kl.JMP_NONE, 'epi'))
    for j in range(k):
        t += [*kl.address(4, 0, 1, f"dst + r1 (pixel {j})"), (f"store r3 -> [r4:r5] (pixel {j})", kl.mem(True, kl.U32, 3, 4))]
        if j < k - 1:
            t.append(("r1 = r1 + r2 (next pixel)", kl.alu2(kl.IADD, 1, 1, 2)))
    t += ['epi', (f"epilogue: pop the mask stack r{st} (last-read)", kl.pop_final(st)), ("jump to the end word", kl.JMP, 'end')]
    return t, 8


def k_blcopy(n, k):
    """out[wg*(4 n k) + 4*(lane + n*j)] = src[same offset]: src = common dwords 0,1 (heap input A), out = dwords 2,3; count at dword 4."""
    st = 7
    t = [("prologue, common-store form (thread count at dword 4)", kl.prologue(2, True)), (f"start the mask stack in r{st}", kl.push_init(st)),
         ("r1 = threadgroup word 0 (workgroup ID x)", kl.tg_load(1)), ("wait for the load", kl.WAIT),
         (f"r2 = {4 * n * k:#x} (row stride)", kl.mov_imm(2, 4 * n * k)), ("r1 = r1 * r2 (row offset)", kl.alu2(kl.IMUL, 1, 1, 2)),
         ("r3 = r0 << 2", kl.shift_imm(3, 0, 2)), ("r1 = r1 + r3 (byte offset)", kl.alu2(kl.IADD, 1, 1, 3))]
    if k > 1:
        t.append((f"r2 = {4 * n:#x} (pixel step)", kl.mov_imm(2, 4 * n)))
    t.append(("skip when no lane is active", kl.JMP_NONE, 'epi'))
    for j in range(k):
        t += [*kl.address(4, 0, 1, f"src + r1 (pixel {j})"), (f"load r3 <- [r4:r5] (pixel {j})", kl.mem(False, kl.U32, 3, 4)), ("wait for the load", kl.WAIT),
              *kl.address(4, 2, 1, f"dst + r1 (pixel {j})"), (f"store r3 -> [r4:r5] (pixel {j})", kl.mem(True, kl.U32, 3, 4))]
        if j < k - 1:
            t.append(("r1 = r1 + r2 (next pixel)", kl.alu2(kl.IADD, 1, 1, 2)))
    t += ['epi', (f"epilogue: pop the mask stack r{st} (last-read)", kl.pop_final(st)), ("jump to the end word", kl.JMP, 'end')]
    return t, 8


def k_blfillcs(n, k):
    """blfill with the row stride and the colour taken from the common store (request 82 t3/t4): two buffers bound: dst = dwords 0,1
    (u64), dword 2 = colour, dword 3 = stride (bytes); thread count at dword 4. Per call only the blob copies of the argument table
    (+0x240 dst, +0x248 colour, +0x24c stride) and the thread count (+0x280) change; rows = KERNEL3 + 1."""
    st = 7
    t = [("prologue, common-store form (thread count at dword 4)", kl.prologue(2, True)), (f"start the mask stack in r{st}", kl.push_init(st)),
         ("r1 = threadgroup word 0 (workgroup ID x)", kl.tg_load(1)), ("wait for the load", kl.WAIT),
         ("r2 = common dword 3 (row stride)", kl.mov_cs(2, 3)), ("r1 = r1 * r2 (row offset)", kl.alu2(kl.IMUL, 1, 1, 2)),
         ("r3 = r0 << 2", kl.shift_imm(3, 0, 2)), ("r1 = r1 + r3 (byte offset)", kl.alu2(kl.IADD, 1, 1, 3)),
         ("r3 = common dword 2 (colour)", kl.mov_cs(3, 2))]
    if k > 1:
        t.append((f"r2 = {4 * n:#x} (pixel step)", kl.mov_imm(2, 4 * n)))
    t.append(("skip the stores when no lane is active", kl.JMP_NONE, 'epi'))
    for j in range(k):
        t += [*kl.address(4, 0, 1, f"dst + r1 (pixel {j})"), (f"store r3 -> [r4:r5] (pixel {j})", kl.mem(True, kl.U32, 3, 4))]
        if j < k - 1:
            t.append(("r1 = r1 + r2 (next pixel)", kl.alu2(kl.IADD, 1, 1, 2)))
    t += ['epi', (f"epilogue: pop the mask stack r{st} (last-read)", kl.pop_final(st)), ("jump to the end word", kl.JMP, 'end')]
    return t, 8


def k_blgrad(n, k, stride):
    """A 2D gradient (visible demo): workgroup = row y, lane l, pixel j: x = l + n*j; word = (x * 85 >> 9) << 16 | (y * 255 >> 11) << 8 | 0x80
    (the display's byte order B, G, R, X: red grows to the right, green downwards, constant blue). dst = common dwords 0,1; stride in bytes."""
    st = 15
    t = [("prologue, common-store form (thread count at dword 2)", kl.prologue(1, True)), (f"start the mask stack in r{st}", kl.push_init(st)),
         ("r1 = threadgroup word 0 (workgroup ID x = row)", kl.tg_load(1)), ("wait for the load", kl.WAIT),
         ("r10 = 255", kl.mov_imm(10, 255)), ("r9 = row * 255", kl.alu2(kl.IMUL, 9, 1, 10)), ("r9 = r9 >> 11 (green)", kl.shift_imm(9, 9, 11, right=True)),
         ("r9 = r9 << 8", kl.shift_imm(9, 9, 8)), ("r12 = 0x80 (blue)", kl.mov_imm(12, 0x80)), ("r9 = r9 + blue", kl.alu2(kl.IADD, 9, 9, 12)),
         (f"r2 = {stride:#x} (row stride)", kl.mov_imm(2, stride)), ("r1 = row * stride", kl.alu2(kl.IMUL, 1, 1, 2)),
         ("r3 = r0 << 2", kl.shift_imm(3, 0, 2)), ("r1 = r1 + r3 (byte offset)", kl.alu2(kl.IADD, 1, 1, 3)),
         ("r8 = 85", kl.mov_imm(8, 85)), (f"r11 = {4 * n:#x} (pixel step)", kl.mov_imm(11, 4 * n)),
         ("skip the stores when no lane is active", kl.JMP_NONE, 'epi')]
    for j in range(k):
        t += [(f"r6 = {n * j}", kl.mov_imm(6, n * j)), ("r6 = r6 + lane (x)", kl.alu2(kl.IADD, 6, 6, 0)), ("r6 = r6 * 85", kl.alu2(kl.IMUL, 6, 6, 8)),
              ("r6 = r6 >> 9 (red)", kl.shift_imm(6, 6, 9, right=True)), ("r6 = r6 << 16", kl.shift_imm(6, 6, 16)), ("r6 = r6 + green/blue", kl.alu2(kl.IADD, 6, 6, 9)),
              *kl.address(4, 0, 1, f"dst + r1 (pixel {j})"), (f"store r6 -> [r4:r5] (pixel {j})", kl.mem(True, kl.U32, 6, 4))]
        if j < k - 1:
            t.append(("r1 = r1 + r11 (next pixel)", kl.alu2(kl.IADD, 1, 1, 11)))
    t += ['epi', (f"epilogue: pop the mask stack r{st} (last-read)", kl.pop_final(st)), ("jump to the end word", kl.JMP, 'end')]
    return t, 16


def k_blfillrep(n, r):
    """Store-budget kernel (request 83 J3): 4 r workgroups of n lanes; workgroup g stores (g >> 2) into quarter (g & 3) of the output page at word lane + 256 * (g & 3)
    (n = 256: the whole page). If every workgroup runs, all words end up r - 1 (the last wave to run decides which value, so the count of words equal to r - 1 and the
    maximum value show how many workgroups completed before the cut-off)."""
    st = 7
    t = [("prologue, common-store form (thread count at dword 2)", kl.prologue(1, True)), (f"start the mask stack in r{st}", kl.push_init(st)),
         ("r1 = threadgroup word 0 (workgroup ID x)", kl.tg_load(1)), ("wait for the load", kl.WAIT),
         ("r3 = 3", kl.mov_imm(3, 3)), ("r2 = r1 & 3 (quarter)", kl.alu2(kl.AND, 2, 1, 3)), ("r1 = r1 >> 2 (repetition)", kl.shift_imm(1, 1, 2, right=True)),
         ("r2 = r2 << 10 (quarter * 1024 bytes)", kl.shift_imm(2, 2, 10)), ("r3 = r0 << 2", kl.shift_imm(3, 0, 2)), ("r2 = r2 + r3 (byte offset)", kl.alu2(kl.IADD, 2, 2, 3)),
         ("skip when no lane is active", kl.JMP_NONE, 'epi'),
         *kl.address(4, 0, 2, "out + r2"), ("store r1 (repetition) -> [r4:r5]", kl.mem(True, kl.U32, 1, 4)),
         'epi', (f"epilogue: pop the mask stack r{st} (last-read)", kl.pop_final(st)), ("jump to the end word", kl.JMP, 'end')]
    return t, 8


def blend_ref(s, d):
    """Premultiplied src-over per word, two channels per 32-bit lane (0x00ff00ff), exactly the kernel's arithmetic."""
    m, bias = 0x00FF00FF, 0x00800080
    ia = ((((s * M32) & M32) + M32) & M32) >> 24      # 255 - alpha = (~s) >> 24
    def half(x):
        x = (x * ia) & M32
        x = (x + bias) & M32
        x = (x + (((x >> 8)) & m)) & M32
        return ((x >> 8) & m)
    rl = half(d & m)
    rh = half((d >> 8) & m)
    return (s + rl + ((rh << 8) & M32)) & M32


def blend_src(i):
    a = (i * 4 + 3) & 0xFF
    f = (i * 37 + 11) % 256
    chan = lambda q: (a * ((f + 53 * q) % 256) // 255) & 0xFF
    return a << 24 | chan(0) << 16 | chan(1) << 8 | chan(2)


def k_blblend():
    """out[i] = blend(src[i], out[i]) for one workgroup (plain launch, lane = i): src = dwords 0,1 (heap input A), out = dwords 2,3 (the
    output page, prefilled with the sentinel as destination); count at dword 4. 16 registers."""
    st = 15
    m_, bias, mone = 7, 8, 12
    t = [("prologue (thread count at dword 4)", kl.prologue(2, False)), (f"start the mask stack in r{st}", kl.push_init(st)),
         ("r1 = r0 << 2 (byte offset)", kl.shift_imm(1, 0, 2)),
         ("r12 = 0xffffffff (-1)", kl.mov_imm(mone, M32)), ("r7 = 0x00ff00ff", kl.mov_imm(m_, 0x00FF00FF)), ("r8 = 0x00800080 (bias)", kl.mov_imm(bias, 0x00800080)),
         *kl.address(2, 0, 1, "src + r1"), ("load r4 <- src", kl.mem(False, kl.U32, 4, 2)), ("wait for the load", kl.WAIT),
         *kl.address(2, 2, 1, "out + r1"), ("load r5 <- dst", kl.mem(False, kl.U32, 5, 2)), ("wait for the load", kl.WAIT),
         ("r6 = r4 * -1", kl.alu2(kl.IMUL, 6, 4, mone)), ("r6 = r6 + -1 (= ~src)", kl.alu2(kl.IADD, 6, 6, mone)), ("r6 = r6 >> 24 (255 - alpha)", kl.shift_imm(6, 6, 24, right=True)),
         ("r9 = r5 & mask (dst channels 0 and 2)", kl.alu2(kl.AND, 9, 5, m_)), ("r10 = r5 >> 8", kl.shift_imm(10, 5, 8, right=True)), ("r10 = r10 & mask (dst channels 1 and 3)", kl.alu2(kl.AND, 10, 10, m_))]
    for x in (9, 10):
        t += [(f"r{x} = r{x} * ia", kl.alu2(kl.IMUL, x, x, 6)), (f"r{x} = r{x} + bias", kl.alu2(kl.IADD, x, x, bias)),
              ("r11 = r%d >> 8" % x, kl.shift_imm(11, x, 8, right=True)), ("r11 = r11 & mask", kl.alu2(kl.AND, 11, 11, m_)),
              (f"r{x} = r{x} + r11", kl.alu2(kl.IADD, x, x, 11)), (f"r{x} = r{x} >> 8", kl.shift_imm(x, x, 8, right=True)), (f"r{x} = r{x} & mask", kl.alu2(kl.AND, x, x, m_))]
    t += [("r10 = r10 << 8", kl.shift_imm(10, 10, 8)), ("r13 = r9 + r10", kl.alu2(kl.IADD, 13, 9, 10)), ("r13 = r13 + src", kl.alu2(kl.IADD, 13, 13, 4)),
          ("skip the store when no lane is active", kl.JMP_NONE, 'epi'), ("store r13 -> [out + r1]", kl.mem(True, kl.U32, 13, 2)),
          'epi', (f"epilogue: pop the mask stack r{st} (last-read)", kl.pop_final(st)), ("jump to the end word", kl.JMP, 'end')]
    return t, 16


def rows(n, k, groups, stride):
    def exp(i):
        r, c = divmod(i, stride // 4)
        return FILL_COLOUR if r < groups and c < n * k else None
    return exp


TESTS = {}
def add(name, fn, arg, nbuf, wgid, groups, n, inputs, expect, read, note, **extra):
    TESTS[name] = dict(name=name, risk=5, fn=fn, arg=arg, nbuf=nbuf, wgid=wgid, groups=groups, n=n, inputs=inputs, expect=expect, note=note, read=read, **extra)

add("blfill4x64k4", k_blfill, (64, 4, 1024, FILL_COLOUR), 1, True, 4, 64, (), rows(64, 4, 4, 1024), 1024, "fill: 4 rows x 64 lanes x 4 pixels (stride 0x400): constants, imul row offset, pixel step")
add("blfill1x64k4", k_blfill, (64, 4, 1024, FILL_COLOUR), 1, True, 1, 64, (), rows(64, 4, 1, 1024), 264, "fill: one group, 64 lanes x 4 pixels")
add("blfill4x256", k_blfill, (256, 1, 1024, FILL_COLOUR), 1, True, 4, 256, (), rows(256, 1, 4, 1024), 1024, "fill: 256 lanes per group (never run on J81; Apple's limit is 512)")
add("blrows1024", k_blfill, (1, 1, 4, FILL_COLOUR), 1, True, 1024, 1, (), lambda i: FILL_COLOUR if i < 1024 else None, 1024, "fill: 1024 workgroups of one lane (group count above the proven 64)")
add("blfillcs4x256", k_blfillcs, (256, 1), 2, True, 4, 256, ('o',), rows(256, 1, 4, 1024), 1024, "fill with stride and colour from the common store (request 82): 4 rows x 256 lanes on the output page", args=(kl.OUT_VA, FILL_COLOUR, 1024))
add("blfbfill", k_blfillcs, (256, 1), 2, True, 256, 256, ('o',), lambda i: None, 8, "the framebuffer fill image (request 82): 256 rows x 256 lanes, dst/colour/stride/lanes/rows patched by f3fb; the output page stays the sentinel", args=(kl.OUT_VA, FILL_COLOUR, 1024))
for _r in (16, 256, 2048):
    add(f"blfillrep{_r}", k_blfillrep, (256, _r), 1, True, 4 * _r, 256, (), (lambda r: lambda i: r - 1 if i < 1024 else None)(_r), 1024, f"store budget: {4 * _r} workgroups x 256 lanes, every word r - 1 = {_r - 1} when all complete")
add("blcopy2x64k2", k_blcopy, (64, 2), 2, True, 2, 64, ('a',), lambda i: kl.a_val(i) if i < 256 else None, 264, "copy: 2 rows x 64 lanes x 2 pixels from the heap input A to the output page", src_words=256)
add("blblend1x64", k_blblend, (), 2, False, 1, 64, ('a',), lambda i: blend_ref(blend_src(i), kl.SENTINEL) if i < 64 else None, 72, "premultiplied src-over of 64 src pixels over the sentinel destination", src_fn=blend_src)
add("blgrad", k_blgrad, (256, 6, 6144), 1, True, 2048, 256, (), lambda i: None, 8, "the gradient (visible demo): 2048 rows x 256 lanes x 6 pixels, 1536 x 2048 pixels, stride 6144")


def build(t):
    tt = dict(t, fn=t['fn'], arg=t['arg'])
    items, nregs = (t['fn'](*t['arg']) if isinstance(t['arg'], tuple) else t['fn'](t['arg']))
    b = kl.build(dict(t))
    img = bytearray(b['img'])
    if t.get('args'):
        dst, col, stride = t['args']
        struct.pack_into("<QII", img, kl.OFF['args'], dst, col, stride)
    if t.get('src_words'):
        struct.pack_into(f"<{t['src_words']}I", img, kl.OFF['in_a'], *[kl.a_val(k) for k in range(t['src_words'])])
    if t.get('src_fn'):
        struct.pack_into(f"<{t['groups'] * t['n']}I", img, kl.OFF['in_a'], *[t['src_fn'](k) & M32 for k in range(t['groups'] * t['n'])])
    b['img'] = bytes(img)
    return b


def payload(t, out):
    b = build(t)
    sb = struct.pack(f"<{len(b['stream'])}I", *b['stream'])
    assert len(sb) <= 0x80
    read = t['read']
    exp = [kl.SENTINEL if v is None else v for v in (t['expect'](i) for i in range(read))]
    lines = [f"stream_hex {sb.hex()}", "pds_hex 000000d3", f"usc_hex {b['img'].hex()}", f"usc_va {kl.HEAP_VA:#x}", f"out_va {kl.OUT_VA:#x}",
             f"out_init {kl.SENTINEL:#x}", "pds_code_va 0x201000", "pds_data_va 0x201000", f"w244 {t.get('w244', 0x00900004):#010x}", "cmask 0xff"]
    Path(out).write_text("\n".join(lines) + "\n")
    Path(str(out) + ".expect").write_text(f"fill_words 1024\nfill_value {kl.SENTINEL:#x}\nread_words {read}\nexpect_hex " + struct.pack(f"<{read}I", *exp).hex() + "\n")


def dump(t):
    b = build(t)
    print(f"# {t['name']}: {t['note']}; {t['groups']} workgroup(s) of {t['n']}; registers {b['nregs']}; kernel {sum(len(w) for _, w, _ in b['listing']) * 2} bytes")
    for off, ws, note in b['listing']:
        print(f"+{off:#05x}  {' '.join(f'{w:04x}' for w in ws):<40} {note}")


if __name__ == '__main__':
    if sys.argv[1] == 'list':
        print("\n".join(TESTS))
    elif sys.argv[1] == 'dump':
        dump(TESTS[sys.argv[2]])
    elif sys.argv[1] == 'payload':
        payload(TESTS[sys.argv[2]], sys.argv[3])
