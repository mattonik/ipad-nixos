#!/bin/bash
# Request 54 batch B (compute, six shots in ONE boot, module h87). usage: boot/j81_batch54_b.sh LOG_SUFFIX
# B1 spin256prog (STATE+0 = 0: 7-8 rounds), B2 spin256prog_dbg (STATE+0 = 1: 14-15), B3 saxpy256_dbg, B4 spin32_dbg (PASS), B5 spin256prog_pad (useqpad: 5 extra
# timestamp ops, rounds should rise), B6 spin256prog_dbg3 (STATE+0 = 3; LAST: hang risk). Each shot's rounds: marker words 256.. of the readback.
cd "$(dirname "$0")/.." && exec boot/j81_multishot_run.sh "$1" \
  spin256prog:spin256prog:c spin256prog_dbg:spin256prog:c saxpy256_dbg:saxpy256:c \
  spin32_dbg:spin32:c spin256prog_pad:spin256prog:c spin256prog_dbg3:spin256prog:c
