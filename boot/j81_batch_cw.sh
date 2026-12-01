#!/bin/bash
# Batch CW (request 63 W1 + g3clk job sampler, module h100): compute cut-off. Blob flag bit 3 = useqwait (CLK_STATUS bit 10 poll before the finish, mask in header +0x3f8, 0 = 0x400), bit 4 = in-job CLK_STATUS sampler (g3clkr reports it), bit 0 = useqpad (count at +0x3f4).
# 1 cw0: sampler only, no padding (the cut-off case); 2 cwp: sampler + useqpad 300 (the working baseline: shows when bit 10 clears); 3 cww: sampler + useqwait, no padding (the fix: expected 520/520).
# Shot 3 spins without a timeout if bit 10 never clears: the watchdog then resets the iPad, shots 1 and 2 are already recorded. Gate by hand: if shot 2's n(bit 10) is 0 the mask means nothing.
cd "$(dirname "$0")/.." && KEEPDASH=${KEEPDASH-1} MOD=${MOD:-artifacts/live/gcroot-j81-gpu-h100} exec boot/j81_multishot_run.sh "$1" \
  cw0_spin256prog:spin256prog:m cwp_spin256prog:spin256prog:m cww_spin256prog:spin256prog:m
