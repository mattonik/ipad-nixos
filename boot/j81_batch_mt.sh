#!/bin/bash
# Batch MT (module h102, request 69 ranks 1 and 2): kind n = the 3D shot plus g1mt x8 (the macrotile array, aux page 0 words 0..63) right after the TA and again after the stall, and g2evr (the event ring in host RAM) after the stall. Read-only.
# 1 g2dbg (empty scene), 2 g5i (triangle), 3 g5i again (stability).
cd "$(dirname "$0")/.." && KEEPDASH=${KEEPDASH-1} MOD=${MOD:-artifacts/live/gcroot-j81-gpu-h102} exec boot/j81_multishot_run.sh "$1" \
  g2dbg_spin256prog:spin256prog:n g5i_spin256prog:spin256prog:n g5i_spin256prog:spin256prog:n
