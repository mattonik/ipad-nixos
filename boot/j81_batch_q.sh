#!/bin/bash
# Request 56 batch Q (3D, six shots in ONE boot, module h89; STATE+0 = 1). usage: [RESUME=1|2] boot/j81_batch_q.sh LOG_SUFFIX
# Q1 g2c (A8 pixel words + A8 ISP_CTL), Q2 g2all8 (Q1 + A8 TE_PSG), Q3 g2b8psg (A8 ISP_CTL + TE_PSG, A9 pixel words), Q4 g3all8 (64x64 twiddled, every A8 value),
# Q5 g2-clear32 baseline, Q6 g2all8 + g2x4 (PM register read, LAST).
cd "$(dirname "$0")/.." && MOD=${MOD:-artifacts/live/gcroot-j81-gpu-h89} exec boot/j81_multishot_run.sh "$1" \
  g2c_spin256prog:spin256prog:h g2all8_spin256prog:spin256prog:h g2b8psg_spin256prog:spin256prog:h \
  g3all8_spin256prog:spin256prog:h g2dbg_spin256prog:spin256prog:h g2all8_spin256prog:spin256prog:x
