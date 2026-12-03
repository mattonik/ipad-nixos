# Orchard GPU series for the A8X (T7001, J81)

Patches against OrchardLinux/linux `main` (9eebaa9993c0c, 2026-12-02), `drivers/gpu/drm/imagination/pvr_apple*.c`: the plan is request 64's 14-patch series (`from-builder/2026-11-29-j81-f3a-linuxpath-1-result/t4-patch-series.md`) and request 91's driver plan (`.../2026-12-02-j81-f3a-render-scene-1-result/t4-driver-plan.tsv`).

Work tree: `~/Work/Sandbox/orchardlinux/linux-main-gpu` (a sparse worktree of `~/Work/Sandbox/orchardlinux/linux`, branch `j81-gpu-series`; the clone fetches `origin/main` blobless). Export with `git format-patch -N -o kernel/orchard-gpu-series --base=origin/main`.

| # | patch | status |
|---|---|---|
| 1 | move the firmware layout into a table (`struct t7000_fw_layout`, entry `t7000_fw_g4p_b0`) | written, COMPILES (Orchard `orchard build --device j81 --kernel`, powervr.ko built); review requested (request 92) |
| 2 | select the layout by the LDR file's SHA-256 (A8 entry lists the 4 hashes of Orchard's recipes: n102/n56, n61, j96/j97, A7 j71; an unlisted file still gets the A8 layout with a warning; later entries without that default refuse with -ENODEV) | written, COMPILES after fixing a member name clash (`fw` -> `fwlay`) and a forward declaration |
| WIP | option B (request 92): the J81 on the A9's INIT/CONTROL/POLICY writers with an A8-shaped PLATFORM hook, the 19H394 layout entry, `s8003_variant_a8x`, a provisional `t7000_soc_a8x` (branch `j81-optb`, on top of patch 1; file `WIP-optb-j81-on-a9-writers-compiles.patch`) | COMPILES (only the expected unused-const warning for `s8003_variant_a8x`); placeholders: T7001 image size/core memory/ring size = 0; A9 code motion is statically checked only (no A9 hardware) |
| 3-14 | see t4-patch-series.md (patch 3: segment table + image size + handover into the layout; patch 12 obsolete; hash verifies, the compatible selects the variant) | not started; split the WIP and re-apply patch 2's hash check on top |

Finding while writing patch 1: the J81 (19H394) INIT/CONTROL/POLICY offsets equal those of the A9 builder `s8003_init_build()` (INIT +0x64/+0x44c/+0x480, CONTROL +0x24/+0x30/+0x1044/+0x1048, POLICY +0x38/+0x8f8); only PLATFORM differs. Request 92 asks whether the J81 entry should reuse the A9 writers.

Compile check (working, 2026-12-02): Podman 6.2.1 + a machine (6 CPUs, 8 GB, 30 GB sparse), `orchard` 0.3.14 in ~/.local/bin, then from `~/Work/Sandbox/orchardlinux/orchard-gpu` (upstream OrchardLinux/orchard main): `PATH=$HOME/.local/bin:$PATH bin/orchard build --device j81 --kernel ~/Work/Sandbox/orchardlinux/linux-main-gpu minimal-boot` (a full tree, branch j81-gpu-series; do not edit the tree while it builds: 'kernel source changed during build; refusing result'). The output payload is `orchard-gpu/examples/minimal-boot/out/apple-4k/` (linux.bin, initramfs, pongo.bin).

| WIP2 | request 93 diff: A8X image layout derived from the LDR load records (`t7000_ldr_layout()`), branch `j81-optb` c2ee46f; file `WIP-ldr-derive-compiles.patch` | COMPILES (2026-12-02); ring-lane size still unknown; not run on hardware |

## Series state, 2026-12-03

Branch `j81-series` in the worktree (on top of `origin/main` 9eebaa9993c0c) = patches 1-4, one commit each, trees identical to the compiled WIP merge (Orchard `orchard build --device j81 --kernel ... minimal-boot`: powervr.ko links; only the expected unused-const warning for `s8003_variant_a8x`):

