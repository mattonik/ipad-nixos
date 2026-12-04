#!/bin/sh
# Hardening test H7: leak check with the page cache dropped before every reading. 4 x 100 sequential runs; a real leak shows as MemFree falling linearly by the same amount per block.
snap() { sync; echo 3 > /proc/sys/vm/drop_caches 2>/dev/null; echo "$1 $(grep -E '^(MemFree|MemAvailable|Slab|SUnreclaim|Cached):' /proc/meminfo | tr -s ' ' | tr '\n' ' ')"; }
snap start
b=0; while [ $b -lt 4 ]; do
  i=0; while [ $i -lt 100 ]; do timeout 30 a8-gpu-drm compute /usr/share/j81/s2.rpl > /dev/null 2>&1; i=$((i+1)); done
  b=$((b+1)); snap "after $((b*100))"
done
echo "dmesg problems: $(dmesg | grep -ciE 'BUG|oops|Unable to handle')"
