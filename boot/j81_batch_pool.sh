#!/bin/bash
# Batch POOL (request 94): flag bit 28 (4 PM slices) is the one constant in every g2fr-ta-not-done shot. Shots: 1 = 64 target, viewport 16 (the LD5 blob) with bit 28 CLEARED (2 slices): completes -> pool is the cause; 2 = 64 control with bit 28 cleared (must pass); 3 = the 32 x 32 g5i blob with bit 28 SET (4 slices; should fail if the pool is the cause). A failing step ends the run.
cd "$(dirname "$0")/.." && KEEPDASH=${KEEPDASH-1} MOD=${MOD:-artifacts/live/gcroot-j81-gpu-h119} exec boot/j81_multishot_run.sh "$1" \
  g5i64vp16P2_spin256prog:spin256prog:ff g5i64P2_spin256prog:spin256prog:ff g5i32P4_spin256prog:spin256prog:ff
