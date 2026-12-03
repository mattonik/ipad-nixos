# Visible results through the DRM driver (2026-12-03, stage C5 payload, no resets)

- 32x32 g5i triangle: counts pass; the target is Morton-twiddled in memory (x in the even index bits, y in the odd ones, found by dumping the mask and scoring all 10-bit layouts: the first linear display looked scrambled). Shown on the panel at 48x scale: clean right triangle.
- Full panel 1536x2048 (3D): `gen_j81_clear_rpl.py --full` on `j81_gfx_resize.py g5i 1536x2048 --wide-grid --cover`: HWRT 1536x2048, TPC 32 KiB, region header 240 dwords/macrotile (second dataset at +0x4000), 12 MiB linear target (PBE linestride (w-1)>>1, maxclip), TA + 3D in 6 ms, 3145728/3145728 words 0xff00ff00, no fault, no driver change (default 32-block PM pool is enough). The panel is solid green (confirmed by photo).
- Gradient (compute): `blgrad` kernel, 2048 workgroups x 256 lanes x 6 pixels, red = x*85>>9, green = y*255>>11, blue 0x80: 36 ms, counts exact (63 words 0x80, no zero word), shown on /dev/fb0; photo confirms: dark blue top-left, magenta top-right, green-cyan bottom-left, yellow bottom-right.
- Runner: `touch /tmp/j81-show` before a replay makes it write the target to /dev/fb0 (32x32 de-twiddled at 48x, or the full 12 MiB).
- The iPad was powered off at the end of the session (`poweroff -f` over serial).
