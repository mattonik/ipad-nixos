#!/bin/bash
# The long library kernels with the padded microsequence (module h88, N = 300, STATE+0 = 1), six compute shots in ONE boot. usage: [RESUME=1|2] boot/j81_batch_real.sh LOG_SUFFIX
# matk3, matk8 (6/9 loads), matu4, matmul16u, matmul16 (the >4-load failures of runs 126-129), mandel32 (up to 32 rounds per lane).
cd "$(dirname "$0")/.." && MOD=${MOD:-artifacts/live/gcroot-j81-gpu-h88} exec boot/j81_multishot_run.sh "$1" \
  matk3_pad300:matk3:c matk8_pad300:matk8:c matu4_pad300:matu4:c matmul16u_pad300:matmul16u:c matmul16_pad300:matmul16:c mandel32_pad300:mandel32:c
