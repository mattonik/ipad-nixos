#!/bin/bash
# Batch LD2 (module h106, request 71 rank 1 again, now with the whole type-4 record: g2evx = event ring words 40..71): only g5iL:e (lockup detector blob, last and only shot, one lockup per boot). Batch LD was (module h106, request 71 ranks 1-2): 1 g5i:q and 2 g2dbg:q = kind p plus the whole S record (g2sr x6) and the PM catalogue/config registers (g2rr) at the stall; 3 g5iL:e = the g5i blob with config +0x254 = 1 (gpu_lockup_detection, Orchard A8 = 1), LAST shot of the boot (Orchard saw a SoC freeze on a second lockup), settle time, then the event ring (type-4 locked-3D record).
cd "$(dirname "$0")/.." && KEEPDASH=${KEEPDASH-1} MOD=${MOD:-artifacts/live/gcroot-j81-gpu-h106} exec boot/j81_multishot_run.sh "$1" \
  g5iL_spin256prog:spin256prog:e
