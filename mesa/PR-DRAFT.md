# PR draft for OrchardLinux/mesa: the Apple A8X device info (2026-12-04) — OPENED: OrchardLinux/mesa#56

Branch `mattonik:a8x-device-info` (https://github.com/mattonik/mesa/tree/a8x-device-info), one commit `393bd1edfcd5` on OrchardLinux/mesa `main` 92b90cf. Fork `mattonik/mesa` created 2026-12-04.

Title: `pvr: add the Apple A8X (T7001) device info`

Body: registers BVNC 7.5.8.3 (the iPad Air 2's GPU, GXA6850, eight clusters; the kernel decodes CORE_REVISION 0x00070500 / CORE_ID 0x011b0803 the way it gives 3.10.4.5 for the A8). The entry is the A8's with the A8X's identity and num_clusters; every other field is the A8's and unverified for this GPU. Tested on a J81 with the A8X kernel series (OrchardLinux/linux#165): the loader finds the device, 46 of 47 rungs of our test ladder pass (depth16 fails, vkmark rungs not run); results in research/2026-12-04-j81-mesa-a8-vulkan-results.md. Depends on the kernel series for a device to exist.

Open: `gh pr create --repo OrchardLinux/mesa --base main --head mattonik:a8x-device-info --title "pvr: add the Apple A8X (T7001) device info" --body-file <body>` (add the Claude Code footer line).
Not built since: the Mesa tree was last built in the container with exactly this diff (bundle in orchardlinux/mesa-build/bundle).
