#!/bin/bash
# usage: j81_multishot_run.sh LOG_SUFFIX SHOT [SHOT ...]      (module h87, f3rearm: several shots in ONE boot, one DFU cycle)
# SHOT = BLOB:COMPUTE_NAME:KIND, KIND c = compute-only shot, d = compute + f3draw (Mandelbrot to the panel) (as j81_lib_run.sh), g = compute job + G2 3D clear (as j81_g2c_run.sh).
# Shot 1 runs the usual sequence (wrapper: precheck pmgr activate batch, then f3alloc f3upload f3load ...); every later shot is
# f3rearm activate batch f3uploadN f3load ... (the GPU domain is powered off and on again, software state reset, blob N uploaded).
# A hang or a failed step still ends the run (iPad resets); the check script reports the shots that finished. At most 6 shots.
set -u
cd /Users/martinp/Work/Sandbox/ipadlinux/ipad-nixos
SUF=$1; shift
MOD=${MOD:-artifacts/live/gcroot-j81-gpu-h87}
LIBP=artifacts/live/private/lib36/payloads
[ "$#" -ge 1 ] && [ "$#" -le 6 ] || { echo "1..6 shots"; exit 2; }
c_steps() {  # compute-only shot body after f3load: taken from j81_lib_run.sh so the two runners cannot drift
  local q=$1 body i
  body=$(sed -n 's/^steps="\(.*\)"$/\1/p' boot/j81_lib_run.sh | head -1)
  body=${body#f3alloc f3upload f3load }
  for i in $(seq 1 $q); do body="$body f3j2q"; done
  echo "$body f3j2z f3x1a f3x1c f3ctl f3bif f3pc f3trc f3sum f3fltA f3fltB"
}
g_steps() {
  local q=$1 x=${2:-0} s i
  s="w1 w2a h0 h1 h2 h3pb h4 h5 h6 h7f2 h8 h9 h10 h11 f3poll f3poll f3poll f3poll f3trc f3drn f3sum f3ctl f3dcE f3dcp f3dcp f3dcS f3dcp f3dcp f3dcp f3dcp f3ctl f3x1a g0r f3trc f3drn f3j1 f3n2 f3n1"
  for i in $(seq 1 12); do s="$s f3j1p"; done
  s="$s f3j2r"; for i in $(seq 1 $q); do s="$s f3j2q"; done
  for i in $(seq 1 8); do s="$s f3poll"; done
  s="$s f3j2r"; for i in $(seq 1 $q); do s="$s f3j2q"; done
  s="$s g1pm g1ta"; for i in $(seq 1 12); do s="$s g1p"; done
  if [ $x -ge 17 ]; then for i in $(seq 1 6); do s="$s g2pm"; done; fi   # ... and at the TA end
  if [ $x -ge 18 ]; then s="$s g2pr"; fi   # request 88
  if [ $x -ge 19 ]; then for i in $(seq 1 5); do s="$s g2is"; done; fi   # request 89: ISP state at the TA end
  if [ $x -ge 10 ]; then for i in $(seq 1 8); do s="$s g1mt"; done; fi   # request 69 rank 1: the macrotile array after the TA (aux page 0, 64 words)
  if [ $x -ge 4 ]; then s="$s g1mk g1pb"; fi
  if [ $x -ge 7 ]; then for i in $(seq 1 8); do s="$s g1pf"; done; fi   # request 61: the first primitive block
  if [ $x -ge 8 ]; then for i in $(seq 1 4); do s="$s g3clk"; done; fi   # batch CK: clock registers before the kick (one register per call)
  if [ $x -ge 6 ]; then for i in $(seq 1 3); do s="$s g1ax"; done; for i in $(seq 1 8); do s="$s g1rg"; done; fi   # request 60: PM aux page counts + scene record, region flag bytes
  if [ $x -ge 5 ]; then for i in $(seq 1 16); do s="$s g1pd"; done; for i in $(seq 1 4); do s="$s g1rd"; done; fi   # request 59: pool non-zero words (offset,value) + region/TPC words 0..15
  if [ $x -ge 9 ]; then s="$s g3clkw"; for i in $(seq 1 4); do s="$s g3clk"; done; fi   # batch CK2: AUTO into the OFF clock fields, then read the registers back before the kick
  s="$s g2fr g2pc"
  if [ $x -ge 1 ]; then for i in $(seq 1 24); do s="$s g2ctx"; done; fi
  for i in $(seq 1 12); do s="$s g2p"; done
  if [ $x -ge 8 ]; then for i in $(seq 1 4); do s="$s g3clk"; done; fi   # batch CK: at the stall
  if [ $x -ge 7 ]; then for i in $(seq 1 3); do s="$s g1ax"; done; fi   # S record after the 3D stall
  if [ $x -ge 1 ]; then for i in $(seq 1 24); do s="$s g2ctx"; done; s="$s g2rgn"; fi
  s="$s g2pc g2ev g2ev2 g2kick g2pc g2ev g2p"; for i in $(seq 1 13); do s="$s g2s"; done
  if [ $x -ge 10 ]; then for i in $(seq 1 8); do s="$s g1mt"; done; s="$s g2evr"; fi   # ... and again at the stall, plus the event ring
  if [ $x -ge 11 ]; then s="$s g2mr"; for i in $(seq 1 5); do s="$s g2evd"; done; for i in $(seq 1 3); do s="$s g2rgd"; done; fi   # request 70: ISP macrotile registers, event ring words 0..39, region words 0..23 at the stall
  if [ $x -ge 12 ]; then for i in $(seq 1 6); do s="$s g2sr"; done; s="$s g2rr"; fi
  if [ $x -ge 14 ]; then for i in $(seq 1 7); do s="$s g2wd"; done; fi
  if [ $x -ge 17 ]; then for i in $(seq 1 6); do s="$s g2pm"; done; fi   # request 85 rank 1: the PM set (control, block list, free list) at the stall
  if [ $x -ge 18 ]; then s="$s g2pr"; fi
  if [ $x -ge 19 ]; then for i in $(seq 1 5); do s="$s g2is"; done; fi   # ... at the stall
  if [ $x -ge 16 ]; then for i in $(seq 1 4); do s="$s g2pq"; done; fi   # request 81 rank 2: pool + 0x3f000 (ALIST leaf) and pool + 0x5000 words 0..15 at the stall   # request 72 rank 2: the watchdog's host-visible state (BLK28, 3D engine block, DM runner contexts) at the stall   # request 71: the whole S record (PM +0x80..0x13f) and the PM catalogue/config registers at the stall
  if [ $x -eq 13 ] || [ $x -eq 15 ]; then s="$s g2p g2p g2p g2p g2p g2p g2p g2p g2p g2p g2p g2p"; fi   # request 71 rank 1: extra settle time at the stall for the firmware watchdog (lockup detector blob)
  s="$s g2r"; if [ $x -ge 3 ]; then for i in $(seq 1 128); do s="$s g2tgt"; done; fi; s="$s g2x g2x"; for i in $(seq 1 27); do s="$s g2t"; done
  if [ $x -eq 13 ] || [ $x -eq 15 ]; then s="$s g2evr"; for i in $(seq 1 5); do s="$s g2evd"; done; for i in $(seq 1 4); do s="$s g2evx"; done; if [ $x -eq 15 ]; then for i in $(seq 1 7); do s="$s g2wd"; done; fi; fi   # request 71 rank 1: the event ring after the watchdog period (a type-4 locked-3D record)
  if [ $x -ge 19 ]; then for i in $(seq 1 5); do s="$s g2is"; done; fi   # ... and at the very end (after the settle time)
  s="$s g0r f3x1a f3x1c f3x1b f3ctl f3bif f3pc f3trc f3sum f3fltA f3fltB"
  if [ $x -eq 2 ]; then s="$s g2x4"; fi
  echo "$s"
}
steps=""; blobs=(); n=0
for shot in "$@"; do
  IFS=: read -r BLOB CN KIND <<<"$shot"
  n=$((n+1))
  RW=$(awk '$1=="read_words"{print $2}' $LIBP/$CN.payload.expect); Q=$(( (RW + 7) / 8 ))
  blobs+=(--f3a-blob artifacts/live/private/f3a-blob-20261128lib-$BLOB/j81-f3a.blob)
  if [ $n -eq 1 ] && [ "${RESUME:-0}" = 2 ]; then pre="f3rearm activate batch f3upload f3load"; elif [ $n -eq 1 ]; then pre="f3alloc f3upload f3load"; else pre="f3rearm activate batch f3upload$n f3load"; fi
  case $KIND in
    c) body=$(c_steps $Q);;
    g) body=$(g_steps $Q);;
    h) body=$(g_steps $Q 1);;   # g + g2ctx (3D runner context, 5 ms and at the stall) + g2rgn (region/TPC diff), request 55
    x) body=$(g_steps $Q 2);;
    v) body=$(g_steps $Q 3);;
    b) body=$(c_steps $Q); body=${body/ f3j1 / f3fb }; body=${body/ f3j2z/ f3j2z f3fbr f3fbi};;   # framebuffer fill (request 82): f3fb replaces f3j1 (GPU fill of the rectangle in the blob header), f3fbr reads the corners back in a step of its own
    bw) body=$(c_steps $Q); body=${body/ f3j1 / f3fbw f3fb }; body=${body/ f3j2z/ f3j2z f3fbr f3fbi};;   # framebuffer fill with a CPU pattern (and readback, which drains the write-combining buffer) first
    fr) body=$(c_steps $Q); body=${body/ f3j1 / f3fbi f3fbc }; body=${body/ f3j2z/ f3j2z f3fbi};;   # GPU read of the framebuffer WITHOUT a CPU pattern write (what the GPU left there)
    fc) body=$(c_steps $Q); body=${body/ f3j1 / f3fbi f3fbw f3fbc }; body=${body/ f3j2z/ f3j2z f3fbi};;   # framebuffer GPU read test (h110): f3fbi (mapping facts), f3fbw (CPU pattern into the framebuffer), f3fbc (the blcopy job reads it through the GPU mapping into the output page)
    fd) body="$(g_steps $Q 16) f3draw3";;   # a 3D shot + f3draw3 as the very last step: the 32 x 32 linear target scaled to the panel at (64, 64) (use a blob built with J81_RT_LINEAR=1)
    fi) body=$(g_steps $Q 19);;   # fx + g2is x5 at the TA end, at the stall (twice: before and after g2ctx) and at the very end (request 89 rank 1: the ISP position and status registers)
    fx) body=$(g_steps $Q 18);;   # ff + g2pr at the TA end and at the stall (request 88: PM catalogue companions 0x1400..0x1428)
    ff) body=$(g_steps $Q 17);;   # f + g2pm x6 at the TA end and at the stall (request 85)
    f) body=$(g_steps $Q 16);;   # r + g2pq x4 at the stall (request 81: host patches blob flags 0x4000/0x8000/0x10000, probe write mode, EOR poll)
    r) body=$(g_steps $Q 14);;   # q + g2wd x7 at the stall (request 72 rank 2); with a poll-probe blob (flag 0x2000) = request 72 rank 1
    s) body=$(g_steps $Q 15);;   # e + g2wd x7 after the lockup record (request 72 rank 2, lockup detector blob, LAST shot of a boot)
    q) body=$(g_steps $Q 12);;   # p + g2sr x6 + g2rr at the stall (request 71 rank 2)
    e) body=$(g_steps $Q 13);;   # q + settle time + g2evr + g2evd x5 at the very end (request 71 rank 1: lockup detector blob, LAST shot of a boot)
    p) body=$(g_steps $Q 11);;   # n + g2mr + g2evd x5 + g2rgd x3 at the stall (request 70)
    n) body=$(g_steps $Q 10);;   # g + g1mt x8 after the TA, g1mt x8 + g2evr after the stall (request 69 ranks 1 and 2)
    l) body=$(g_steps $Q 9);;   # k + g3clkw (CLK_CTRL hi AUTO write) before the kick (batch CK2)
    k) body=$(g_steps $Q 8);;   # u + g3clk x4 before the kick and x4 at the stall (batch CK)
    u) body=$(g_steps $Q 7);;   # z + g1pf x8 + g1ax x3 after the 3D (request 61)
    z) body=$(g_steps $Q 6);;   # y + g1ax x3 + g1rg x8 (request 60)
    y) body=$(g_steps $Q 5);;   # w + g1pd x12 + g1rd x4 (request 59)
    w) body=$(g_steps $Q 4);;   # v + g1mk (vertex marker words) + g1pb (PM/pool/TPC/region binning evidence) after g1p, request 58   # h + g2tgt x 128 (the whole 32x32 target, for boot/gpu_show.py)   # h + g2x4 (PM context registers) as the very last step: register-read risk
    m) body=$(c_steps $Q); body=${body/ f3j2z/ g3clkr f3j2z};;   # compute-only + g3clkr right after the job steps (before f3sum, whose status branch would hide the sampler line)   # compute-only + g3clkr (request 63: the in-job CLK_STATUS sampler, blob flag bit 4)
    d) body="$(c_steps $Q) f3draw";;   # compute shot + f3draw: host writes the 32x32 result, scaled 8x, to the loader framebuffer at (64,64)
    *) echo "bad kind $KIND"; exit 2;;
  esac
  steps="$steps $pre ${body#f3alloc f3upload f3load }"
done
W=(); for s in $steps; do W+=(--write $s); done
LOG=artifacts/live/private/j81-gpu-run-20261129-multi-$SUF
/opt/homebrew/bin/python3 boot/j81_gpu_run.py $LOG --deadline $((420 * n)) ${RESUME:+--resume $RESUME} ${STOPDASH:+--stop-dashboard} ${KEEPDASH:+--dashboard-top} --module $MOD/j81-gpu.ko \
  --supervisor artifacts/live/gcroot-gpu-watchdog-supervisor-j81/bin/gpu-watchdog-supervisor \
  "${blobs[@]}" "${W[@]}" > /tmp/runner.err 2>&1
echo "run rc=$? log=$LOG"; grep -c INCOMPLETE $LOG/result.txt
/opt/homebrew/bin/python3 boot/j81_multishot_check.py $LOG "$@"
