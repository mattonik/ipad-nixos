# Open items of the A8X series, worked from our own module and captures (2026-12-03)

Sources: `kernel/j81-gpu/j81-gpu.c` (h124), `boot/j81_f3a_build.py`, `research/2026-11-28-j81-library-battery.md`, the series tree on branch `j81-series` (patches 1-4). Request 98 (`2026-12-03-j81-research-driver-review-1`) asks the researcher the same three questions; this is what we can already say.

## 1. Ring-lane size (T7001_RING_CTL_SIZE, 0x20 or 0x30)
- Still not derivable: it is the stride at which the firmware reads LOG_CTL lanes 1-3 (firmware code). The A9 path uses 0x20 (`S8003_RING_CTL_SIZE`), the A8's 12.4 firmware 0x30 (`T7000_RING_CTL_SIZE`). J81's INIT/CONTROL/POLICY offsets equal the A9's, which makes 0x20 the more likely value, but that is inference.
- Safe default until measured: size the LOG_CTL object with the larger stride (4 x 0x30), lane 0 exact in both cases (the driver only needs lane 0 for a first read-only boot).
- Probe (read-only, no new run step): module h124 adds the read-only binary attribute `/sys/devices/j81-gpu/f3_heap` (first 1 MiB of the DMA region = the firmware heap, fwaddr 0xc0000000 + offset). After any run with jobs and the module still loaded: `dd if=/sys/devices/j81-gpu/f3_heap bs=256 skip=$((0x50000/256)) count=1 | od -An -tx4` and look at the LOG ctl (heap 0x50000..0x500ff): a producer word at +0x30 means stride 0x20, at +0x40 stride 0x30. Inconclusive if lanes 1-3 stayed idle (then compare the lane layout of the EVENT/STATS ctl objects the same way, or leave the 0x30 superset).

## 2. T7001 SoC entry (`t7000_soc_a8x`)
Checked against the working blob/module (`j81_f3a_build.py`, `j81-gpu.c`):

| field | value in the series | evidence | status |
|---|---|---|---|
| ps_gfx | PMGR 0x20320 | module `PM_GFX_PS` 0x20320 | matches |
| pll / pll_lock | PMGR 0x5004, bit 30 | module `PM_PAGE5_4` 0x5004, "+0x5004 bit 30 = PLL lock" | matches |
| settle_ms | 100 | module boot steps msleep(100) (h3/h5) | matches |
| rev_major | 7 | core id read 0x00070500 (core id probe, `gpu-core-id-dwi-root-cause`) | matches |
| perf_states | 4 | blob builder: +0x29c gpu-num-perf-states = 4 (request 18 t3) | matches |
| perf_count | 16 | blob builder: +0x2a0 perf-state-count = 16 | matches |
| mhz[] | 0,365,450,500,550,182,225,250,275 (+ zeros to 16) | blob builder: the same 16 words at +0x2a4 | matches; no mV table in this build (plat_mv = 0) |
| slc | true | SLC_CTRL_MISC / 0x3808 writes in the module's boot steps | matches |
| fence | true | fence pointer at PLATFORM +0x2f8 (blob) | matches |
| bridge_reg/val | 0x18 / 0x80010004 | not seen in our module's steps | UNVERIFIED (taken from the A8 path) |
| border_fw | Apple's 0x800-byte border table | our blob has its own border page (PLATFORM +0x1b8) | UNVERIFIED that the A8 file's content is right for 19H394 |
| te_psg / pbe_3d | 0x00020000 / 0x158 | PBE word offset W+0x158 matches the 3D record (module/blob); te_psg value not independently seen | pbe_3d matches, te_psg UNVERIFIED |
| chip_info | {3, 2, 8} | unused: the 19H394 PLATFORM has no chip-info block (`plat_chip_info = 0`) | irrelevant for this build |
| image size / coremem | derived from the LDR (patch 4) | request 93 numbers: image 0x212b4, core memory 0x52b4 at 0x1c000 | derived |

