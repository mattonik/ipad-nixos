#!/bin/bash
# Batch W (request 59, module h92): kind y = w + g1pd x12 (pool non-zero words) + g1rd x4 (RGN/TPC words 0..15).
# W1 g5amt (dump baseline), W2 g5i (inside, z .5), W3 g5f (full target, z .5), W4 g5iz (inside, z 0), W5 g5ipsg (+TE_PSG), W6 g5iall8 (+all A8 values).
cd "$(dirname "$0")/.." && KEEPDASH=${KEEPDASH-1} MOD=${MOD:-artifacts/live/gcroot-j81-gpu-h92} exec boot/j81_multishot_run.sh "$1" \
  g5amt_spin256prog:spin256prog:y g5i_spin256prog:spin256prog:y g5f_spin256prog:spin256prog:y \
  g5iz_spin256prog:spin256prog:y g5ipsg_spin256prog:spin256prog:y g5iall8_spin256prog:spin256prog:y
