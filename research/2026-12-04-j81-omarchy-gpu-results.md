# Omarchy A on the J81 GPU kernel (2026-12-04, Orchard `launch --disk` from the Mac)

Setup: fresh `orchard install omarchy-a --disk ... --replace --ssh` (the first disk was lost to my module swap, see below); our rebased kernel (`j81-gpu-rebase-test` tree, `localversion-gpu` = "-gpu", release 7.3.0-rc1-gpu-orchard-apple-4k) installed BESIDE the stock one by `boot/orchard-stage/omarchy-gpu/install-gpu.sh` (own /boot/gpu-test entry, own /usr/lib/modules/<release>, own initrd built with orchard's `producers/platform_layer.py initrd()` from our modules, GPU firmware in /usr/lib/firmware/apple, the A8X Mesa ICD in /opt/a8vk). Launch: `orchard launch --disk ... --entry gpu-test --m1n1 <our m1n1> --palera1n-version 2.4` (our m1n1 fills `apple,bridge-settings`; the published m1n1 does not: `powervr probe failed -22 bad or missing apple,bridge-settings`).

Results (E = measured):
- E: Omarchy desktop boots and shows on the panel on the GPU kernel (adbe takes the panel over, fb0 adbedrmfb).
- E: with our m1n1, powervr probes: CORE_REVISION 0x00070500, card0 (powervr) + renderD128, card1 (adbe).
- E: our Vulkan driver (bundle, A8X device entry) from the Omarchy userspace: device "PowerVR Apple A8X" api 1.2.366; compute PASS 32/32; triangle PASS (inside 420/420, outside 3484/3484).
- E: Arch's Mesa 27.0.0.5 zink + our ICD (VK_DRIVER_FILES=/opt/a8vk/lib/powervr_icd.json PVR_I_WANT_A_BROKEN_VULKAN_DRIVER=1): wlroots (labwc 0.20.2) creates its GLES2 renderer: "OpenGL ES 3.1 Mesa 27.0.0-devel", GL renderer "zink Vulkan 1.2 (PowerVR Apple A8X)". Without PVR_I_WANT_A_BROKEN_VULKAN_DRIVER=1 the loader reports "Failed to detect any valid GPUs".
- Not working yet: a nested labwc (WLR_BACKENDS=wayland) then fails at "Failed to create allocator" (wlroots' gbm/dumb allocator on the render-only node). The live desktop still runs WLR_RENDERER=pixman (software).

Mistakes made on the way (kept for the record):
1. The first stage used a cached 3 November kernel tree from the touch work (kernel-tree-j81/f897...), not our build, and put its modules in /usr/lib/modules/7.3.0-rc1-orchard-apple-4k, the same release string as the stock kernel: both entries then loaded foreign modules and the system stopped before the network came up. Fix: a distinct release (-gpu), the modules beside the stock ones, a matching initrd, and the install script refuses a release without "-gpu". The disk was reinstalled (rehearsal disk).
2. The published m1n1 lacks our bridge-settings patch; use --m1n1 with ours.
