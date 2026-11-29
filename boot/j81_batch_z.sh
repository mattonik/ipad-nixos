#!/bin/bash
# Batch Z (request 61, module h94): kind u = z + g1pf x8 (primitive block) + g1ax x3 after the 3D stall.
# Z1 g5i (read-only dumps), Z2 g5isd (scissor/depth-bias table bases mapped), Z3 g2sd (same, empty clear), Z4 g2dbg (S record baseline), Z5 g2dbg control, Z6 g5isd + g2x4 last (kind x).
cd "$(dirname "$0")/.." && KEEPDASH=${KEEPDASH-1} MOD=${MOD:-artifacts/live/gcroot-j81-gpu-h94} exec boot/j81_multishot_run.sh "$1" \
  g5i_spin256prog:spin256prog:u g5isd_spin256prog:spin256prog:w g2sd_spin256prog:spin256prog:w \
  g2dbg_spin256prog:spin256prog:u g2dbg_spin256prog:spin256prog:w g5isd_spin256prog:spin256prog:x
