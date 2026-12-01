#!/bin/bash
# Batch F3D (module h100): every 3D flag experiment of the last days, rerun with the flags at the CORRECT blob offset (0x1003f0; the earlier flag blobs were patched at 0x3f0 and the flags never reached the module).
# 1 g2dbgU (uncached window, 3D clear), 2 g5iU (window, triangle), 3 g5iH (Apple head words, triangle), 4 g5isk (triangle + skip-kick word, request 65), 5 g2dbgS1 (scene record S[1], clear), 6 g5iS1 (S[1], triangle; request 68 rank 2).
cd "$(dirname "$0")/.." && KEEPDASH=${KEEPDASH-1} MOD=${MOD:-artifacts/live/gcroot-j81-gpu-h101} exec boot/j81_multishot_run.sh "$1" \
  g2dbgU_spin256prog:spin256prog:g g5iU_spin256prog:spin256prog:g g5iH_spin256prog:spin256prog:g g5isk_spin256prog:spin256prog:g g2dbgS1_spin256prog:spin256prog:g g5iS1_spin256prog:spin256prog:g
