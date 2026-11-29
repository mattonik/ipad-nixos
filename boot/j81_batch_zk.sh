#!/bin/bash
# Batch ZK (requests 61+62, module h94): Apple's A8X pixel words (ISP_CTL 0003700f, 0x4070 = 1fc, 0xfd8 = 4, 0xe080 zero) and the scissor/depth-bias table bases.
# 1 g2k (empty clear, Apple pixel words), 2 g5ik (triangle + Apple words), 3 g5iskd (triangle + Apple words + table bases), 4 g2skd (empty clear + both), 5 g2k3 (f=5 branch), 6 g2dbg control.
cd "$(dirname "$0")/.." && KEEPDASH=${KEEPDASH-1} MOD=${MOD:-artifacts/live/gcroot-j81-gpu-h94} exec boot/j81_multishot_run.sh "$1" \
  g2k_spin256prog:spin256prog:w g5ik_spin256prog:spin256prog:w g5iskd_spin256prog:spin256prog:w \
  g2skd_spin256prog:spin256prog:w g2k3_spin256prog:spin256prog:w g2dbg_spin256prog:spin256prog:w
