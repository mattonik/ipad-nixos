#!/bin/bash
# usage: j81_g2c_run.sh BLOB COMPUTE_NAME LOG_SUFFIX   (module h80. One boot, two experiments: first the blob's compute job (f3j1, read back twice, e.g. spin256q1 = request 48 ladder step 2), then G2 (empty TA + 3D clear) with the diagnostics g2x (RGX registers) and g2t (the firmware's trace records). BLOB = f3a-blob-20261128lib-BLOB built with the compute payload COMPUTE_NAME and the .gfx payload)
set -u
cd /Users/martinp/Work/Sandbox/ipadlinux/ipad-nixos
BLOB=$1; CN=$2; SUF=$3
MOD=${MOD:-artifacts/live/gcroot-j81-gpu-h85}
P=artifacts/live/private/lib36/payloads/$CN.payload.expect
RW=$(awk '$1=="read_words"{print $2}' $P); Q=$(( (RW + 7) / 8 ))
LOG=artifacts/live/private/j81-gpu-run-20261128-g2c-$BLOB-$SUF
steps="f3alloc f3upload f3load w1 w2a h0 h1 h2 h3pb h4 h5 h6 h7f2 h8 h9 h10 h11 f3poll f3poll f3poll f3poll f3trc f3drn f3sum f3ctl f3dcE f3dcp f3dcp f3dcS f3dcp f3dcp f3dcp f3dcp f3ctl f3x1a g0r f3trc f3drn f3j1 f3n2 f3n1"
for i in $(seq 1 12); do steps="$steps f3j1p"; done
steps="$steps f3j2r"; for i in $(seq 1 $Q); do steps="$steps f3j2q"; done
for i in $(seq 1 8); do steps="$steps f3poll"; done
steps="$steps f3j2r"; for i in $(seq 1 $Q); do steps="$steps f3j2q"; done
steps="$steps g1pm g1ta"
for i in $(seq 1 12); do steps="$steps g1p"; done
steps="$steps g2fr g2pc"
for i in $(seq 1 12); do steps="$steps g2p"; done
steps="$steps g2pc g2ev g2kick g2pc g2ev g2p"
for i in $(seq 1 13); do steps="$steps g2s"; done
steps="$steps g2r g2x g2x"
for i in $(seq 1 27); do steps="$steps g2t"; done
steps="$steps g0r f3x1a f3x1c f3ctl f3bif f3pc f3trc f3sum f3fltA f3fltB"
W=(); for s in $steps; do W+=(--write $s); done
/opt/homebrew/bin/python3 boot/j81_gpu_run.py $LOG --module $MOD/j81-gpu.ko \
  --supervisor artifacts/live/gcroot-gpu-watchdog-supervisor-j81/bin/gpu-watchdog-supervisor \
  --f3a-blob artifacts/live/private/f3a-blob-20261128lib-$BLOB/j81-f3a.blob "${W[@]}" > /dev/null 2>&1
echo "run rc=$? log=$LOG"; grep -c INCOMPLETE $LOG/result.txt
python3 - "$LOG" "$P" "$RW" <<'PY'
import re, sys
log = open(sys.argv[1] + "/console.log", errors="replace").read().splitlines()
exp = dict(l.split(None, 1) for l in open(sys.argv[2]).read().splitlines() if l.strip())
rw = int(sys.argv[3]); h = bytes.fromhex(exp["expect_hex"].strip())
want = [int.from_bytes(h[4*i:4*i+4], "little") for i in range(rw)]
got = []
for l in log:
    if l.startswith("stage=after-write-f3j2q"):
        m = re.search(r" mKg=([0-9a-f,]+)", l)
        if m: got += [int(x, 16) for x in m.group(1).split(",")]
for n, blk in enumerate((got[:rw], got[rw:2*rw]), 1):
    if len(blk) < rw: print(f"compute read-back {n}: only {len(blk)} of {rw} words"); continue
    bad = [i for i in range(rw) if blk[i] != want[i]]
    stored = sum(1 for w in blk if w != 0xdead0001)
    print(f"compute read-back {n} ({'right after the job' if n == 1 else 'about 2 s later'}): {'PASS' if not bad else 'FAIL'}: {rw - len(bad)} of {rw} words right, {stored} words differ from the sentinel")
def lab(k, title, last=False):
    v = []
    for l in log:
        if l.startswith("stage=after-write"):
            m = re.search(r" %s=([0-9a-f,]+)" % k, l)
            if m: v.append(m.group(1))
    v = list(dict.fromkeys(v))
    print(title); [print("  ", x) for x in (v[-2:] if last else v)]
lab("mKn", "g1p last (TA lane cons, prod, stamp0, stamp1, ch47+0x72c, rgn nz, tpc nz, PM+0x20):", True)
lab("mKo", "g2fr (3D lane cons, prod, stamp0, stamp1, TA stamp):")
lab("mKp", "g2p (3D lane cons, prod, stamp0, stamp1, ch48+0x72c, rgn nz, TA stamp):", True)
lab("mKq", "g2r (good, sentinel, other, first bad idx, its value, w0, w last, 0x3898):")
lab("mKs", "g2x (1: 0xf18 0xf38 0x618 0x620 0x628 0x6a0 0x6a8 0x6b0; 2: 0x6b8 0x1510 0x1550 0xc28 0x408 0x470 0x4a0 0x130; 3: 0x8238 0x1040 0x8388 0x4070 0xfd8 0xfc0 0x138 0x130):")
tr = []
for l in log:
    if l.startswith("stage=after-write-g2t"):
        m = re.search(r" mKr=([0-9a-f,]+)", l)
        if m: tr += [int(x, 16) for x in m.group(1).split(",")]
tr = tr[:216]
print("g2t: the last 24 firmware trace records, snapshot 5 ms after the 3D kick (9 words each: code first):")
for r in range(0, len(tr), 9): print("  ", " ".join("%08x" % x for x in tr[r:r+9]))
lab("mKu", "g2pc (3D useq pointer hits, first hit heap offset, value, 3D word index, ctx base, awaited mask [ctx+0xc], [ctx+0x10], TA hit word index):")
lab("mKv", "g2ev (hits, engine block, mask +0x2b8, pending +0x2bc, +0x2c0, debug copy +0x170, STATE+0):")
lab("mKw", "g2kick (3D stamp before, after 50 ms, lane cons, prod):")
lab("mKt", "g2s (ROOT+0x30 job/event ring: call 0 = producer, consumer, then words; 13 calls, 99 words):")
lab("mKf", "faults (0x130, 0x1430, 0x1438, 0x143c ...):", True)
PY
grep -E 'stage=failed' $LOG/console.log | head -3 | cut -c1-200
