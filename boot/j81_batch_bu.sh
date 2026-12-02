#!/bin/bash
# Batch BU (module h111, request 83 J3): the compute store budget. blfillrepR = 4R workgroups x 256 lanes, workgroup g stores g >> 2 into quarter (g & 3) of the output page: every word R - 1 when all workgroups complete. Recipes: w = useqwait + pad 50 (flags 0x9), p = pad 300 alone (flag 0x1). Shots R = 16 (64 groups), 256 (1024), 2048 (8192), each under both recipes; the biggest last.
cd "$(dirname "$0")/.." && KEEPDASH=${KEEPDASH-1} MOD=${MOD:-artifacts/live/gcroot-j81-gpu-h111} exec boot/j81_multishot_run.sh "$1" \
  blfillrep16w:blfillrep16:c blfillrep16p:blfillrep16:c blfillrep256w:blfillrep256:c blfillrep256p:blfillrep256:c blfillrep2048w:blfillrep2048:c blfillrep2048p:blfillrep2048:c
