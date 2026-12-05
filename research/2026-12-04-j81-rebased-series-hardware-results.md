# Rebased GPU series on J81 hardware (2026-12-04)

Kernel: `mattonik/linux` branch `j81-gpu-rebase-test` = `j81-gpu-rebase` (14 commits on OrchardLinux/linux main 56c992e91b717, fixup squashed into the fragment-job commit) + display DT commit b467bf6becb4d. Payload (private, real LDR + touch firmware inside, not in git): `artifacts/live/private/stage-c12-rebase-payload-20261204/linux.bin`, sha256 22d506f53cc667bab096fc932a978d5a6d223a324caf292f8e9ce9c4a7b4cf0c.

One boot, results:
- `j81-gpu-stage b`: CORE_REVISION 0x00070500, firmware up, powervr bound (card0 + renderD128).
- `c`: compute PASS x2 (0xcafe0001). `t`: geometry PASS x2, FAULT_LINES=0. `r`: clear PASS x3 (1024/1024 0xff0000ff), FAULT_LINES=0.
- s3a, s3b-32 PASS; sD1 probes as documented for D1 ((13,13)=A, (15,15)=B, (20,12)=B); sT3c texture sampled (0xff808080). The runner prints "FAIL counts" for depth/texture replays: that generic check has no meaning there.
- sA2-full animation on the panel; s2 x2000 frames: no fault.
- Display: CmaTotal 64 MiB, apple_z2 touch device present, no oops/BUG/WARNING in dmesg.
- `j81-touch-demo` (KMS flips from GPU buffers): cube follows the finger, ~3.5-3.9 ms per frame. Confirmed by Martin.

Not run this boot: concurrent/suspend/hang hardening scripts, long soak.

## Hardening on the rebased kernel (same boot, scripts in boot/orchard-stage/hardening/)
- multi.sh 4 x 300 frames: all four processes finished every frame, 904 triangle-clear words each (same as the pre-rebase H2), dmesg clean. (exit=1 is the runner's generic counts check, meaningless for s2.)
- hangs.sh: fragment-PBE-unmapped, fragment-USC-unmapped, geometry-USC-unmapped, hang in loop frame 10 of 20 (submit -5, expected), geometry PM exhaustion and 3 back-to-back geometry hangs: each times out or faults, the GPU resets, and the next normal render is correct (word 255 = 0xff807878, ~3.2 ms).
- concurrent.sh (a): a healthy 15000-frame loop kept running while two other processes faulted/hung the GPU: all 15000 frames, recovery render correct. (b) 150 sequential runs: MemFree 1889932 -> 1869728 kB (first-run settling), 0 bad runs.
- leak.sh 4 x 100 runs with caches dropped: MemFree 1869728 / 1857456 / 1858204 / 1858144 / 1860764 kB, Slab 18.0-18.2 MB flat: no leak. dmesg problems 0.
Not run: suspend.sh (needs the iPad to sleep and wake; ask first).

## 19H422 loader (2026-12-05)
The iPadOS 15.8.8 (19H422) AGXG4G loader (sha256 f6967e92...47e5a4) differs from 19H394's in 13 bytes only (a build-date string at +0x1745c, a 2-byte field at +0x174f0); same layout. With its hash added to the table (series commit cc2c0c1, branch `j81-gpu-rebase`) it ran on a J81: firmware takes commands, compute PASS x2 (0xcafe0001), geometry PASS x2 and render PASS x3 with FAULT_LINES=0, s3a/sD1/sT3c probes as before, a 500-frame s2 loop, dmesg clean. Private payload: `artifacts/live/private/stage-c14-fw19h422-20261205/linux.bin`; the loader image extracted from the NAS copy of the 19H422 kernelcache (`kernelcache.release.ipad5b.macho`, offset 15038920): `artifacts/live/private/firmware-19h422/gfx-t7001-19h422.bin` (not in git).
