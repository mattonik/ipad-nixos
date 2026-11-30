#!/bin/bash
# Batch UW (request 67 rank 1, module h98): the uncached META window (blob flag bit 7 = 0x80) for the channel, pointer-ring, record and PM control addresses.
# 1 compute only with the flag (safety: does META segment 2 cover our heap?), 2 3D clear (g2dbg) with the flag, 3 3D triangle (g5i) with the flag, 4 g2dbg without it (control).
# If shot 1 stalls or fails, the firmware may have faulted on segment 2: stop and reboot.
cd "$(dirname "$0")/.." && KEEPDASH=${KEEPDASH-1} MOD=${MOD:-artifacts/live/gcroot-j81-gpu-h98} exec boot/j81_multishot_run.sh "$1" \
  g2dbgU_spin256prog:spin256prog:c g2dbgU_spin256prog:spin256prog:g g5iU_spin256prog:spin256prog:g g2dbg_spin256prog:spin256prog:g
