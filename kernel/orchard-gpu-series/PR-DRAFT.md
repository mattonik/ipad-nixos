# PR draft for OrchardLinux/linux: the Apple A8X GPU (iPad Air 2, J81) and its display pipe (2026-12-04)

**Status: draft, NOT submitted, NOT rebased.** The series is based on OrchardLinux/linux `main` 9eebaa9993c0c (2026-12-02). `main` is now 348 commits ahead (56c992e91b717, 2026-12-04), 45 of them in the files this series touches; see `REBASE-NOTES-2026-12-04.md`. The branch `j81-series` (15 commits, old base) is on Martin's fork https://github.com/mattonik/linux (pushed 2026-12-04, as a safe copy). The display DT patch (15) is split out as its own ready PR: `PR-DRAFT-display-dt.md` (branch `j81-display-dt` on the fork, based on current main).

## Title
drm/imagination: apple: add the A8X (T7001) GPU for the iPad Air 2, and the J81 display pipe

## Summary
Brings up the A8X's PowerVR GPU through the existing Apple Imagination driver (`pvr_apple_s8003.c`, the "t7000" path) with Apple's own firmware (the 19H394 LDR, SHA-256 55018c7e...2c2f, supplied by the user, never redistributed), and describes the iPad Air 2's display pipe (adbe) so Orchard's display driver takes over the panel and flips GPU frames at the refresh rate.

Hardware-verified on a J81 (all runs through the DRM driver, one boot per stage, no kernel patch outside this series):
- repeated renders, flat/Gouraud/textured (nearest, bilinear) triangles, depth-tested multi-triangle scenes, per-frame animation, full 1536x2048 target; 20000-frame soak, 4 concurrent processes, 6 runtime-suspend cycles, every provoked fault/hang recovers (firmware-fault path 0.1-0.6 s, tiler-memory exhaustion via the 5.8 s job timeout + reset), bystander processes survive resets, no leak over 400 runs;
- adbe takes the panel over from simpledrm (DT patch 15, DART bypass, 64 MiB CMA), the GPU renders into PRIME-imported scanout buffers and KMS page flips arrive at 60.0 Hz (599 flips, intervals 16659-16689 us, no missed vblank in 10 s);
- a touch-driven textured, depth-tested cube on top of it (apple_z2 touch).
Numbers and logs: research/2026-12-04-j81-*.md in the project repo (ipad-nixos).

## Commits (base 9eebaa9993c0c)
 1. 1d20ae2e02efd drm/imagination: apple: t7000: move the firmware layout into a table
 2. 19d0e138921a8 drm/imagination: apple: t7000: select the layout by the firmware's hash
 3. 475fe1d3f4feb drm/imagination: apple: t7000: run the A8X's INIT, CONTROL and POLICY on the A9 writers
 4. 997ce3eea6a24 drm/imagination: apple: t7000: derive the A8X image layout from the LDR records
 5. 8f16d6b6d4bc0 dt-bindings: gpu: apple,s8003-gpu: add the A8X (apple,t7001-gpu)
 6. 1015624bd8094 drm/imagination: apple: t7000: bridge settings from the device tree for the A8X
 7. c5bdd017b4b56 drm/imagination: apple: t7000: add the A8X chip (apple,t7001-gpu)
 8. dc8a17b8f53ed drm/imagination: apple: t7000: the A8X's power-up, in the order the J81 bring-up proved
 9. 8f3d75a6d1c2a drm/imagination: apple: t7000: the A8X's SLC_CTRL_MISC boot word
10. ff2901d1d4492 arm64: dts: apple: t7001: add the GPU node
11. cb98520598006 drm/imagination: apple: t7000: the A8X's ring-control lane size, LOG lane 0 only
12. 09fd6d4d712cf drm/imagination: apple: t7000: the A8X's compute job (A9 record, A8X words)
13. ac8186d4834b4 drm/imagination: apple: t7000: the A8X's PM set and geometry job (A9-form TA)
14. 4cf4126ac64df drm/imagination: apple: t7000: the A8X's fragment job (A9 3D record, A8X words)
15. 682ce4065bf96 arm64: dts: apple: t7001-j81: Add the display pipe and its DART

## What is not in the series / limits
- The firmware (LDR) is not included; the driver selects its layout by the file's SHA-256 and refuses unknown files for the A8 path.
- Scenes of ~10-15k small triangles exhaust the 32-block PM pool (no pool growth on this path): the job times out after 5.8 s, the GPU is reset and recovers.
- Translated display scanout (dart_scanout=1) was not tried on J81; the display DART's PMGR gate numbers in the DT are unverified (marked TODO).
- No userspace shader compiler: the test programs are hand-assembled USC/PDS words (project repo), not Mesa output.

## Before submitting (checklist)
- [ ] rebase onto current main (see REBASE-NOTES-2026-12-04.md) and re-run the hardware stages
- [ ] `make dt_binding_check` / `dtbs_check` (the project has off-hardware targets `j81-dtbs-check`, `j81-kunit`: run them on the rebased tree)
- [ ] checkpatch, Signed-off-by lines, one logical change per commit, drop the two WIP patches (they are not part of the series)
- [x] fork created (mattonik/linux) and the old-base branch pushed there
- [ ] decide with Martin: one PR for the GPU series, a separate small PR for the display DT patch (15)
