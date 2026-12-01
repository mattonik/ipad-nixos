#!/bin/bash
# Batch PX (module h107, requests 74/78): the pixel task size word EVENT_PIXEL_PDS_INFO (RGX 0x628, record W+0x3bc, blob GFX header +0x7c): ours 0x202 (A8 word), 0x402 = the A9/A10 value (usc_sr_size 2; the A7 lockup was this word), 0x204 = const_size 4. 1 g5iF triangle 0x402, 2 g2dbgF empty 0x402, 3 g5iG triangle 0x204, 4 g2dbgG empty 0x204. Success = the target changes from 0xdead0001, EVENT_STATUS bit 4 / PIXELBE_END_RENDER.
cd "$(dirname "$0")/.." && KEEPDASH=${KEEPDASH-1} MOD=${MOD:-artifacts/live/gcroot-j81-gpu-h107} exec boot/j81_multishot_run.sh "$1" \
  g5iF_spin256prog:spin256prog:q g2dbgF_spin256prog:spin256prog:q g5iG_spin256prog:spin256prog:q g2dbgG_spin256prog:spin256prog:q
