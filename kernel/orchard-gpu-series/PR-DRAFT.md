# PR draft for OrchardLinux/linux: the Apple A8X GPU (iPad Air 2, J81) (2026-12-04, rebased)

**Status: ready for review, NOT opened.** Branch `j81-gpu-rebase` (tip 364894d9a38de) on the fork `mattonik/linux` (git@github.com:mattonik/linux.git), 14 commits on OrchardLinux/linux `main` 56c992e91b717 (2026-12-04). The display pipe is a separate, small PR: branch `j81-display-dt`, see `PR-DRAFT-display-dt.md`. The combined tree used for the hardware run is `j81-gpu-rebase-test` (= this series + the display DT commit).

## Title
drm/imagination: apple: add the A8X (T7001) GPU for the iPad Air 2

## Summary
Brings up the A8X's PowerVR GPU through the existing Apple Imagination driver (`pvr_apple_s8003.c`, the "t7000" path) with Apple's own firmware (the 19H394 LDR, SHA-256 55018c7e...2c2f, supplied by the user, never redistributed). Patches 1-4 make the firmware layout data-driven (a table selected by the file's hash, the A8X's image layout derived from the LDR records), 5-7 add the binding, the bridge settings and the chip, 8-11 the A8X's power-up and ring-control differences, 10 the DT node, 12-14 the compute, geometry (with its PM set) and fragment jobs on the A9-form records with the A8X's words.

Hardware-verified on a J81 with the rebased series (research/2026-12-04-j81-rebased-series-hardware-results.md; one boot, display DT patch on top, no kernel change outside the series):
- firmware boots (CORE_REVISION 0x00070500), compute, geometry and clear stages pass, no fault lines;
- flat/Gouraud/textured/depth-tested triangles, full-panel animation, 2000-frame run;
- hardening on the rebased kernel: 4 concurrent processes, 8 provoked hang/fault cases (each resets the GPU and the next render is correct), a healthy 15000-frame loop beside two faulting processes, 400 sequential runs with no leak;
- with the display DT patch: KMS page flips from GPU-rendered PRIME buffers and a touch-driven cube (apple_z2) at ~3.5-4 ms per frame.
Earlier on the pre-rebase base (same code): 20000-frame soak, 6 runtime-suspend cycles, 60 Hz flips; and Orchard's Mesa Vulkan driver with an A8X device entry ran 46 of 47 ladder rungs (research/2026-12-04-j81-mesa-a8-vulkan-results.md). Not re-run after the rebase: suspend cycles.

## Commits (base 56c992e91b717)
 1. 7a5780cb10314 drm/imagination: apple: t7000: move the firmware layout into a table
 2. e967de1907e74 drm/imagination: apple: t7000: select the layout by the firmware's hash
 3. a172b6cdbce5d drm/imagination: apple: t7000: run the A8X's INIT, CONTROL and POLICY on the A9 writers
 4. aef39a134a9b4 drm/imagination: apple: t7000: derive the A8X image layout from the LDR records
 5. 33e4eb5455480 dt-bindings: gpu: apple,s8003-gpu: add the A8X (apple,t7001-gpu)
 6. 4392bfd69199d drm/imagination: apple: t7000: bridge settings from the device tree for the A8X
 7. 31a223050bae3 drm/imagination: apple: t7000: add the A8X chip (apple,t7001-gpu)
 8. 6127e3965c37d drm/imagination: apple: t7000: the A8X's power-up, in the order the J81 bring-up proved
 9. e670c6ab12bd8 drm/imagination: apple: t7000: the A8X's SLC_CTRL_MISC boot word
10. 7e3d42beb9e88 arm64: dts: apple: t7001: add the GPU node
11. cf3b9a814ca74 drm/imagination: apple: t7000: the A8X's ring-control lane size, LOG lane 0 only
12. f8b6d10ee8448 drm/imagination: apple: t7000: the A8X's compute job (A9 record, A8X words)
13. 8a4fe835dfa43 drm/imagination: apple: t7000: the A8X's PM set and geometry job (A9-form TA)
14. 364894d9a38de drm/imagination: apple: t7000: the A8X's fragment job (A9 3D record, A8X words)

