#!/bin/bash
# Request 57 batch T (3D, one triangle, six shots in ONE boot, module h90; STATE+0 = 1). usage: [RESUME=1|2] boot/j81_batch_t.sh LOG_SUFFIX
# T1 g2-clear32 control, T2 g5 (one full-target green triangle, vout register form), T3 g5t (vout temp form), T4 g5psg (+ A8 TE_PSG), T5 g5all8 (+ every A8 value), T6 g5 + g2x4 (LAST).
# Reading T2: region headers changed (g2rgn) = the TA binned the triangle; target green = pixel tasks run; target sentinel with changed headers = the ISP has a primitive and still launches nothing.
# The dashboard stays in the top rows (gpu-dashboard.sh, KEEPDASH=1); afterwards `python3 boot/gpu_show.py LOGDIR` draws the five 32x32 targets below it (kind v = h + g2tgt).
cd "$(dirname "$0")/.." && KEEPDASH=${KEEPDASH-1} MOD=${MOD:-artifacts/live/gcroot-j81-gpu-h90} exec boot/j81_multishot_run.sh "$1" \
  g2dbg_spin256prog:spin256prog:v g5_spin256prog:spin256prog:v g5t_spin256prog:spin256prog:v \
  g5psg_spin256prog:spin256prog:v g5all8_spin256prog:spin256prog:v g5_spin256prog:spin256prog:x
