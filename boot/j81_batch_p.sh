#!/bin/bash
# Request 55 batch P (3D pixel launch, six shots in ONE boot, module h89). usage: [RESUME=1|2] boot/j81_batch_p.sh LOG_SUFFIX
# P1 g2-clear32 + g2ctx/g2rgn (baseline dumps), P2 g2q4 (partition count 4), P3 g2mb + extras (Mesa restore/eot_resume, flag bit 1), P4 g2q4z (count 4, second cluster group zero),
# P5 g2-clear32 with STATE+0 = 0 (control), P6 g2-clear32 + g2x4 (PM context registers; LAST). All STATE+0 = 1 except P5. The compute job of every shot is plain spin256prog.
cd "$(dirname "$0")/.." && MOD=${MOD:-artifacts/live/gcroot-j81-gpu-h89} exec boot/j81_multishot_run.sh "$1" \
  g2dbg_spin256prog:spin256prog:h g2q4_spin256prog:spin256prog:h g2mb_extras_spin256prog:spin256prog:h \
  g2q4z_spin256prog:spin256prog:h g2base_spin256prog:spin256prog:g g2dbg_spin256prog:spin256prog:x
