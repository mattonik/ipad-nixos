#!/bin/bash
# Batch LADDER (module h119): the g5i triangle on a growing linear render target, to find where the TA stops completing (256 x 256 failed twice with g2fr-ta-not-done: the TA stamp never comes, even with 4 PM pool slices): 1 = 64 x 64 (2 x 2 tiles, the old 16 KiB target, 4 pool slices), 2 = 128 x 128 (4 x 4 tiles, 64 KiB: big-target flag), 3 = 256 x 256 (8 x 8 tiles). A failing TA step ends the run: the last shot that completed is the answer.
cd "$(dirname "$0")/.." && KEEPDASH=${KEEPDASH-1} MOD=${MOD:-artifacts/live/gcroot-j81-gpu-h119} exec boot/j81_multishot_run.sh "$1" \
  g5i64LIN4_spin256prog:spin256prog:ff g5i128LIN4_spin256prog:spin256prog:ff g5i256LIN4_spin256prog:spin256prog:ff
