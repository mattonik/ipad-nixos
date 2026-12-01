#!/bin/bash
# Batch UW2 (module h99, requests 67 ranks 1 and 2): 1 compute-only control (no flag), 2 compute-only with the uncached window + useqpad (flags 0x81),
# 3 3D clear with Apple's channel-head words (flag 0x100), 4 3D triangle with them, 5 3D clear with them AND the uncached window (0x180).
cd "$(dirname "$0")/.." && KEEPDASH=${KEEPDASH-1} MOD=${MOD:-artifacts/live/gcroot-j81-gpu-h99} exec boot/j81_multishot_run.sh "$1" \
  g2dbg_spin256prog:spin256prog:c g2dbgU1_spin256prog:spin256prog:c g2dbgH_spin256prog:spin256prog:g g5iH_spin256prog:spin256prog:g g2dbgHU_spin256prog:spin256prog:g
