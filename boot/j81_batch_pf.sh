#!/bin/bash
# Batch PF (module h104, request 70 ranks 1-5): the PM aux pages (macrotile array, MList, VHEAP) mapped WITHOUT the PM/META protect bit (blob flag bit 12 = 0x1000, Orchard's A8 T7000_VM_FLAGS), plus read-only readbacks at the stall (kind p): ISP macrotile registers (g2mr), event ring words 0..39 (g2evd), region words 0..23 (g2rgd).
# 1 g5iP (triangle, no protect bit), 2 g2dbgP (clear, no protect bit), 3 g5i (control), 4 g2dbg (control).
cd "$(dirname "$0")/.." && KEEPDASH=${KEEPDASH-1} MOD=${MOD:-artifacts/live/gcroot-j81-gpu-h104} exec boot/j81_multishot_run.sh "$1" \
  g5iP_spin256prog:spin256prog:p g2dbgP_spin256prog:spin256prog:p g5i_spin256prog:spin256prog:p g2dbg_spin256prog:spin256prog:p
