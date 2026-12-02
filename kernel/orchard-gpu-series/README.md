# Orchard GPU series for the A8X (T7001, J81)

Patches against OrchardLinux/linux `main` (9eebaa9993c0c, 2026-12-02), `drivers/gpu/drm/imagination/pvr_apple*.c`: the plan is request 64's 14-patch series (`from-builder/2026-11-29-j81-f3a-linuxpath-1-result/t4-patch-series.md`) and request 91's driver plan (`.../2026-12-02-j81-f3a-render-scene-1-result/t4-driver-plan.tsv`).

Work tree: `~/Work/Sandbox/orchardlinux/linux-main-gpu` (a sparse worktree of `~/Work/Sandbox/orchardlinux/linux`, branch `j81-gpu-series`; the clone fetches `origin/main` blobless). Export with `git format-patch -N -o kernel/orchard-gpu-series --base=origin/main`.

| # | patch | status |
|---|---|---|
| 1 | move the firmware layout into a table (`struct t7000_fw_layout`, entry `t7000_fw_g4p_b0`) | written, NOT compiled; review requested from the researcher (request 92) |
| 2-14 | see t4-patch-series.md | not started |

Finding while writing patch 1: the J81 (19H394) INIT/CONTROL/POLICY offsets equal those of the A9 builder `s8003_init_build()` (INIT +0x64/+0x44c/+0x480, CONTROL +0x24/+0x30/+0x1044/+0x1048, POLICY +0x38/+0x8f8); only PLATFORM differs. Request 92 asks whether the J81 entry should reuse the A9 writers.

Compile check: Orchard builds kernels with Podman (`orchard build`); this Mac has docker but no Podman. Open.
