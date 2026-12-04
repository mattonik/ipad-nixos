# PR draft #1 for OrchardLinux/linux: the J81 (iPad Air 2) display pipe (2026-12-04) — READY, NOT SUBMITTED

Branch: `mattonik:j81-display-dt` (https://github.com/mattonik/linux/tree/j81-display-dt), one commit `583f7cde8194f`, based on current OrchardLinux/linux `main` (56c992e91b717, 2026-12-04). Compare / open: https://github.com/OrchardLinux/linux/compare/main...mattonik:linux:j81-display-dt (the PR is NOT opened; nothing has been sent to OrchardLinux).

## Title
arm64: dts: apple: t7001-j81: Add the display pipe and its DART

## Body (paste into the PR)
Adds the iPad Air 2's (J81, A8X) display controller and display DART to `t7001.dtsi` and enables the pipe on the J81 with a 64 MiB CMA region, so the existing `apple-adbe` driver (it already matches `apple,t7000-display-pipe`) takes the panel over from simpledrm and flips client buffers at the frame boundary. No driver change.

- From the J81's ADT: ADP window 0x206200000 (1 MiB), interrupts 103 and 108-111; DART 0x206304000 + SMMU 0x206300000, interrupts 106/107, error reflector/fetch/diag as on the other A8 boards. The panel link is eDP (as on the iPad mini 4): the pipe holds `ps_disp0` and `ps_dp` and gets the transmitter window as "dp", which only names the connector eDP.
- The J81 enables the pipe without `apple,lcd-ldo-gpios`, so adbe never touches the transmitter, the link or the panel (iBoot's link and panel stay as they are); `dart-disp0` stays disabled (DART bypass, buffers from CMA). The 16 MiB default CMA holds only the fbdev console buffer at 1536x2048, so the board gets a 64 MiB region (same fix as the N56).
- Tested on an iPad Air 2 (J81): `Initialized adbe 1.0.0 for 206200000.display-controller`, `fb0: adbedrmfb`, eDP-1 connected at 1536x2048@60 Hz, modetest sets the mode and flips, interrupt 103 counts vblank/flip events; a GPU renderer's frames (dumb buffers PRIME-exported and imported into powervr) are flipped with PAGE_FLIP events at 60.0 Hz (599 flips, intervals 16659-16689 us, no missed vblank in 10 s). dtc with W=1 adds no warnings; `dt-validate` (the project's dtbs_check run against this tree's bindings) reports nothing for the new nodes.
- Not exercised: translated scanout (`apple_adbe_drm.dart_scanout=1`), and the power-gate to PMGR-state mapping of the DART (gate 36) and the transmitter (gate 114), which is taken from the A8 boards (noted in the commit message).

## Checks done
- Applies cleanly to main (checked with `git apply`).
- `make ARCH=arm64 W=1 apple/t7001-j81.dtb` in Orchard's toolchain container: builds; only the two pre-existing warnings (`/reserved-memory/ans-firmware`, `bus@20c000000` unit address).
- dtbs_check (j81-dtbs-check derivation pointed at this tree on the aarch64 builder): no warning on `display-controller@206200000` / `iommu@206304000`; every reported warning is on pre-existing nodes (SIO, PMIC gpio ranges, PCIe, PMGR touch clock, UART, audio).
- Hardware: the same DT (on the series branch, old base) ran the results above.

## Before submitting
- [ ] Martin reviews the commit message and trailers (`Signed-off-by: Martin Puškáč` and a `Co-Authored-By: Claude` trailer are in it; drop the latter if it should not go upstream: `git commit --amend`).
- [ ] Decide whether the cosmetic panel-size follow-up (request 107's 0002: adds `apple,t7001-display-pipe` with the real 148x197 mm size) goes in the same PR or later.
- [ ] Open the PR (draft) from the compare link above, or: `gh pr create --repo OrchardLinux/linux --base main --head mattonik:j81-display-dt --draft --title "arm64: dts: apple: t7001-j81: Add the display pipe and its DART" --body-file <this body>`.
