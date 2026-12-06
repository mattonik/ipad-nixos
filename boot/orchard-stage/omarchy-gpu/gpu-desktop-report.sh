#!/bin/bash
# Report on the GPU desktop of a running Omarchy A (J81). Read-only except two grim screenshots in /tmp.
# Run on the iPad as the tablet user:  ssh tablet@172.16.42.1 'bash -s' < gpu-desktop-report.sh
export XDG_RUNTIME_DIR=/run/user/$(id -u)
echo "== uptime: $(uptime -p)  kernel: $(uname -r)"
echo "== boot cmdline: $(cat /proc/cmdline)"
echo "== probe verdict (journal)"; journalctl -b -t omarchy-gpu-probe --no-pager 2>&1 | tail -5
echo "== probe log"; cat "$XDG_RUNTIME_DIR/omarchy-gpu-probe.log" 2>/dev/null | tail -5
echo "== flags in ~/.config/omarchy-ipad"; ls -la ~/.config/omarchy-ipad 2>&1 | tail -5
for p in $(pgrep -x labwc); do
  st=$(awk '{print $3}' /proc/$p/stat 2>/dev/null); [ "$st" = Z ] && continue
  echo "== labwc pid $p"
  tr '\0' '\n' < /proc/$p/environ 2>/dev/null | grep -E '^(WLR_|MESA_LOADER|GSK_RENDERER|QT_QUICK_BACKEND|LIBGL_ALWAYS|QSG_|PVR_)' | sort
done
echo "== GPU compositor running?"; if tr '\0' '\n' < /proc/$(pgrep -xn labwc)/environ 2>/dev/null | grep -q '^WLR_RENDERER=gles2'; then echo "YES (gles2/zink)"; else echo "NO (pixman, software)"; fi
echo "== G5P refusals"; journalctl -b --no-pager 2>&1 | grep -c 'G5P refuses' ; journalctl -b --no-pager 2>&1 | grep 'G5P refuses' | sort | uniq -c | sort -rn | head -10
echo "== dmesg GPU/display"; dmesg 2>/dev/null | grep -iE 'powervr|pvr|adbe|dart|fault|hang|timeout' | tail -20
echo "== screenshots"
WAYLAND_DISPLAY=$(ls "$XDG_RUNTIME_DIR" | grep -m1 '^wayland-[0-9]$') grim /tmp/gpu-desktop-a.png 2>&1 && echo /tmp/gpu-desktop-a.png
