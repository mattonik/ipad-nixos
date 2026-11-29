#!/bin/sh
# Dashboard variant for GPU sessions: the same text as tablet-dashboard, redrawn in place in the TOP rows only (cursor home + clear to end of line,
# NO full-screen clear), so images painted below by boot/gpu_show.py survive. Staged to /tmp and started by boot/j81_gpu_run.py --dashboard-top
# (which stops the stock tablet-dashboard first). 1536x2048 screen at the 16x32 font = 96 x 64 cells; the dashboard uses about 35 rows, images start at y = 1152.
echo "1 1 1 1" >/proc/sys/kernel/printk 2>/dev/null
printf '\033[?25l' >/dev/tty0
while :; do
	frame=$(DASH_COLS=95 tablet-dashboard --once 2>/dev/null | head -n 35)
	{
		printf '\033[H'
		printf '%s\n' "$frame" | while IFS= read -r l; do printf '%s\033[K\n' "$l"; done
	} >/dev/tty0
	sleep 5
done
