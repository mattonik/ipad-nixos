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
