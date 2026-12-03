#!/bin/bash
# Batch BIG (module h120, blob flags 0x38000000 = 256 KiB + 4 PM slices + 1 MiB target window): the fixed resize tool with --rgb (the clear colour's R and B swapped: red stays red on /dev/fb0). Shots: 256 (control, known to render), 384 (12 x 12 tiles), 512 (16 x 16 tiles). Risks: the 4-slice PM pool (128 frames) may overflow at 512 (the 256 triangle used 63 pages); a failing step ends the run. Show the last target afterwards with boot/j81_show_big.py X0 Y0 SIZE.
cd "$(dirname "$0")/.." && KEEPDASH=${KEEPDASH-1} MOD=${MOD:-artifacts/live/gcroot-j81-gpu-h120} exec boot/j81_multishot_run.sh "$1" \
  g5i256RGB_spin256prog:spin256prog:ff g5i384RGB_spin256prog:spin256prog:ff g5i512RGB_spin256prog:spin256prog:ff
