#!/bin/bash
# usage: j81_g2_run.sh LOG_SUFFIX   (G2, request 43/45: the empty TA job of G1 (32 x 32), then the 3D clear job on the 3D lane (MTS 0x11); module h79; blob f3a-blob-20261128lib-g2gfx = store1 compute job + g2-clear32.gfx)
set -u
cd /Users/martinp/Work/Sandbox/ipadlinux/ipad-nixos
SUF=$1
MOD=${MOD:-artifacts/live/gcroot-j81-gpu-h79}
BLOB=${BLOB:-g2gfx}
LOG=artifacts/live/private/j81-gpu-run-20261128-g2-$SUF
steps="f3alloc f3upload f3load w1 w2a h0 h1 h2 h3pb h4 h5 h6 h7f2 h8 h9 h10 h11 f3poll f3poll f3poll f3poll f3trc f3drn f3sum f3ctl f3dcE f3dcp f3dcp f3dcS f3dcp f3dcp f3dcp f3dcp f3ctl f3x1a g0r g1pm g1ta"
for i in $(seq 1 12); do steps="$steps g1p"; done
steps="$steps g2fr"
for i in $(seq 1 12); do steps="$steps g2p"; done
steps="$steps g2r g0r f3x1a f3x1c f3ctl f3bif f3pc f3trc f3sum f3fltA f3fltB"
W=(); for s in $steps; do W+=(--write $s); done
/opt/homebrew/bin/python3 boot/j81_gpu_run.py $LOG --module $MOD/j81-gpu.ko \
  --supervisor artifacts/live/gcroot-gpu-watchdog-supervisor-j81/bin/gpu-watchdog-supervisor \
  --f3a-blob artifacts/live/private/f3a-blob-20261128lib-$BLOB/j81-f3a.blob "${W[@]}" > /dev/null 2>&1
echo "run rc=$? log=$LOG"; grep -c INCOMPLETE $LOG/result.txt
echo "g1p last (TA lane cons, prod, stamp0, stamp1, ch47+0x72c, rgn nz, tpc nz, PM +0x20):"; grep -o ' mKn=[0-9a-f,]*' $LOG/console.log | uniq | tail -1
echo "g2fr (3D lane cons, prod, stamp0, stamp1, TA stamp):"; grep -o ' mKo=[0-9a-f,]*' $LOG/console.log | uniq
echo "g2p (3D lane cons, prod, stamp0, stamp1, ch48+0x72c, rgn nz, TA stamp):"; grep -o ' mKp=[0-9a-f,]*' $LOG/console.log | uniq | tail -3
echo "g2r (good, sentinel, other, first bad idx, its value, w0, w last, 0x3898):"; grep -o ' mKq=[0-9a-f,]*' $LOG/console.log | uniq
echo "g0r:"; grep -o ' mKk=[0-9a-f,]*' $LOG/console.log | uniq | tail -2
grep -o 'mKf=[0-9a-f,]*' $LOG/console.log | tail -1
grep -E 'stage=failed' $LOG/console.log | head -3 | cut -c1-200