| # | patch | status |
|---|---|---|
| 1 | firmware layout table | COMPILES |
| 2 | layout selected by the LDR's SHA-256 | COMPILES |
| 3 | A8X on the A9's INIT/CONTROL/POLICY writers, A8-shaped PLATFORM hook, the 19H394 layout entry keyed on the LDR hash 55018c7e...092c2f (no fallback), provisional A8X variant/SoC (WIP-optb merged onto patch 2: conflicts resolved so the variant lists `t7001_fw_layouts` and the probe picks the layout by hash, `s->fwlay`) | COMPILES |
| 4 | A8X image layout derived from the LDR load records (the fw load/selection happens once, before `t7000_ldr_layout()`) | COMPILES |
| 5+ | still open: ring-lane size (cannot be derived; needs a probe), the T7001 SoC entry (provisional), render-target/PM-pool/grid sizing for the A8X from the 2026-12-03 module results (host target at GPU VA 0x40000000, 8 PM slices = 256 frames for a full-coverage 1536x2048 frame, ext sizes from s8003_rt_derive), first read-only hardware boot | not started |

The two `WIP-*.patch` files are superseded by 0003/0004 and kept as the record.

## Request 98 review (2026-12-03, `research/2026-12-03-j81-driver-review-1-result/`)
Patches 1-4 sound; six walker bugs in 0004 (none reachable while the hash pins the file) fixed in `diff-series-fixes.patch.txt` part 1 (not yet applied to `j81-series`); `.ldr_layout` bool -> `.image_layout` hook. PM pool needs no change (A8 default 1024 pages vs 256 needed). Ring lane: only lane 0 ever posts so far (our h124 `f3_heap` read agrees with the researcher's f3chg probe) -> keep 0x30. Wrong in 0003 for the A8X (harmless while unreachable): border_fw, bridge_reg/val, ps_domain (module uses genpd), SLC value. Order: 5 dt-binding, 6 bridges from DT, 7 T7001 chip + rev_ok, 8 power-up, 9 SLC word, 10 dts, 11 ring lane, 12 A9-form records/PM control/3D words, 13 TEXAS. First hardware boot after 1-10: stage A (a file with another hash: read-only, must end in the "unknown GFX firmware sha256" -ENODEV), stage B (the real 19H394 file: CORE_REVISION 0x00070500 line, alive event <3 s, renderD128).

## Patches 5-8 (2026-12-03), compile-checked (Orchard container build, powervr.ko links, no warnings)
| # | patch |
|---|---|
| 5 | dt-bindings: `apple,t7001-gpu` (A8's four reg regions, power-domains, AIC 134-138, `apple,bridge-settings` {offset, value} rows); checked as YAML only, `dt_binding_check` not run |
| 6 | bridge settings from the DT for the A8X (the A8's store and table never reach the J81; rows checked at probe) |
| 7 | the A8X chip: `pvr_apple_chip_t7001` (shared fields via `T7000_CHIP_COMMON`, firmware `apple/gfx-t7001.bin`), `rev_ok` for 0x00070500, chip info from the SoC data, compatible registered, BVNC 7.5.8.3 EXPERIMENTAL (needs `powervr.exp_hw_support=1`) |
| 8 | the A8X power-up: `prepare` hook at the end of the probe (after the hash/layout checks, GPU still off) runs the module's PMGR stores (PLL1/PLL4, five MCC banks, MISC_ACG, SOC_TVM + 0x2d100 poll) with old-value guards; AUTO_PM_EN (PS bit 28) after the domain is on |
Next: 9 (SLC word), 10 (dts), then the two-stage first boot (stage A with a file of another hash, stage B with the real 19H394 LDR); 11 ring lane (keep 0x30), 12 A9-form records, 13 TEXAS.

## Patches 9-10 (2026-12-03), compile-checked (driver links; the J81 dtb builds with the kernel's dtc, no warning on the GPU node; `dtbs_check` not run)
| # | patch |
|---|---|
| 9 | `slc_misc` per SoC: the A8 keeps 0x200001, the A8X boots with the 64-bit word 0x0003550000300001 |
| 10 | `arm64: dts: apple: t7001: add the GPU node` (`apple,t7001-gpu`, 4 reg regions, `ps_gfx`, AIC 134-138, `apple/gfx-t7001.bin`; disabled in the SoC file, enabled on the J81). `apple,bridge-settings` is NOT in the dts: it is the device's own data, the loader must add it from the ADT; until then the driver refuses to probe (-EINVAL), harmless |

State: patches 1-10 = everything the researcher listed before the first hardware boot (request 98 t5). NEXT (needs the user's go and DFU): the two-stage first driver boot. Stage A: a firmware file whose sha256 is NOT 55018c7e... must end in the "unknown GFX firmware sha256" -ENODEV with no GPU/PMGR register written. Stage B: the real 19H394 file, with the loader adding `apple,bridge-settings` from the ADT and `powervr.exp_hw_support=1`: expect the "A8X GPU: CORE_REVISION 0x00070500 CORE_ID 0x011b0803" line, the alive event within 3 s, /dev/dri/renderD128. Open for the loader: filling `apple,bridge-settings` (2 x 33 rows at 0x201f00000/0x201f80000 per the researcher) from the ADT.

## Loader step for the bridge settings (2026-12-03)
Done: `boot/m1n1/patches/0003-forward-a8x-gpu-bridge-settings.patch` (see docs/m1n1-from-source.md): m1n1 fills `apple,bridge-settings` from the ADT's `/arm-io/pmgr` bridge-settings-9/-10 (byte-identical to the module's proven plan). Consequence for patches 5, 6, 10 (folded in, re-exported 2026-12-03): the T7001 `bridges` region is 0xc1000 bytes (the second bridge's table is at +0xc0000), `T7001_BRIDGES_SIZE` = 0xc1000, binding example and dts updated; rows are relative to the region start (bridge 0 at +0, bridge 1 at +0x80000). Compile re-checked after the change (powervr.ko links, J81 dtb builds).

## Request 99 review (2026-12-03, `research/2026-12-03-j81-driver-review-2-result/`) - APPLIED 2026-12-03 (patches 5, 6, 8, 10 re-exported, m1n1 0003 updated; driver and J81 dtb compile again without warnings; `dt_binding_check`/`dtbs_check` still not run)
- **Blocker for stage B:** the T7001 node's `power-domains = <&ps_gfx>` makes genpd power GFX at platform-bus attach, before probe, so `t7001_pmgr_prepare()` always sees the GPU on and refuses (-EBUSY) and the module's order (PMGR stores first, domain after) is inverted. Fix: the A8 model: drop `power-domains` from the dts and binding (`power-domains: false` for t7001) so the driver owns PS_GFX (`prepare` -> `t7000_boot` -> `t7000_ps_set`, which sets bit 28); 0008's `auto_pm` block in `t7000_boot_domain` is then dead code.
- Also: gate the A8 perf-record check (PMGR 0x1c000) in `t7000_boot` on `a8_globals` and set that false for the A8X; refuse jobs (`no_jobs`) until patch 12; border file `apple/gfx-t7001-border.bin` (0x800 bytes, zeros should do for stage B); 0006 should check offsets against the mapped resource size, not the constant; m1n1 0003: print and return 0 instead of `bail()` on a failed `fdt_setprop`.
- Confirmed: m1n1 patch correct; bridges 9 and 10 are the GFX device record's selectors (ApplePMGR 19H394; windows 0x201f00000 / 0x201f80000), bridge-settings-11 is USB's; 0xc1000 region and region-relative rows consistent with the A8 convention; `dt_set_gpu_bridges()` placement and FDT space fine.
- Stage plan: payload = our m1n1 with 0003 + the series' Image/DTB + our initramfs, `modprobe powervr exp_hw_support=1` by hand; A0 (no 0003: expect "bad or missing apple,bridge-settings"), A1 (0003 + a file with another hash: "unknown GFX firmware sha256", -ENODEV, nothing written), B (real LDR at /lib/firmware/apple/gfx-t7001.bin + border file; fresh boot WITHOUT j81-gpu.ko, which holds the GFX domain). Orchard's minimal-boot loader lacks 0003. Run `dt_binding_check`/`dtbs_check` once.

Applied: no `power-domains` in the T7001 node and binding (`power-domains: false`; the driver owns PS_GFX, sets bit 28 in `t7000_ps_set`; 0008's dead `auto_pm` removed); `t7000_soc_a8x`: `ps_domain = false`, `a8_globals = false` (the A8 perf-record check is gated, the governor pinned to the start state), `border_fw = "apple/gfx-t7001-border.bin"`; variant flag `no_jobs` (A8X) makes `prepare_job` return -EOPNOTSUPP until patch 12; patch 6 checks rows against the mapped `bridges` resource; m1n1 0003 prints and returns 0 instead of `bail()` when `fdt_setprop` fails.

## Patch 11 (2026-12-03): ring-control lane size, compile-checked
`T7001_RING_CTL_SIZE` is now an explicit 0x30 (the superset of the A9's 0x20 and the A8's 0x30: LOG_CTL = 0xc0 bytes fits either stride) and the variant has `log_lanes` (A9/A8/A7 = 4, A8X = 1): the host reads and discards LOG lane 0 only, whose indices sit at +0x00/+0x10 in both layouts (our h124 `f3_heap` read: lane 0 posted, nothing at +0x30/+0x40, lanes 1-3 idle). Stage B (patches 1-10 + fixes) ran without this patch: the firmware booted and took commands; this patch only removes a guessed-stride access to lanes 1-3. NOT yet run on the iPad. Set `log_lanes = 4` once the stride is measured.

## Request 100 result (2026-12-03, `research/2026-12-03-j81-patch12-design-1-result/`): design of patch 12
- Patch 12 = the A9's record writers on the A8's job skeleton, in three steps: **12a compute** (A9 record 0x290 with the A8X words: descriptor +0x244 = 0x00900004, cluster mask +0x18 = 0xff, the useqwait/pad quirk; `t7000_publish` fix: the render watermark at `S8003_CH_CTL` and no +12 word in the work-ring entry; new `t7001_submit_compute`; jobs enabled per type) pass = a store kernel writes 32 dwords in 5 s, a second job passes; **12b PM set + TA** (new `t7001_pm_build`: A9 words at the A8's per-slot place; the pool as physically contiguous 16 KiB chunks, +0x34 = 0x4000; TA record 0x560) pass = TA stamp advances, PM feedback sane; **12c 3D** (record 0x8c0; +0x3bc EVENT_PIXEL_PDS_INFO 0x402, +0x3c8 = 4, PBE at +0x158, output partition words 0x1c3 (inferred)) pass = exact triangle pixels at 64x64/512x512, then 1536x2048.
- Reuse as is: `s8003_fill_ta/_3d`, `s8003_job_write`, `s8003_slot_of`, `s8003_3d_wait`, `s8003_rt_derive`, the S8003_CH/CU offsets, `s8003_channels_init` (0003), `t7000_ring`. Not needed on the J81 (absent from the working runs): Apple's 0x8238 wait list, per-cluster 0xe030 TA words, channel-head words, uncached windows, region ring, frag extras. Unknown: TE_PSG (TA +0x3c0), 3D +0x3c4 and the partition words (private payload), pm_id 0 vs 1.
- PM pool: the A8 default 32 blocks (4 MiB) is 4x the 8 the panel needed; the client's free-list/HWRT BOs never size it. The render target is entirely userspace's (VA in the end-of-tile program's PDS data = our programs page +0x100; PBE words via `regs.pbe_word` copied to `soc->pbe_3d` 0x158); a 12 MiB BO works at any general-heap VA.
- Testing without Mesa: Orchard's static replay runner (`examples/ipod-gpu-drm/src/a8-gpu-drm.c`, A8RPLAY1 files: BO/MAP/DATA/FREELIST/HWRT/CONTEXT/JOB/STORE/TRI) fed with OUR compute store job (regenerated for heap VAs: general 0x1_00000000, PDS 0x3_00000000); the A8 recordings do not fit the A8X; the triangle's VDM stream/PDS data need relocating (as `--target-va`). `sketch-static-submit.c.txt` = the smallest DRM_PVR compute job.
- Patch 11 follow-up: drain lane 0 only (done) and WARN ONCE when a LOG ctl word beyond lane 0 changes (not yet done): the first real post reveals the stride. If the A8X stride were 0x20, draining lane 1 at +0x30 would overwrite the firmware's lane-1 producer.
- Stage C recipe: `power/control=on`, Apple watchdog 30 s as Orchard's iPod payload, `dmesg -w` over the USB serial, each test under `timeout 20`, one job type at a time (12a, 12b, 12c) with sentinel-filled outputs, never load j81-gpu.ko in the same boot, optionally PLATFORM +0x254 = 1 so the firmware posts lockup records. Untried on the J81: reset after a real hang, suspend/resume, RGX reads in a hang (only via `t7000_r0_gate`).
