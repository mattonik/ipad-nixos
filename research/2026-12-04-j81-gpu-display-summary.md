# J81 GPU + display: where it stands (2026-12-04 night)

The iPad Air 2 (A8X, J81) renders 3D through Orchard's `pvr_apple` DRM driver (series patches 1-15, our worktree `~/Work/Sandbox/orchardlinux/linux-main-gpu`, branch `j81-series`, NOT pushed to OrchardLinux) and shows the frames through Orchard's `adbe` display driver at 60.0 Hz without a CPU copy. A touch-driven textured, depth-tested cube runs on it. Everything below is hardware-verified; the numbers are in the linked notes.

## What works (by stage; every row has its results note)
| Stage | What | Note |
|---|---|---|
| C3-C5 | firmware boots, repeated renders, the A8X 3D-record fix (post-3D wedge gone), flat triangle, full-panel render | `2026-12-03-j81-orchard-stage-c4/c5-result.md`, `...-orchard-visible-results.md` |
| C6 | position ramp, Gouraud interpolation (request 103) | `2026-12-04-j81-stage-c6-shaded-results.md` |
| C7 | texture sampling nearest + bilinear, per-frame texture rewrite (request 104) | `2026-12-04-j81-stage-c7-texture-results.md` |
| C8 | several triangles with depth test, 100-frame loop, the ~520 ms = autosuspend restart (requests 105/106) | `2026-12-04-j81-stage-c8-depth-loop-results.md` |
| C9 | animation: per-frame data (RPL_ANIM), UBO vertex fetch, rotating triangle/cube | `2026-12-04-j81-stage-c9-animation-results.md` |
| hardening | soak 20000 frames, 4 concurrent processes, 6 suspend/resume cycles, every provoked hang recovers, bystanders survive, no leak seen; limit ~10-15k small triangles (32-block PM pool) | `2026-12-04-j81-hardening-results.md` |
| benchmarks | full-panel frame 3.6-4.6 ms regardless of coverage, texture +0.6 ms, 0.6 ms job floor | `2026-12-04-j81-gpu-benchmarks.md` |
| C10 | adbe takes the panel over (DT patch 0015, bypass scanout, 64 MiB CMA), `modetest`, GPU frames PRIME-imported and flipped at 60.0 Hz (`a8-gpu-drm kms`) | `2026-12-04-j81-stage-c10-kms-results.md`, `...-display-adbe-plan.md`, `...-request107-display-result/` |
| C11 | touch-driven cube: `touchcube` + the runner's live-file mode, `j81-touch-demo` | README of `boot/orchard-stage` (Stage C11), C10 results note |

## How to reproduce (everything is in the repo except the private firmware)
1. Build the replays, runner and `touchcube`: `boot/orchard-stage/j81-gpu-stage/build.sh` (needs the Orchard toolchain container; generators `boot/orchard-stage/gen_j81_clear_rpl.py`, `j81_cube.py`, edit lists in the `research/2026-12-0*-request10*-result/` directories).
2. Build the payload (kernel branch `j81-series` of the Orchard worktree, our m1n1): the commands in `boot/orchard-stage/README.md`; the real GPU firmware (`gfx-t7001.bin`, the 19H394 LDR) and the touch firmware (`firmware/j81-15.8.8/touch/j81-fwstart.z2fw`) are copied into the orchard example's rootfs only (git-ignored, never committed). Newest private payload: `artifacts/live/private/stage-c11-payload-20261204/linux.bin`.
3. Boot: `sudo boot/vendor/palera1n-macos-arm64 --pongo-shell --override-pongo boot/Pongo.bin` (DFU), then `nix develop -c python3 boot/load_m1n1.py <linux.bin>`; the serial shell is `boot/j81_serial_shell.py`, files go over it with `boot/j81_sendfile.py`.
4. On the iPad: `j81-gpu-stage b` (loads powervr), then `a8-gpu-drm compute|kms FILE.rpl [N [LIVE]]`, or just `j81-touch-demo` (Home quits). `poweroff -f` only halts Linux; hold Power+Home ~10 s to switch off.

## Open items (details: `kernel/orchard-gpu-series/NOTES-2026-12-03-open-items.md`)
- Upstream: the series (patches 1-15) is on the local branch `j81-series`; dt_binding_check/dtbs_check, KUnit, rebase and a PR to OrchardLinux need Martin's go.
- Display: translated scanout (`dart_scanout=1`) untried (riskier); the cosmetic panel-size patch (request 107's 0002) not applied; the display-DART gate numbers (0x72, 0x24) are unverified in the DT.
- GPU: PM pool size / free-list growth (scene limit), perspective-correct varyings, float ALU in the vertex program (A3g), lighting, bigger textures/mipmaps, blending, a real shader compiler path (Mesa).
- Hardening not done: a hang during a suspend transition, compute-job hangs, more than 4 processes, hours-long soak.
- Rules kept: no firmware in git; no hardware without Martin's "dfu"; nothing pushed to OrchardLinux without asking.
