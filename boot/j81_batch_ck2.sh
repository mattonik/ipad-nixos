#!/bin/bash
# Batch CK2 (Martin approved the CLK_CTRL write 2026-11-30, module h97): after batch CK showed CLK_CTRL hi = 0xa02aaa00 (FB_TLCACHE/FBDC/FBC, bits 54..59, and bits 32..39 OFF), write AUTO into them before the 3D kick.
# kind l = k + g3clkw (one store to RGX 0x0004, read-back) + g3clk x4 before g2fr. Variant A = blob flags 0 (hi -> 0xaaaaaa00), variant B = flags 0x40 (hi -> 0xaaaaaaaa), 0x20 = skip-kick.
# 1 g2dbg A, 2 g5i A, 3 g2dbgB, 4 g5iB, 5 g2dbgBsk, 6 g2dbg k (control, no write).
cd "$(dirname "$0")/.." && KEEPDASH=${KEEPDASH-1} MOD=${MOD:-artifacts/live/gcroot-j81-gpu-h97} exec boot/j81_multishot_run.sh "$1" \
  g2dbg_spin256prog:spin256prog:l g5i_spin256prog:spin256prog:l g2dbgB_spin256prog:spin256prog:l \
  g5iB_spin256prog:spin256prog:l g2dbgBsk_spin256prog:spin256prog:l g2dbg_spin256prog:spin256prog:k
