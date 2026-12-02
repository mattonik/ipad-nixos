#!/bin/bash
# Batch FB2 (module h110): the framebuffer GPU path did not show a square in batch FB (read-back zeros). 1 blcopyfbw = GPU READ test: the CPU writes the pattern 0x10008000 + i (i < 256) into the framebuffer at (64, 700) (f3fbw), the blcopy job reads it through the GPU mapping (VA 0x4000_0000 + offset) into the output page (expected: 256 pattern words PASS), f3fbi prints the mapping facts (mFI). 2 blfbfill = the 256 x 256 fill at (64, 64) again, f3fbr corners + f3fbi.
cd "$(dirname "$0")/.." && STOPDASH=${STOPDASH-1} KEEPDASH=${KEEPDASH-} MOD=${MOD:-artifacts/live/gcroot-j81-gpu-h110} exec boot/j81_multishot_run.sh "$1" \
  blcopyfbw:blcopy2x64k2:fc blfbfillw:blfbfill:b
