#!/bin/sh
# Hardening test H2 (2026-12-04): N processes use the GPU at once, each with its own VM/context/HWRT set, each looping the same render. Pass = every process finishes all its frames, every final pixel count equals the single-process count, no fault/timeout/reset in dmesg.
N=${1:-4}; F=${2:-300}; R=${3:-/usr/share/j81/s2.rpl}
dmesg -c > /dev/null
i=0; while [ $i -lt $N ]; do
  ( timeout 200 a8-gpu-drm compute $R $F > /tmp/multi.$i.log 2>&1; echo "exit=$?" >> /tmp/multi.$i.log ) &
  i=$((i+1))
done
wait
i=0; while [ $i -lt $N ]; do
  echo "== proc $i: frames=$(grep -c 'jobs ended' /tmp/multi.$i.log) $(grep -E '^words' /tmp/multi.$i.log | tail -1) $(tail -1 /tmp/multi.$i.log)"
  i=$((i+1))
done
echo "dmesg problems: $(dmesg | grep -ciE 'timed out|fault|reset|BUG')"
dmesg | grep -iE 'timed out|fault|reset|BUG|DC:' | head -5
