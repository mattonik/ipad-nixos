# GPU drivers for other Apple A-series chips: what exists and what the A8X (J81) can reuse (2026-12-04)

Sources (read-only, 2026-12-04): OrchardLinux/gpu README and a8/, OrchardLinux/orchard `devices/*/device.toml`, OrchardLinux/mesa PR list, `examples/ipod-gpu-drm`, thisiscamk/ipad-air-j72-linux. Nothing was run.

## What others have (state as published)
| Chip | Device | State |
|---|---|---|
| A7 (G3) | iPad Air 1 (J72), thisiscamk/ipad-air-j72-linux | "A7/G3 GPU qualified from RAM"; same repo has an **internal-storage install with iOS retained** and a USB-assisted boot, working desktop, touch, Wi-Fi, audio, charging |
| A8 (T7000, GX6450) | iPod touch 6 (N102), iPhone 6 (N61), iPad mini 4 (J96) | **N102: GPU desktop (labwc and Qt through Zink on the Vulkan driver), display-DART scanout**; N61: tester kit 4 passes (Vulkan, ladder 51/52, display); vertex textures and a Wayland stop open (orchard#196, mesa#18); J96 earlier bring-up |
| A8X (T7001, GXA6850) | iPad Air 2 (J81) | Orchard's table is stale: "power-up reached, no job submitted". Ours: jobs, 3D, textures, depth, animation, adbe scanout (this repo) |
| A9 (S8000/S8003) | iPad 5 | labwc desktop and Firefox with hardware WebRender; powervr backend merged in orchard (#138); Mesa PRs: WebGPU, Google Maps shaders, MSAA |
| A10 (T8010, G9P) | iPad 6 | Hyprland with all effects at 60 fps (Zink on the G9P Vulkan driver); compute, storage images, MSAA |
| A11 (T8015) | iPhone 8/X | compute, MMU-fault reporting (kernel PRs by ryzensnyper) |
| A12 (G11) | | Mesa `asahi` driver targeted at it (mesa#44/#45) |
| A5/A6 (SGX543, armv7) | | a gallium SGX543 driver PR (mesa#32, open) |
OrchardLinux/mesa is Orchard's fork: upstream Mesa plus the PowerVR `src/imagination` Vulkan driver for Apple GPUs (compiler `pco`, per-generation backends g5p/g9p), "not proposed upstream"; the notes say the drivers were written with AI assistance and checked on hardware (same method as ours).

## What this means for the A8X
1. **The shader compiler and the Vulkan driver exist for the A8** (same Rogue Series6XT family as the A8X, "the shader encoding matches the A10's" per their iOS captures). Our hand-assembled USC/PDS words (request 103/104/105/106 edit lists) came from reading exactly that Mesa code (`g5p_usc.c` `sample_g4p`, `iterator_g4p`, the A8 EOT forms). So the hand-built path is a stepping stone, not the end: the real path is **Orchard's Mesa on J81 through our kernel driver**.
2. **Our runner is already their A8 userspace contract**: `a8-gpu-drm.c` derives from `examples/ipod-gpu-drm`; the DRM_PVR streams, the A9-form records and the VM/BO ioctls are what their Mesa winsys uses. What differs on the A8X: the core configuration (their example says "the A8X has a different GPU"), so Mesa needs a device-info entry for the J81's BVNC (cores/clusters, features, ERNs).
3. **Their tester kits exist**: `a8-vk-smoke`, `a8-vk-ladder` (Vulkan ladder), vkmark, a Vulkan bundle built by `vk/make-bundle.sh` from Mesa's A8 branch (`-Dvulkan-drivers=imagination`, built on aarch64 Linux, e.g. our Linux builder).
4. **Zink on that Vulkan driver gives OpenGL**: which is what niri/Quickshell (floe) and labwc need. On N102 labwc and Qt already run that way. So floe's accelerated-graphics requirement could be met on J81 by this route, not by software rendering.
5. **Storage precedent**: thisiscamk's J72 install keeps iOS and runs from internal storage; Orchard has `orchard install` (device.toml marks `storage_write = working` for J81). Use these instead of inventing a storage layout (Martin allowed internal storage 2026-12-04; first write still needs the exact layout agreed).

## Proposed experiments (ranked, none run yet)
- **E1 (no hardware)**: build Orchard's Mesa A8 branch Vulkan bundle for aarch64 on the Linux builder (`vk/make-bundle.sh`); find the branch name/PR (mesa#18 area).
- **E2 (hardware, one DFU)**: our kernel (`j81-series`) + the `ipod-gpu-drm` example staged for J81 (our LDR instead of the N102 firmware), `a8-vk-smoke`/ladder; expect failures at the BVNC/device-info lookup first: add the J81's BVNC entry to Mesa's `pvr_device_info`, rebuild, retry.
- **E3**: if Vulkan runs: Zink + labwc (as on N102) on J81, then niri/Quickshell (floe) on the same stack.
- **E4 (docs)**: a small PR to OrchardLinux/gpu updating the A8X row with our results (jobs, 3D, KMS flip, touch demo), after the display DT PR.
Open: how much of the N102 A8 kernel path differs from our A8X variant (their kernel `drm/imagination: apple:` A8 commits are in orchard main; ours are the 14-patch series that needs the rebase); whether the A8X's USC differs from the A8's in anything Mesa's compiler assumes (cores, unified store sizes: our vertex program needed vs_usc_unified_size 4 → 6 in one untested variant).
