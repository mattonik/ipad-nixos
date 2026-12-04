# PR draft for OrchardLinux/m1n1: forward the A8X GPU's bridge settings (2026-12-04) — OPENED: OrchardLinux/m1n1#25

Branch `mattonik:a8x-gpu-bridge-settings` (https://github.com/mattonik/m1n1/tree/a8x-gpu-bridge-settings), one commit `2bec582d7fcf` on OrchardLinux/m1n1 `main` 2a5fe33e. Fork `mattonik/m1n1` created 2026-12-04. Ported by hand from our Hoolock-based `boot/m1n1/patches/0003-forward-a8x-gpu-bridge-settings.patch` (that patch no longer applies: `src/kboot.c` moved).

Why: the A8X powervr driver (OrchardLinux/linux#165) reads `apple,bridge-settings` from its node and refuses to probe without it. The binding (after the 2026-12-04 fix in that PR) says the bootloader adds it. The published m1n1 does not, so under `orchard launch` the GPU does not probe (`bad or missing apple,bridge-settings`); with this m1n1 (`orchard launch --m1n1 FILE`) it probes on Omarchy A (research/2026-12-04-j81-omarchy-gpu-results.md).

Compiled with Orchard's m1n1 container (`localhost/orchard-hardware-m1n1:bookworm`, `make USE_CLANG=1 ARCH=aarch64-linux-gnu CHAINLOADING=1 EXTRA_CFLAGS="-DQUIET_BOOT -g0"`): builds, the strings are in the binary. Not run on hardware in this exact form (the Hoolock-based predecessor was, and the rows are the same); first hardware check after merge: `orchard launch --disk ... --entry gpu-test` with the new m1n1 and `dmesg | grep powervr`.

Open (after merge, in orchard): bump `boot/m1n1/upstream.lock` to the merge commit, in the same PR as anything that needs it (see boot/m1n1/README.md).

Open the PR: `gh pr create --repo OrchardLinux/m1n1 --base main --head mattonik:a8x-gpu-bridge-settings --title "kboot: forward the A8X GPU's bridge settings to the device tree" --body-file <body>` (add the Claude Code footer).
