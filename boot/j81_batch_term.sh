#!/bin/bash
# Batch TERM (cheap tests while request 96 is open): all on the BS1 baseline (64 target, 32 x 32 words, vp16, flags 0x10000000). Shot 1 = REGION_CLIP 0x80000001/1 alone (br, never ran in BS1), 2 = TERMINATE0 0x00040000, 3 = 0x001c0001, 4 = 0x00000001. A failing step ends the run; the first failure names what the TA objects to.
cd "$(dirname "$0")/.." && KEEPDASH=${KEEPDASH-1} MOD=${MOD:-artifacts/live/gcroot-j81-gpu-h119} exec boot/j81_multishot_run.sh "$1" \
  g5i64br_spin256prog:spin256prog:ff g5i64e40_spin256prog:spin256prog:ff g5i64e1c1_spin256prog:spin256prog:ff g5i64e1_spin256prog:spin256prog:ff
