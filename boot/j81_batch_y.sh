#!/bin/bash
# Batch Y (request 60, module h93): kind z = y + g1ax x3 (aux page nz counts, scene record) + g1rg x8 (region flag bytes); g1pd scans the whole 256 KiB pool (16 calls).
# Y1 g2dbg (empty TA baseline), Y2 g5i, Y3 g5f, Y4 g5i again, Y5 g5i + g2x4 (kind x, last-risk), Y6 g2dbg control.
cd "$(dirname "$0")/.." && KEEPDASH=${KEEPDASH-1} MOD=${MOD:-artifacts/live/gcroot-j81-gpu-h93} exec boot/j81_multishot_run.sh "$1" \
  g2dbg_spin256prog:spin256prog:z g5i_spin256prog:spin256prog:z g5f_spin256prog:spin256prog:z \
  g5i_spin256prog:spin256prog:z g5i_spin256prog:spin256prog:x g2dbg_spin256prog:spin256prog:z
