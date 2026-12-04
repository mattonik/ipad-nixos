# Hardening results on J81 (2026-12-04), stage C9 payload, no kernel change

Scripts: `boot/orchard-stage/hardening/` (multi.sh, suspend.sh); soak via the runner's loop mode. All on the booted iPad, one boot, dmesg grep for timed out|fault|reset|error|warn|BUG|DC: empty after every test.

| Test | Result |
|---|---|
| H1 soak, 32x32 variant 2, 20000 frames in one VM/context | avg 1.43 ms, one frame over 20 ms (the first one, 519 ms = firmware restart after idle), no stall |
| H1 soak, full panel 1536x2048 ramp, 1000 frames | avg 3.66 ms, max 5.4 ms, none over 30 ms |
| H2 four processes at once, 300 frames each, own VM/context each | all four finished all frames, every final result equals the single-process count (904 triangle-clear words), no fault/timeout |
| H3 six runtime-PM suspend/resume cycles (wait for `suspended`, then render twice) | every cycle rendered correctly: first job ~520 ms (firmware restart; one 560 ms), second job ~3.3 ms; status was `suspended` each time (waited 12-13 s, the 10 s autosuspend) |

## H4 scene-size limit and hang/reset recovery (stress replays `sStress*`, `sStressW*`)
`gen_j81_clear_rpl.py --motion stress:N` / `stressw:N` (boot/orchard-stage/j81_cube.py): N small textured triangles at random depths drawn on the full 1536x2048 target through the cube vertex program and the depth test (stressw masks the vertex index with 4095 so the primitive count exceeds the 4096-vertex table). Results:

| Triangles | Result |
|---|---|
| 100, 500, 1500, 3000, 10000 | render correctly (500 triangles: 7 ms; no fault) |
| 15000, 20000, 30000, 40000 | **hang**: the geometry job never retires, `Apple GPU job timed out` after ~5.8 s, then `resetting the GPU` |

The hang dump names the cause: `PM pool 32 blocks: control pages 1023 top 0 ... R0+0x348 (PM top index) 0xd`, no MMU fault, no firmware fault: the tiling accelerator's 32-block PM pool is exhausted between 10000 and 15000 small triangles of this scene (free-list/PM growth is not implemented on the A8X path).

**Recovery works every time (5 hangs):** the driver resets the GPU, the firmware is back up ~0.55 s later ("GFX firmware is up"), the dependent fragment job is cancelled cleanly (`fragment job not submitted: error=-125 ... its geometry job failed`), nothing else breaks: the next render after each reset was correct (pixel 0xff807878 / counts), the shell and USB stayed up, runtime-PM status `active`. A hung scene costs the process 5.8 s and one reset, not the system.

## Hardening summary (open items)
- Scene complexity limit ~10-15 k small triangles from the 32-block PM pool: a bigger default pool (driver) or free-list/PM growth (the series' TA free-list code is disabled on this path) lifts it; not needed for what we render now.
- Not tested: a hang with another process running (does the reset cancel the other processes' jobs?), repeated hangs (5 in a row recovered), hang during the animation loop, memory/BO leaks over many process runs, a fragment-job hang (only geometry hangs tested).
