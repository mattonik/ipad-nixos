#!/bin/bash
# Batch PD3 (module h117): THE TRIANGLE ON THE PANEL. 1 g5iLIN = the g5i triangle with the A8X defaults (0x628 = 0x402, 0xfd8 = 4) and a LINEAR 32 x 32 render target; f3draw3 (last step, CPU only) scales the target x8 to the framebuffer at (64, 64): a red 256 x 256 square with the green triangle; 2 g5iLIN2 = the same, scaled x12 at (400, 400) (384 x 384). The GPU renders into our own memory (the GPU cannot write the display framebuffer), the CPU copies. Dashboard stopped; PHOTOGRAPH the panel after the run.
cd "$(dirname "$0")/.." && STOPDASH=${STOPDASH-1} KEEPDASH=${KEEPDASH-} MOD=${MOD:-artifacts/live/gcroot-j81-gpu-h117} exec boot/j81_multishot_run.sh "$1" \
  g5iLIN_spin256prog:spin256prog:fd g5iLIN2_spin256prog:spin256prog:fd
