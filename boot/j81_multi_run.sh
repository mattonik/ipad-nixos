#!/bin/bash
# usage: j81_multi_run.sh BLOB LOG_SUFFIX [--draw] NAME1 NAME2 ...   (jobs 1..N of one run on module h76; BLOB = f3a-blob-20261128lib-BLOB built with the job files NAME1..NAMEN in order)
# One hardware shot per boot. Each job's output page is read back (f3j2r + f3j2q) before the next f3jn; the checker compares the concatenation with the .expect files. --draw adds f3draw as a step of its own after every GPU step.
set -u
cd /Users/martinp/Work/Sandbox/ipadlinux/ipad-nixos
BLOB=$1; SUF=$2; shift 2
DRAW=0; [ "${1:-}" = "--draw" ] && { DRAW=1; shift; }
MOD=${MOD:-artifacts/live/gcroot-j81-gpu-h76}
PL=artifacts/live/private/lib36/payloads
LOG=artifacts/live/private/j81-gpu-run-20261128-multi-$BLOB-$SUF
TMP=$(mktemp -d)
steps="f3alloc f3upload f3load w1 w2a h0 h1 h2 h3pb h4 h5 h6 h7f2 h8 h9 h10 h11 f3poll f3poll f3poll f3poll f3trc f3drn f3sum f3ctl f3dcE f3dcp f3dcp f3dcS f3dcp f3dcp f3dcp f3dcp f3ctl f3x1a f3trc f3drn"
k=0; total=0; hex=""
for N in "$@"; do
  k=$((k+1))
  RW=$(awk '$1=="read_words"{print $2}' $PL/$N.payload.expect)
  H=$(awk '$1=="expect_hex"{print $2}' $PL/$N.payload.expect)
  total=$((total+RW)); hex="$hex$H"
  if [ $k -eq 1 ]; then steps="$steps f3j1 f3n2 f3n1"; else steps="$steps f3jn"; fi
  for i in $(seq 1 12); do steps="$steps f3j1p"; done
  steps="$steps f3j2r"
  for i in $(seq 1 $(( (RW + 7) / 8 ))); do steps="$steps f3j2q"; done
done
steps="$steps f3x1a f3x1c f3ctl f3bif f3pc f3trc f3sum f3fltA f3fltB"
[ $DRAW = 1 ] && steps="$steps f3draw"
printf 'fill_words 1024\nfill_value 0xdead0001\nread_words %s\nexpect_hex %s\n' "$total" "$hex" > $TMP/multi.expect
W=(); for s in $steps; do W+=(--write $s); done
/opt/homebrew/bin/python3 boot/j81_gpu_run.py $LOG --module $MOD/j81-gpu.ko \
  --supervisor artifacts/live/gcroot-gpu-watchdog-supervisor-j81/bin/gpu-watchdog-supervisor \
  --f3a-blob artifacts/live/private/f3a-blob-20261128lib-$BLOB/j81-f3a.blob "${W[@]}" > /dev/null 2>&1
echo "run rc=$? log=$LOG"; grep -c INCOMPLETE $LOG/result.txt
/opt/homebrew/bin/python3 boot/j81_lib_check.py $LOG $TMP/multi.expect
grep -o ' mKj=[0-9a-f,]*' $LOG/console.log | tail -1
