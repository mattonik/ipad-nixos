#!/usr/bin/env python3
"""Per-shot report for a boot/j81_multishot_run.sh log. usage: j81_multishot_check.py LOG BLOB:COMPUTE:KIND ..."""
import re, sys
from pathlib import Path

P = "artifacts/live/private/lib36/payloads/%s.payload.expect"
log = Path(sys.argv[1], "console.log").read_text(errors="replace").splitlines()
shots = [s.split(":") for s in sys.argv[2:]]
# split the console into shots at every f3rearm
parts, cur = [], []
for l in log:
    if l.startswith("stage=after-write-f3rearm"):
        parts.append(cur); cur = []
    cur.append(l)
parts.append(cur)
if len(parts) == len(shots) + 1 and not any(l.startswith("stage=after-write-f3alloc") or l.startswith("stage=after-write-f3upload") for l in parts[0]):
    parts = parts[1:]   # chained run (RESUME=2): the first shot itself starts with f3rearm, the leading part is only the wrapper preamble
print(f"{len(parts)} shot(s) seen in the log, {len(shots)} asked for")
for n, ((blob, cn, kind), lines) in enumerate(zip(shots, parts), 1):
    exp = dict(l.split(None, 1) for l in Path(P % cn).read_text().splitlines() if l.strip())
    rw = int(exp["read_words"]); h = bytes.fromhex(exp["expect_hex"].strip())
    want = [int.from_bytes(h[4 * i:4 * i + 4], "little") for i in range(rw)]
    got = []
    for l in lines:
        if l.startswith("stage=after-write-f3j2q"):
            m = re.search(r" mKg=([0-9a-f,]+)", l)
            if m: got += [int(x, 16) for x in m.group(1).split(",")]
    failed = [l for l in lines if l.startswith("stage=failed")]
    print(f"--- shot {n}: {blob} / {cn} / kind {kind}")
    for k, blk in enumerate((got[:rw], got[rw:2 * rw]), 1) if kind in ("g", "h", "x", "v", "w", "y", "z", "u", "k", "l", "n", "p", "q", "e", "r", "s", "f", "ff", "fx", "fi") else [(1, got[:rw])]:
        if len(blk) < rw: print(f"  compute read-back {k}: only {len(blk)} of {rw} words"); continue
        bad = [i for i in range(rw) if blk[i] != want[i]]
        print(f"  compute read-back {k}: {'PASS' if not bad else 'FAIL'}: {rw - len(bad)} of {rw} words right, {sum(1 for w in blk if w != 0xdead0001)} differ from the sentinel")
    if kind in ("g", "h", "x", "v", "w", "y", "z", "u", "k", "l", "n", "p", "q", "e", "r", "s", "f", "ff", "fx", "fi"):
        for st, title in (("f3x1a", "f3x1a (0x130, BIF bank0 0x12b0/0x12b8, bank1 0x12c0/0x12c8, BIF_MMU_STATUS 0x12d0, TEXAS 0x1430/0x1438)"), ("f3x1c", "f3x1c (high words 0x12b4 0x12bc 0x12c4 0x12cc 0x12d4 0x1434 0x143c 0x1294)"), ("f3x1b", "f3x1b (0x1288 0x1290 0x13e0 0xb50 0xb54 0x1200 0x130 0xb10)")):
            last = None
            for l in lines:
                if l.startswith(f"stage=after-write-{st} "):
                    m = re.search(r" mX.=([0-9a-f,]+)", l)
                    if m: last = m.group(1)
            if last: print(f"  {title}: {last}")
    if kind in ("n", "p", "q", "e", "r", "s", "f", "ff", "fx", "fi"):
        mt = []
        for l in lines:
            m = re.search(r" mMT=([0-9a-f,]+)", l)
            if m: mt.append(m.group(1))
        for name, part in (("after the TA", mt[:8]), ("at the stall", mt[8:16])):
            if part:
                words = ",".join(part).split(",")
                nz = sum(1 for w in words if int(w, 16))
                print(f"  g1mt macrotile array (aux page 0, words 0..63) {name}: {nz} non-zero of {len(words)}")
                for i in range(0, len(words), 8):
                    print(f"    [{i:02d}] " + " ".join(words[i:i + 8]))
        ev = None
        for l in lines:
            m = re.search(r" mEV=([0-9a-f,]+)", l)
            if m: ev = m.group(1)
        if ev: print("  g2evr (consumer, producer, nz words, first nz off/value, last nz off/value, ctl+0x14):", ev)
    if kind in ("p", "q", "e", "r", "s", "f", "ff", "fx", "fi"):
        for key, title in (("mMR", "g2mr (0xf20 0xf24 0xf28 0xf18 0xc38 0xc40 0x130 0x138 at the stall)"),):
            for l in lines:
                m = re.search(r" " + key + r"=([0-9a-f,]+)", l)
                if m: print(f"  {title}: {m.group(1)}")
        for key, title in (("mSR", "S record PM+0x80..0x13f"), ("mEX", "event ring words 40..71"), ("mPQ", "pool+0x3f000 w0-15 | pool+0x5000 w0-15"), ("mIS", "ISP/PM/BIF registers: [0x1038 0x3f8 0x360 0x370 0x298 0x1c8 0x388 0x380] [0x218 0x230 0x398 0x688 0x348 0x350 0x3a0 0x3a8] [0xf00 0xf08 0xf10 0x8 0x2000 0x2008 0x130 0x1040] [0x12d0 0x1358 0xb08 0xb10 0x3898 0x1430 0x1438 0x3c8] [0xf18 0xf20 0xf28 0xf30 0xf38 0xf80 0xf88 0xfa8] (TA end, stall, end)"), ("mPR", "RGX 0x1400 0x1408 0x1410 0x1418 0x1420 0x1428 | PM+0x4040 PM+0x4044 (TA end, stall)"), ("mPM", "PM set: control +0/+0x20, block list +0x4000/+0x4020, free list +0x8000/+0x8020 (first 6: TA end, last 6: stall)"), ("mWD", "watchdog state (BLK28 w0-7 | BLK28 w8,9 + 3D 0x730,0x734,0x738,0x778,0x77c,0x780 | TA/CL busy,flag + 3D 0x724,0x728,0x72c,0x73c | DM ctx0..3 w0-7)"), ("mRR", "regs 0x1268 0x1270 0x1280 0x2e0 0x230 0x218 0x398 0x130")):
            parts = []
            for l in lines:
                m = re.search(r" " + key + r"=([0-9a-f,]+)", l)
                if m: parts.append(m.group(1))
            if parts: print(f"  {title} (8 per line): " + " | ".join(parts[-6 if key == 'mSR' else -4 if key == 'mEX' else -7 if key == 'mWD' else -4 if key == 'mPQ' else -12 if key == 'mPM' else -2 if key == 'mPR' else -15 if key == 'mIS' else -1:]))
        for key, title in (("mED", "event ring buffer words"), ("mRH", "region header words")):
            parts = []
            for l in lines:
                m = re.search(r" " + key + r"=([0-9a-f,]+)", l)
                if m: parts.append(m.group(1))
            if parts: print(f"  {title} (8 per line): " + " | ".join(parts[-5 if key == 'mED' else -3:]))
    if kind == "m":
        for l in lines:
            m = re.search(r" mCR=([0-9a-f,]+)", l)
            if m: print("  g3clkr (OR of CLK_STATUS, n bit10, last bit10, n bit23, last bit23, TIMER t0, t1, first):", m.group(1))
    if kind in ("g", "h", "x", "v", "w", "y", "z", "u", "k", "l", "n", "p", "q", "e", "r", "s", "f", "ff", "fx", "fi"):
        for key, title in (("mKo", "g2fr"), ("mKp", "g2p last"), ("mKq", "g2r (good, sentinel, other, first bad idx, its value, word0, last word, word1)"), ("mKx", "g2ev2 (hits, then offset/next word pairs)")):
            v = []
            for l in lines:
                if l.startswith("stage=after-write"):
                    m = re.search(r" %s=([0-9a-f,]+)" % key, l)
                    if m: v.append(m.group(1))
            if v and key in ("mPD", "mRD", "mAX", "mRG", "mPF", "mCK", "mCW"): print(f"  {title}: " + " | ".join(v))
            elif v: print(f"  {title}: {v[-1]}")
    if kind in ("h", "x", "v", "w", "y", "z", "u", "k", "l", "n", "p", "q", "e", "r", "s", "f", "ff", "fx", "fi"):
        ctx = []
        for l in lines:
            if l.startswith("stage=after-write-g2ctx"):
                m = re.search(r" mKy=([0-9a-f,]+)", l)
                if m: ctx.append([int(x, 16) for x in m.group(1).split(",")])
        if len(ctx) == 48:
            a1 = [w for c in ctx[:24] for w in c][:186]; a2 = [w for c in ctx[24:] for w in c][:186]
            d = [(i, a1[i], a2[i]) for i in range(186) if a1[i] != a2[i]]
            print("  g2ctx: %d of 186 context words changed between 5 ms and the stall: %s" % (len(d), " ".join("%d:%08x->%08x" % x for x in d[:12])))
        for key, title in (("mKz", "g2rgn (rgn diffs, tpc diffs, up to 3 x offset/new)"), (r"mK\{", "g2x4 (0x210 0x218 0x220 0x230 0x390 0x398 0x130 0x130)"), (r"mK\}", "g1mk (compute output words 1008..1015: vertex markers 0x600D7E50+index)"), ("mPF", "g1pf (primitive block pool+0x1f000.., 8 words/call)"), ("mMT", "g1mt (macrotile array words 8n..8n+7 of aux page 0; 8 calls after the TA, 8 at the stall)"), ("mEV", "g2evr (event ring: consumer, producer, nonzero words, first nz offset/value, last nz offset/value, ctl+0x14)"), ("mCR", "g3clkr (OR of CLK_STATUS, samples with bit 10, last with bit 10, samples with bit 23, last with bit 23, TIMER t0, t1, first sample)"), ("mCW", "g3clkw (offset, CLK_CTRL hi before, written, read-back, variant B)"), ("mCK", "g3clk (offset, value; calls: CLK_STATUS 0x8, CLK_CTRL 0x0, 0x4, SIDEKICK_IDLE 0x3c8)"), ("mAX", "g1ax (call 0: aux page nz counts 4/word; calls 1-2: PM +0x80..0xbc)"), ("mRG", "g1rg (region flag bytes, 32 per call, 4 per word)"), ("mPD", "g1pd (pool non-zero words: offset,value x4; last call)"), ("mRD", "g1rd (RGN words 4n..4n+3, TPC words 4n..4n+3; last call)"), ("mK~", "g1pb (PM+0x20, PM+0x24, PM+0x10, pool nz, tpc nz, rgn diff, tpc diff, rgn nz)")):
            v = []
            for l in lines:
                if l.startswith("stage=after-write"):
                    m = re.search(r" %s=([0-9a-f,]+)" % key, l)
                    if m: v.append(m.group(1))
            if v and key in ("mPD", "mRD", "mAX", "mRG", "mPF", "mCK", "mCW"): print(f"  {title}: " + " | ".join(v))
            elif v: print(f"  {title}: {v[-1]}")
    if failed: print("  " + failed[0][:200])
