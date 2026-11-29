#!/bin/bash
# Request 54 batch A (3D, six shots in ONE boot, module h87). usage: boot/j81_batch54_a.sh LOG_SUFFIX
# A1 g2psg (A8 TE_PSG), A2 g2mc (clear-program marker -> target word 1 = 0x600DC1EA), A3 g2me (end-of-tile marker -> word 0 = 0x600DE071),
# A4 g2mb (both), A5 g2me again (noise), A6 g2dbg3 (STATE+0 = 3, event records; LAST: hang risk). Needs "ipad in dfu" -> Pongo -> load_m1n1 -> preflight GO first.
cd "$(dirname "$0")/.." && exec boot/j81_multishot_run.sh "$1" \
  g2psg_spin256prog:spin256prog:g g2mc_spin256prog:spin256prog:g g2me_spin256prog:spin256prog:g \
  g2mb_spin256prog:spin256prog:g g2me_spin256prog:spin256prog:g g2dbg3_spin256prog:spin256prog:g