## 3. Render sizing for the A8X
- The Orchard A8 path already sizes the PM pool itself: a new VM gets `a8_pm_blocks` = 32 blocks of 128 KiB (4 MiB = 1024 frames; module parameter, 2..61), grows from the firmware's feedback (`T7000_PM_FEEDBACK`, `fb_blocks`/`next_blocks`) and remembers the smallest pool a stall taught (`t7000_pm_floor`). Our module's "slice" = Orchard's block (32 frames of 4 KiB): the full-coverage 1536x2048 frame needed 8 blocks (4 stalled: free list 0x80 of 128 frames), 512x1024 and 1024x1024 fitted in 4. So the A8 default of 32 blocks covers the panel with a wide margin; nothing to add in the kernel except keeping the default for the A8X variant (and `t7000_pm_floor` seeds, if any, >= 8).
- The target memory, region headers (5 x px x py bytes) and TPC (8 x next_pow2(max(px,py))^2 bytes) are the userspace-allocated hwrt dataset/targets, not kernel-sized; the grid words come from Orchard's `s8003_rt_derive` (the same rule our resize tool implements and the hardware accepted at 1536x2048: ext sizes 960/32768/15360/12 MiB).
- Open: whether the driver's job path can address a 12 MiB target at the GPU VA userspace chooses (our module used VA 0x40000000 through PC[1]); needs the review answer to request 98 q2 and a driver-side hardware run.

## Ring-lane probe result (2026-12-03, module h124, run `j81-gpu-run-20261129-multi-HEAP1`)
Three HOST shots passed again (g2r as in HOST1); the module stayed loaded and `f3_heap` was read over telnet. LOG ctl (heap 0x50000..0x500ff): word +0x00 = 2 and word +0x10 = 2, everything else zero, i.e. only lane 0 has run (cons at +0, prod at +0x10; the event ctl at 0x4c000 reads cons 2 / prod 3 in the same layout). Nothing at +0x30 or +0x40, so lanes 1-3 stayed idle and the probe is INCONCLUSIVE, as the researcher warned. The stride stays unknown; keep the 0x30 superset allocation. A conclusive probe needs a run that makes the firmware log on lanes 1-3 (which workloads use them is unknown) or the firmware's code for the lane address computation (request 98 q3).

## Plan after stage C5 (2026-12-03 night)
Done today: patches 1-14 on hardware, post-3D wedge fixed, triangle and full-panel render through DRM, compute gradient.
Next, in order:
1. **Shaded 3D triangle** (interpolated varyings): needs a fragment USC program + PDS iterator setup. Request 103 filed (`builder-mailbox/to-builder/2026-12-03-j81-research-shaded-triangle-1`). Until answered, flat colours only.
2. **Driver hardening** (no research needed): suspend/resume without DFU as a driver feature (runtime PM already restarts the firmware: test a render after a suspend cycle), many-process stress (10+ VMs, parallel clients), job timeout recovery path (`hang:` report then reset: force one and check the next job), free-list grow (`a8_pm_grow`) with a scene that overflows 32 blocks.
3. **Display path**: scanout of the GPU target without the CPU copy (a KMS plane or dmabuf into the simple-framebuffer), then vsync-paced animation.
4. **Upstream hygiene** (needs Martin's go before anything goes to OrchardLinux): `dt_binding_check` + `dtbs_check` for patches 5/10, KUnit for `s8003_rt_derive` and the stream encoders, rebase on OrchardLinux main, one PR for the series (do NOT push `j81-series` to OrchardLinux/linux unasked).
5. **Userspace**: Mesa `pvr` has no A8X USC compiler; the replay runner + hand-built USC programs remain the test path. Compute is already usable (blit library).
6. Housekeeping: git-ignored private payloads stay in `artifacts/live/private/` (stage-c5 is the current good one, sha256 b63e4d0c...); memory file `linux-driver-series.md` carries the milestones.


## Open items 2026-12-04 night
Done since the "Plan after stage C5": shaded and textured triangles, depth tests, animation, scanout through adbe, touch. Still open, in rough order of value: (1) upstream hygiene for the series (dt_binding_check, dtbs_check, KUnit, rebase, PR: needs Martin's go); (2) PM pool size / free-list growth (a scene of ~10-15k small triangles hangs the tiler: 5.8 s timeout, GPU reset, recovered); (3) perspective-correct varyings and a lit cube (vertex w output, pixel multiply); (4) translated display scanout (`apple_adbe_drm.dart_scanout=1`) and the panel-size patch (request 107 0002); (5) hardening gaps: hang during a suspend transition, compute hangs, >4 processes, long soak; (6) a real shader path (Mesa `pvr` has no A8X compiler; everything so far is hand-assembled USC/PDS words from the researcher's edit lists). Summary: `research/2026-12-04-j81-gpu-display-summary.md`.
