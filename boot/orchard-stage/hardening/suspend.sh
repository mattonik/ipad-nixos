#!/bin/sh
# Hardening test H3: repeated runtime-PM suspend/resume cycles. Each cycle: wait until the GPU is "suspended" (autosuspend 10 s, or `echo auto` first), run one render (the first job after a suspend restarts the firmware, ~0.5 s), run a second (fast), check the pixel counts. Pass = every cycle renders correctly and no fault/timeout.
N=${1:-5}; R=${2:-/usr/share/j81/s2.rpl}
P=/sys/bus/platform/devices/201000000.gpu/power
echo auto > $P/control
dmesg -c > /dev/null
c=1; while [ $c -le $N ]; do
  w=0; while [ "$(cat $P/runtime_status)" != suspended ] && [ $w -lt 40 ]; do sleep 1; w=$((w+1)); done
  st=$(cat $P/runtime_status)
  t1=$(timeout 30 a8-gpu-drm compute $R 2>&1 | grep -E 'jobs ended|^words' | tr '\n' ' ')
  t2=$(timeout 30 a8-gpu-drm compute $R 2>&1 | grep 'jobs ended')
  echo "cycle $c: waited ${w}s status=$st | first: $t1 | second: $t2"
  c=$((c+1))
done
echo "dmesg problems: $(dmesg | grep -ciE 'timed out|fault|reset|BUG')"
dmesg | grep -iE 'timed out|fault|reset|BUG|DC:' | head -5
