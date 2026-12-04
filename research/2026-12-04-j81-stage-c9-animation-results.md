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
