#!/bin/bash
# Batch COVER8 (module h123, request 97 rank 7; flags 0xd0000000 = 8 PM slices (bit 31, 256 frames; slices 4..7 at DMA 0x600000) + 4-slice bit 28 + host target bit 30): the full-coverage triangle at the whole panel 1536 x 2048, the shot that stalled with 4 slices (COVER1 shot 3, pool dry at 128 frames). Pass = TA done, g2r good 0 / other 3145728 (all green). Then show: boot/j81_show_big.py 0 0 1536x2048.
cd "$(dirname "$0")/.." && KEEPDASH=${KEEPDASH-1} MOD=${MOD:-artifacts/live/gcroot-j81-gpu-h123} exec boot/j81_multishot_run.sh "$1" \
  g5i1536x2048HC8_spin256prog:spin256prog:ff
