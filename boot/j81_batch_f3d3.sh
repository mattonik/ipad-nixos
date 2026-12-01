#!/bin/bash
# Batch F3D3 (module h101): neither the uncached window (F3D shot 1) nor Apple's head words (F3D2 shot 1) let our TA complete (`g2fr-ta-not-done`), so they are out. Left: 1 g5isk (triangle + skip-kick word, request 65), 2 g2dbgS1 (scene record S[1], clear), 3 g5iS1 (S[1], triangle), 4 g2dbg (control), 5 g5i (control).
cd "$(dirname "$0")/.." && KEEPDASH=${KEEPDASH-1} MOD=${MOD:-artifacts/live/gcroot-j81-gpu-h101} exec boot/j81_multishot_run.sh "$1" \
  g5isk_spin256prog:spin256prog:g g2dbgS1_spin256prog:spin256prog:g g5iS1_spin256prog:spin256prog:g g2dbg_spin256prog:spin256prog:g g5i_spin256prog:spin256prog:g
