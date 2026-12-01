#!/bin/bash
# Batch F3D (module h100): every 3D flag experiment of the last days, rerun with the flags at the CORRECT blob offset (0x1003f0; the earlier flag blobs were patched at 0x3f0 and the flags never reached the module).
# 1 g2dbgU (uncached window, 3D clear), 2 g5iU (window, triangle), 3 g2dbgH (Apple head words), 4 g5iH (head words, triangle), 5 g2dbgHU (head words + window), 6 g5isk (triangle + skip-kick word, request 65).
cd "$(dirname "$0")/.." && KEEPDASH=${KEEPDASH-1} MOD=${MOD:-artifacts/live/gcroot-j81-gpu-h100} exec boot/j81_multishot_run.sh "$1" \
  g2dbgU_spin256prog:spin256prog:g g5iU_spin256prog:spin256prog:g g2dbgH_spin256prog:spin256prog:g g5iH_spin256prog:spin256prog:g g2dbgHU_spin256prog:spin256prog:g g5isk_spin256prog:spin256prog:g
