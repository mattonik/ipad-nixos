#!/bin/bash
# Batch CW3 (module h101): the 4095-round kernel spin4096 (read_words 264): does wait + padding scale? 1 s4n (sampler only, the cut-off), 2 s4p300 (pad 300 alone), 3 s4w (wait only), 4 s4ww50, 5 s4ww100, 6 s4ww300 (wait + pad N). Padding alone was predicted to fail for spin4096.
cd "$(dirname "$0")/.." && KEEPDASH=${KEEPDASH-1} MOD=${MOD:-artifacts/live/gcroot-j81-gpu-h101} exec boot/j81_multishot_run.sh "$1" \
  s4n:spin4096:m s4p300:spin4096:m s4w:spin4096:m s4ww50:spin4096:m s4ww100:spin4096:m s4ww300:spin4096:m
