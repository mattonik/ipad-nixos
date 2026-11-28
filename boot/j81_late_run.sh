#!/bin/bash
# usage: j81_late_run.sh NAME LOG_SUFFIX   (request 46 ladder step 0: one single-job kernel, TWO read-backs of the output page: right after the job and about 2 s later; g0r read-only look at the TA/3D lanes before and after. Module h77.)
set -u
cd /Users/martinp/Work/Sandbox/ipadlinux/ipad-nixos
N=$1; SUF=$2
MOD=${MOD:-artifacts/live/gcroot-j81-gpu-h77}
P=artifacts/live/private/lib36/payloads/$N.payload.expect
RW=$(awk '$1=="read_words"{print $2}' $P); Q=$(( (RW + 7) / 8 ))
steps="f3alloc f3upload f3load w1 w2a h0 h1 h2 h3pb h4 h5 h6 h7f2 h8 h9 h10 h11 f3poll f3poll f3poll f3poll f3trc f3drn f3sum f3ctl f3dcE f3dcp f3dcp f3dcS f3dcp f3dcp f3dcp f3dcp f3ctl f3x1a g0r f3trc f3drn f3j1 f3n2 f3n1"
for i in $(seq 1 12); do steps="$steps f3j1p"; done
steps="$steps f3j2r"; for i in $(seq 1 $Q); do steps="$steps f3j2q"; done
for i in $(seq 1 8); do steps="$steps f3poll"; done          # about 2 s of waiting
steps="$steps f3j2r"; for i in $(seq 1 $Q); do steps="$steps f3j2q"; done
steps="$steps g0r f3x1a f3x1c f3ctl f3bif f3pc f3trc f3sum f3fltA f3fltB"
W=(); for s in $steps; do W+=(--write $s); done
LOG=artifacts/live/private/j81-gpu-run-20261128-late-$N-$SUF
/opt/homebrew/bin/python3 boot/j81_gpu_run.py $LOG --module $MOD/j81-gpu.ko \
  --supervisor artifacts/live/gcroot-gpu-watchdog-supervisor-j81/bin/gpu-watchdog-supervisor \
  --f3a-blob artifacts/live/private/f3a-blob-20261128lib-$N/j81-f3a.blob "${W[@]}" > /dev/null 2>&1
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
    if len(blk) < rw: print(f"read-back {n}: only {len(blk)} of {rw} words"); continue
    bad = [i for i in range(rw) if blk[i] != want[i]]
    stored = sum(1 for w in blk if w != 0xdead0001)
    print(f"read-back {n} ({'right after the job' if n == 1 else 'about 2 s later'}): {'PASS' if not bad else 'FAIL'}: {rw - len(bad)} of {rw} words right, {stored} words differ from the sentinel")
for l in log:
    for k in ("mKk", "mJ1"):
        pass
ks = re.findall(r" mKk=([0-9a-f,]+)", "\n".join(log)); print("g0r (TA cons, prod, 3D cons, prod, ch47 +0x724, +0x72c, ch48 +0x724, +0x72c):"); [print("  ", k) for k in dict.fromkeys(ks)]
PY
