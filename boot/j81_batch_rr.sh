#!/bin/bash
# Batch RR (module h103, request 69 ranks 4 and 5): 1 g5iR (mirrored region ring, flag 0x400, triangle), 2 g2dbgR (ring, clear), 3 g5i (control), then the window on Apple's four objects only (flag 0x800): 4 g5iW, 5 g2dbgW, 6 g5iRW (ring + window).
# The window shots are last: if the TA does not complete (g2fr-ta-not-done) the run ends there.
cd "$(dirname "$0")/.." && KEEPDASH=${KEEPDASH-1} MOD=${MOD:-artifacts/live/gcroot-j81-gpu-h103} exec boot/j81_multishot_run.sh "$1" \
  g5iR_spin256prog:spin256prog:g g2dbgR_spin256prog:spin256prog:g g5i_spin256prog:spin256prog:g g5iW_spin256prog:spin256prog:g g2dbgW_spin256prog:spin256prog:g g5iRW_spin256prog:spin256prog:g
