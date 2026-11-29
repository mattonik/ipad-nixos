#!/usr/bin/env python3
"""Request 62: find the functions in an arm64 disassembly that store to a given set of struct offsets
(the A8X 3D command fields the AGXG4G kext reads; see t3-command-fields.tsv), allowing for an unknown base
delta between the user-mode struct and the kernel's view of it.
input: `xcrun llvm-objdump -d --no-show-raw-insn FILE > FILE.dis` (or the ipsw/Ghidra listing in the same form)
usage: cfind.py FILE.dis [--min 6] [--offsets 0x9c,0x338,...]
output: one line per candidate function, most matches first (ties: smallest delta): entry, count, base register, delta, offsets.
self-test on the 19H394 AGXG4G text with the W offsets: the 3D builder 0xfffffff0066980d4 scores 11 of 16 at delta 0."""
import re
import sys

T = [0x9c, 0x338, 0x340, 0x348, 0x34c, 0x350, 0x3e0, 0x3e5, 0x3ea, 0x3ec, 0x3ef, 0x408, 0x410, 0x418, 0x420,
     0x330, 0x308, 0x310, 0x1d8, 0x1e8, 0x210, 0xa8, 0xb0, 0xb8]
args = sys.argv[1:]
src = args[0]
mn = int(args[args.index('--min') + 1]) if '--min' in args else 6
if '--offsets' in args:
    T = [int(x, 16) for x in args[args.index('--offsets') + 1].split(',')]
st = re.compile(r'^\s*([0-9a-f]+):\s+(?:[0-9a-f]{2} ){0,4}\s*(str|strb|strh|stur|sturb|sturh|stp)\s+.*\[(x\d+), #(-?0x[0-9a-f]+|-?\d+)\]')
fn = re.compile(r'^([0-9a-f]+) <(.*)>:$')
ent = re.compile(r'^\s*([0-9a-f]+):.*\b(stp\s+x29, x30|pacibsp|sub\s+sp, sp)')
funcs, cur, last_ret = [], None, True
for line in open(src, errors='replace'):
    m = fn.match(line.strip())
    if m:
        cur = [m.group(1) + ' ' + m.group(2), {}]
        funcs.append(cur)
        continue
    if cur is None or last_ret:
        e = ent.match(line)
        if e:
            cur = [e.group(1), {}]
            funcs.append(cur)
            last_ret = False
    if re.search(r'\sret\b', line):
        last_ret = True
    s = st.match(line)
    if s and cur is not None:
        off = int(s.group(4), 0)
        cur[1].setdefault(s.group(3), set()).add(off)
res = []
for name, regs in funcs:
    best = (0, 0, '', [])
    for reg, S in regs.items():
        for d in {s - t for s in S for t in T}:
            hit = [t for t in T if t + d in S]
            if len(hit) > best[0]:
                best = (len(hit), d, reg, hit)
    if best[0] >= mn:
        print(f'{name}\t{best[0]}\tbase {best[2]} delta {best[1]:#x}\t' + ','.join(hex(h) for h in best[3]))
