#!/bin/bash
# Batch CW2 (module h101): the useqwait op improved the cut-off kernel from 8 to 424 of 520 words in batch CW (mask 0x400, no padding). All masks used here were seen to clear (bit 10 or 23, or both), so no shot should spin forever.
# 1 cww (mask 0x400, repeat), 2 cwwb (mask bit 23), 3 cwwc (bits 10 + 23), 4 cwwp20, 5 cwwp50, 6 cwwp100 (wait 0x400 + N pad ops).
cd "$(dirname "$0")/.." && KEEPDASH=${KEEPDASH-1} MOD=${MOD:-artifacts/live/gcroot-j81-gpu-h101} exec boot/j81_multishot_run.sh "$1" \
  cwws:spin256prog:m cwwb:spin256prog:m cwwc:spin256prog:m cwwp20:spin256prog:m cwwp50:spin256prog:m cwwp100:spin256prog:m
