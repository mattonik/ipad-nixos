#!/bin/bash
# Batch F3D2 (module h101): the 3D flag experiments except the uncached window (batch F3D shot 1 failed at g2fr: with flag 0x80 the TA job never completed, `g2fr-ta-not-done`).
# 1 g5iH (Apple head words, triangle), 2 g5isk (triangle + skip-kick word, request 65), 3 g2dbgS1 (scene record S[1], clear), 4 g5iS1 (S[1], triangle), 5 g2dbg (control, clear), 6 g5i (control, triangle).
cd "$(dirname "$0")/.." && KEEPDASH=${KEEPDASH-1} MOD=${MOD:-artifacts/live/gcroot-j81-gpu-h101} exec boot/j81_multishot_run.sh "$1" \
  g5iH_spin256prog:spin256prog:g g5isk_spin256prog:spin256prog:g g2dbgS1_spin256prog:spin256prog:g g5iS1_spin256prog:spin256prog:g g2dbg_spin256prog:spin256prog:g g5i_spin256prog:spin256prog:g
