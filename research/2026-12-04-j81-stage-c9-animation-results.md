# Stage C9 (2026-12-04): animation on the A8X through the DRM driver (request 106 A1c/A2/A2T/A3)

Payload `artifacts/live/private/stage-c9-payload-20261204/linux.bin` (sha256 72c9e228...7e70). New runner record `RPL_ANIM` (per-frame CPU rewrite of a BO range + dsb st, same VM/context/HWRT set, data index i&1, per-frame panel show, delay) and generator `--motion slide|rot|col`. One boot, no kernel change, no fault/timeout/reset in dmesg across all runs.

| Replay | Frames | Result |
|---|---|---|
| sA2a: viewport x offset (vdm +0x17c) rewritten per frame, ping-pong 6 px | 48 | no stall; last frame shifted (888 clear words, 136 triangle px); the user saw the triangle moving on the panel (up and down: the panel's axes are rotated against the render target's) |
| sA2: CPU-rotated vertices in a UBO fetched by the vertex USC (t6 A2) | 72 | no stall; last frame 130 triangle px (894 clear words; rotated edge coverage vs 120 static); user saw it rotating |
| sA2T: same with the T3 texture | 72 | same, 130 px; rotating textured triangle |
| sA1c: CPU rewrites the flat colour (programs +0x460) green/red every frame, 21 frames (ends green) | 21 | final frame 904 clear + 120 green: the GPU sees the CPU write on the very next job |
| sA1cb: same with the DOUTD cmode BYPASS bit | 21 | identical: no cache lag even without bypass |
First frame of a loop after >10 s idle took ~520 ms (autosuspend restart), as in stage C8.

So proven on J81: vertex-task USC loads (U32 from a UBO) return correct values and are not stale between jobs; PPP viewport words, programs-page DMA data and UBO contents rewritten by the CPU between jobs take effect on the next job; a frame loop of 20-100 frames in one context is stable.
Not done: per-frame texture rewrite (A1d), float ALU rotation on the GPU (A3g), full-panel animation timings (sA2-full etc. built, not run), scanout without the CPU copy (needs adbe/J81 display nodes).

## Full-panel rotation (same boot, replays hot-swapped into /tmp)
`sA2-full` (Gouraud) and `sA2T-full` (textured): 120 frames of the CPU-rotated triangle on the 1536x2048 linear target, every frame shown on /dev/fb0 (12 MiB CPU copy) with a 16 ms pause: ~3-4 s for 120 frames, i.e. about 30 fps end to end (the GPU needs ~3.5 ms per frame; the 523 ms in the average is the first frame after the autosuspend idle). Last frame 393197-pixel triangle (2752531 clear words, = the static area), no fault/timeout/reset.

## Texture rewrite per frame (A1d, same boot, replays hot-swapped)
`gen_j81_clear_rpl.py --motion tex:N` rewrites the 64 texels of the 8x8 texture BO (0x1_01000000) before every frame, alternating pattern A (the usual gradient) and B (both channels complemented), frame 0 = A. Four replays: bilinear (T3) and nearest (T2), each with an odd frame count (21, ends on A) and an even one (20, ends on B). Final pixel (15,15), all as predicted: bilinear A 0xff807878, bilinear B 0xff808787, nearest A 0xff807070, nearest B 0xff808f8f. So the TPU sees CPU texture writes on the very next job in the same VM: no stale texture cache, no fence beyond the previous frame's wait plus `dsb st`; per-frame texture updates (video-like textures) work. No fault/timeout.

## Rotating textured depth-tested cube (no research; same boot, hot-swapped)
`--motion cube:90` (boot/orchard-stage/j81_cube.py): variant T2 (nearest texture, 8x8 checkered gradient `--tex chk`) + a 36-vertex UBO vertex program (the A2 program with stride 32 B and one more load for z, assembled with the proven kl encoders) + index count 36 (VDM +0x064) + ISPA depth LESS with writes (+0x158 0x00120f00); the CPU does the 3D rotation and perspective divide per frame (w = 1, so the texture is affine) and rewrites the 1152-byte vertex table before each frame. `sCube-full.rpl`: 90 frames on the 1536x2048 target, every frame shown on /dev/fb0: ~3 s, no fault/timeout, final frame 361290 non-background pixels. Visual result: see the next note (user photo/report).
Visual result (user, 2026-12-04): the textured cube rotates on the panel and looks right ("looks great, the cube was rotating"): all faces, depth test correct, no winding/culling problem.
