#!/bin/sh
# Hardening test H6 (2026-12-04): (a) a healthy looping process while another process hangs the GPU (fault and PM-exhaustion), (b) a leak test: many sequential process runs, MemFree/Slab before and after.
D=${1:-/tmp}
dmesg -c > /dev/null
echo "== (a) healthy loop (15000 frames, own process) while two other processes fault/hang the GPU"
( timeout 120 a8-gpu-drm compute /usr/share/j81/s2.rpl 15000 > /tmp/healthy.log 2>&1; echo "exit=$?" >> /tmp/healthy.log ) &
sleep 2
timeout 60 a8-gpu-drm compute $D/hFragUsc.rpl 2>&1 | grep -E 'RESULT|FAIL' | tr '\n' ' '; echo " <- fault process done"
sleep 1
timeout 60 a8-gpu-drm compute $D/sW40000.rpl 2>&1 | grep -E 'RESULT|FAIL|jobs ended' | tr '\n' ' '; echo " <- hang process done"
wait
echo "healthy process: frames=$(grep -c 'jobs ended' /tmp/healthy.log) $(tail -2 /tmp/healthy.log | tr '\n' ' ')"
dmesg | grep -iE 'timed out|fault|reset|cancel|not submitted' | cut -c1-120 | head -8
echo "recovery:"; timeout 60 a8-gpu-drm compute /usr/share/j81/s2.rpl 2>&1 | grep -E 'jobs ended|word 255' | tr '\n' ' '; echo
echo "== (b) leak test: 150 sequential runs"
m0=$(grep -E '^(MemFree|Slab):' /proc/meminfo | tr -s ' ' | tr '\n' ' ')
i=0; bad=0; while [ $i -lt 150 ]; do
  timeout 30 a8-gpu-drm compute /usr/share/j81/s2.rpl 2>&1 | grep -q 'word 255=0xff807878\|0xff0000ff=904' || bad=$((bad+1)); i=$((i+1))
done
m1=$(grep -E '^(MemFree|Slab):' /proc/meminfo | tr -s ' ' | tr '\n' ' ')
echo "before: $m0"; echo "after:  $m1"; echo "bad runs: $bad"
echo "dmesg problems: $(dmesg | grep -ciE 'BUG|oops|leak|Unable to handle')"
