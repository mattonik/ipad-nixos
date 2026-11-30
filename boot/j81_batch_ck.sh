#!/bin/bash
# Batch CK (proposal 2026-11-30 + request 65 experiment 1, module h96): which unit is stuck at the 3D stall, and does the skip-kick branch finish?
# kind k = u + g3clk x4 before the kick and x4 at the stall (CLK_STATUS 0x8, CLK_CTRL 0x0/0x4, SIDEKICK_IDLE 0x3c8; one register per call, safe list).
# 1 g2dbg (empty clear), 2 g5i (triangle), 3 g2dbgsk (empty clear + skip-kick, blob flag 0x20), 4 g2dbg (repeat), 5 g5isk (triangle + skip-kick), 6 g2dbg (control).
cd "$(dirname "$0")/.." && KEEPDASH=${KEEPDASH-1} MOD=${MOD:-artifacts/live/gcroot-j81-gpu-h96} exec boot/j81_multishot_run.sh "$1" \
  g2dbg_spin256prog:spin256prog:k g5i_spin256prog:spin256prog:k g2dbgsk_spin256prog:spin256prog:k \
  g2dbg_spin256prog:spin256prog:k g5isk_spin256prog:spin256prog:k g2dbg_spin256prog:spin256prog:k
