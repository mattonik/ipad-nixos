#!/bin/bash
# Batch PH (module h116, request 91 quick checks): 1 J1 = control (0xfd8 = 4, twiddled), 2 J2 = LINEAR 32 x 32 target (PBE word 0: memlayout 0, linestride (32 - 1) >> 1 = 15; word 1: maxclip 31 x 31): view with boot/j81_show_target.py LOGDIR 2 linear, 3-5 J3..J5 = 0xfd8 = 1, 2, 3 (expected to render), 6 J6 = 0xfd8 = 5 (expected to stall). Apple's formula caps 0xfd8 at 4 per ISP.
cd "$(dirname "$0")/.." && KEEPDASH=${KEEPDASH-1} MOD=${MOD:-artifacts/live/gcroot-j81-gpu-h116} exec boot/j81_multishot_run.sh "$1" \
  g5iFJ1_spin256prog:spin256prog:ff g5iFJ2_spin256prog:spin256prog:ff g5iFJ3_spin256prog:spin256prog:ff g5iFJ4_spin256prog:spin256prog:ff g5iFJ5_spin256prog:spin256prog:ff g5iFJ6_spin256prog:spin256prog:ff
