#!/bin/bash
# Request 58 batch V (3D vertex diagnostics, six shots in ONE boot, module h91; STATE+0 = 1; kind w = v + g1mk + g1pb). usage: [RESUME=1|2] boot/j81_batch_v.sh LOG_SUFFIX
# V1 g5am (vertex marker + ALU positions), V2 g5m (marker + g5's fetch), V3 g5a (ALU, no marker), V4 g5amt (V1 with the vout temp form), V5 g5am + t1 (TA scratch + VDM context words, blob flag 4),
# V6 g2-clear32 control (last). Markers: compute output words 1008..1010 = 0x600D7E50..52 = vertex tasks 0..2 ran. Binning: PM +0x20 < 64, pool/TPC non-zero.
# The dashboard stays in the top rows (KEEPDASH=1); afterwards `python3 boot/gpu_show.py LOGDIR` draws the six 32x32 targets below it.
cd "$(dirname "$0")/.." && KEEPDASH=${KEEPDASH-1} MOD=${MOD:-artifacts/live/gcroot-j81-gpu-h91} exec boot/j81_multishot_run.sh "$1" \
  g5am_spin256prog:spin256prog:w g5m_spin256prog:spin256prog:w g5a_spin256prog:spin256prog:w \
  g5amt_spin256prog:spin256prog:w g5am_t1_spin256prog:spin256prog:w g2dbg_spin256prog:spin256prog:w
