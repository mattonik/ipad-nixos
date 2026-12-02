#!/bin/bash
# Batch LADDER2 (module h119): batch LD1 showed 64 and 128 alike and 256 different (firmware context never advances). This ladder finds the threshold between them: 1 = 160 x 160 (5 x 5 tiles), 2 = 192 x 192 (6 x 6), 3 = 224 x 224 (7 x 7). Same linear target, 4 pool slices, big-target flag. A failing TA step ends the run: the last shot that completed is the answer.
cd "$(dirname "$0")/.." && KEEPDASH=${KEEPDASH-1} MOD=${MOD:-artifacts/live/gcroot-j81-gpu-h119} exec boot/j81_multishot_run.sh "$1" \
  g5i160LIN4_spin256prog:spin256prog:ff g5i192LIN4_spin256prog:spin256prog:ff g5i224LIN4_spin256prog:spin256prog:ff
