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

## H5 every hang/fault we can provoke (script `hardening/hangs.sh`, replays hFragPbe/hFragUsc/hGeomUsc/hLoop; `--poke`, `--motion hang`)
Each case ran in its own process; "recovery" = the next normal render (variant 2) was pixel-correct (0xff807878). All recovered.

| Provocation | What the driver/firmware did | Cost |
|---|---|---|
| fragment render target at an unmapped VA (PBE address high word 0x7f) | `firmware lockup recovery: arm 0 (the DM handler's MMU-fault arm), locked 3D`: the firmware's own MMU-fault arm recovered, job returned | 0.6 s, no reset needed |
| fragment kick pointing at an unmapped USC address | `firmware fault event type=4`, `resetting via fragment job`, `Apple GPU job lost to firmware fault` | ~0.1 s + firmware restart |
| vertex PDS/USC pointing at an unmapped address | same fault-event path, `resetting via geometry job` | ~0.6 s |
| fault at frame 10 of a 20-frame loop (hLoop) | frames 0-9 rendered, frame 10 lost; the process ended with `FAIL submit -5` (-EIO): the loop stops cleanly, no stuck state | 0.1 s |
| geometry PM-pool exhaustion (40000 triangles) | no fault posted: 5.8 s `Apple GPU job timed out` (the only path that needs the scheduler timeout), `resetting the GPU`, dependent fragment job cancelled (`error=-125`) | 5.8 s + restart |
| 3 PM-exhaustion hangs back to back | all three recovered, each followed by a correct render | 3 x 5.8 s |
The firmware-fault paths (bad address) are much cheaper than the timeout path because the firmware posts a fault event and the driver resets at once.

## H6 a healthy process while others fault/hang the GPU (`hardening/concurrent.sh`)
A healthy process looping 15000 frames of variant 2 ran while a second process faulted the GPU (bad fragment USC address: firmware fault, reset) and a third hung it (PM exhaustion: 5.7 s timeout, reset): the healthy process still completed **all 15000 frames**, the faulting and the hanging process each returned their own error, two GPU resets happened in the middle (dmesg: `firmware fault ... resetting via fragment job`, `resetting the GPU`, `Apple GPU job timed out`), and the next render afterwards was correct. A reset does not take down a bystander process.
First leak screen (150 sequential runs, no cache drop): MemFree 1891700 -> 1872188 kB (-19.5 MB, ~130 kB per run), Slab 16820 -> 17848 kB (+1 MB): inconclusive (page cache), see H7.

## H7 leak check (`hardening/leak.sh`: 4 x 100 sequential process runs, page cache dropped before each reading)
MemFree (kB): start 1884684, after 100: 1871308, 200: 1852952, 300: 1865664, 400: 1856444 (steps -13.4, -18.4, +12.7, -9.2 MB: net -28 MB over 400 runs but not monotonic). Slab 17840 -> 18020 kB, SUnreclaim 14556 -> 14744 kB (+0.2 MB over 400 runs), Cached flat (34.7 -> 34.8 MB), no BUG/oops. No linear growth: no evidence of a per-run leak; a leak below ~70 kB per run would hide in the MemFree noise.

## Hardening verdict (2026-12-04)
Everything provoked recovers: bad PBE/USC/PDS addresses (firmware fault paths, 0.1-0.6 s), tiler memory exhaustion (5.8 s timeout path), faults inside a running animation loop, repeated hangs, hangs while other processes render (bystanders unaffected), runtime-PM suspend/resume, 20000-frame soak, 4 concurrent processes. One real limit: ~10-15 k small triangles exhaust the 32-block PM pool (no growth on this path). Untested: a hang during a runtime-PM suspend transition, a hang with the display fb copy running, very long (hours) soak, compute-job hangs, many VMs alive at once beyond 4.
