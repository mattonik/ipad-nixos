#!/bin/bash
# Batch TERMBITS (after TM1): bit isolation of TERMINATE0 on the BS1 baseline (64 target, 32 x 32 words, vp16, flags 0x10000000). 0x001c0000 passes; 0x00040000 and 0x00040001 hang. Shot 1 = 0x001c0001 (does bit 0 matter), 2 = 0x00180000 (bit 18 cleared), 3 = 0x00140000 (bit 19 cleared), 4 = 0x000c0000 (bit 20 cleared). A failing step ends the run; the first failure names the bit.
cd "$(dirname "$0")/.." && KEEPDASH=${KEEPDASH-1} MOD=${MOD:-artifacts/live/gcroot-j81-gpu-h119} exec boot/j81_multishot_run.sh "$1" \
  g5i64e1c1_spin256prog:spin256prog:ff g5i64ex18_spin256prog:spin256prog:ff g5i64ex19_spin256prog:spin256prog:ff g5i64ex20_spin256prog:spin256prog:ff