Rebase notes: the conflicts were in `pvr_apple_s8003.c` (per-device `s->mhz/s->mv`, the shared perf rows, `s8003_job_write()`'s new `s`/`gpu_ticks`/`op_f` arguments) and the binding's if/then blocks; resolutions are in REBASE-NOTES-2026-12-04.md. The `s8003_job_write()` caller fix is squashed into commit 14. Commits 13 and 14 were not built one by one on their own (the whole series compiles and runs).

## What is not in the series / limits
- The firmware (LDR) is not included; the driver selects its layout by the file's SHA-256 and refuses unknown files for the A8 path.
- Scenes of ~10-15k small triangles exhaust the 32-block PM pool (no pool growth on this path): the job times out after ~5.8 s, the GPU is reset and recovers.
- No userspace shader compiler in this series: the test programs are hand-assembled USC/PDS words (project repo). Mesa needs the A8X device entry (BVNC 7.5.8.3), a separate Mesa PR, not prepared yet.
- The display pipe (adbe) DT is the separate PR; translated display scanout was not tried on J81.

## Checklist before opening
- [x] rebased onto current main, whole series hardware-verified (stages, renders, hardening) on 2026-12-04
- [x] fork `mattonik/linux`: `j81-gpu-rebase`, `j81-gpu-rebase-test`, `j81-display-dt`, `j81-series` pushed
- [x] Signed-off-by on all 14 commits (added to 1 and 2 on Martin's instruction, 2026-12-04; they also carry a Co-Authored-By trailer); the fork branches were force-updated, hashes above are the current ones
- [ ] checkpatch (`--no-tree --strict`): 0 errors (confirmed after the sign-offs), 85 warnings, almost all lines over 100 columns in `pvr_apple_s8003.c` (the file's existing style is mixed); decide whether to reflow
- [x] `dtbs_check` (the project's j81-dtbs-check derivation pointed at this tree on the aarch64 builder, defconfig orchard_apple4k_defconfig, combined with the display DT): one warning on our nodes, `gpu@201000000: 'apple,bridge-settings' is a required property`; fixed by making the property bootloader-provided in the binding (commit 5, 2026-12-04; a placeholder in the DT was rejected because the driver would then write zeros to the bridges if a loader did not fill it). All other reported warnings are on pre-existing nodes. `make dt_binding_check` itself (example validation) and KUnit not run.
- [ ] per-commit build of 13 and 14 (optional)
- [ ] open as a PR from `mattonik:j81-gpu-rebase` to `OrchardLinux/linux:main` only when Martin says so; the display DT PR is separate

## Maintainer review (henrikklee, 2026-12-04) and what was done
Items 1-5, 8, 9 fixed in this branch (stack array written into the channel page, real newlines, comments cleaned, `&gpu` in t7001-air2.dtsi, binding without `required`, real sign-offs, `Assisted-by: LLM` on all 14); hardware re-check on a J81 passed (compute loop x300 + 8 runs, geometry, render). Item 6: 19H394 vs 19H422 loaders differ in 13 bytes (build date string, 2-byte field), layout identical, 19H422 sha256 f6967e929e5ec1d01c2ecc3e90d803792e8978fa47a7f8a5f376c92ac147e5a4: not run on hardware, maintainers asked to pin to 19H394 or wait for a test. Item 7: OrchardLinux/m1n1#25. Items 10, 11: answered in the PR (no A8/A7 board here; the kernel and mesa both say 8 clusters for the A8X). `make dt_binding_check` and KUnit not run.

## Checks after the rebase (2026-12-05)
`make dt_binding_check` on apple,s8003-gpu.yaml passes (it found a YAML colon error of mine in the binding description, fixed). `dtbs_check` on t7001-j81.dtb with this series on main of 5 December: no warning on the GPU, display or any node this series adds; 21 warnings remain on existing nodes (PCIe, PMGR, PMIC, DMA, UART, audio, GPIO). KUnit not run (the project's harness targets the older kernel tree).
