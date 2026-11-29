#!/bin/bash
# Padding sweep (module h88, compute, six shots in ONE boot). usage: [RESUME=1|2] boot/j81_batch_pad.sh LOG_SUFFIX
# spin256prog with N extra copies of the start timestamp op in the (relocated) microsequence: N = 20 50 100 150 200 300. Model (request 54, batch B):
# rounds ~ 14.5 + 1.6 N, so about 150 should pass (255 rounds). Longest last: a long sequence is the hang risk.
cd "$(dirname "$0")/.." && MOD=${MOD:-artifacts/live/gcroot-j81-gpu-h88} exec boot/j81_multishot_run.sh "$1" \
  spin256prog_pad20:spin256prog:c spin256prog_pad50:spin256prog:c spin256prog_pad100:spin256prog:c \
  spin256prog_pad150:spin256prog:c spin256prog_pad200:spin256prog:c spin256prog_pad300:spin256prog:c
