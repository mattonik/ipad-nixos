# Stage C10 (2026-12-04): adbe display takeover and GPU frames flipped through KMS on J81

Payload `artifacts/live/private/stage-c10-payload-20261204/linux.bin` (sha256 8ada6bc6...f495); kernel branch `j81-adbe` (disp0 + disp0_dart nodes from request 107's patch, adapted; no panel supply, DART bypass, 64 MiB CMA). Static `modetest` from the Linux builder (nixpkgs pkgsStatic.libdrm). Runner `a8-gpu-drm kms FILE.rpl N` (new KMS client, see below).

## Results
1. **adbe takes the panel over cleanly on the first boot.** dmesg: `Initialized simpledrm ... minor 0` (boot framebuffer), then `Initialized adbe 1.0.0 for 206200000.display-controller on minor 1` and `fb0: adbedrmfb frame buffer device`; `card1`, `card1-eDP-1`; CMA pool created (64 MiB at 0x878000000, 52992 kB free); `modetest -M adbe -c/-p`: eDP-1 connected 1536x2048@60 Hz, CRTC 37, XR24 primary plane. Interrupt 103 counted ~1350 interrupts in a 15 s modetest run (vblank/flip-applied are real, not the 100 ms timer fallback). No adbe/fault/DART messages.
2. **modetest sets the mode** (`-s 39@37:1536x2048@XR24`): exit 0.
3. **GPU frames flip through KMS** (`a8-gpu-drm kms sA2-full.rpl 120`): two 12 MiB dumb buffers (pitch 6144) created on the adbe card, PRIME-exported, **PRIME-imported into powervr and VM-mapped** (first time anywhere on an Orchard device), the GPU renders the rotating Gouraud triangle into the free buffer (render-target address at programs +0x100 switched per frame), first frame SETCRTC, then PAGE_FLIP with events: **119 flip events at 16666-16670 us (60.0 Hz), no error, no fault**.

## The KMS client (boot/orchard-stage/j81-gpu-stage/src/a8-gpu-drm.c)
`kms` mode of the runner: opens the adbe card node, takes DRM master, reads the single CRTC/connector/mode (legacy GETRESOURCES/GETCONNECTOR), creates 2 dumb buffers, exports/imports them (DRM_IOCTL_PRIME_HANDLE_TO_FD / FD_TO_HANDLE) and maps them at 0x1_02000000 and 0x1_02c00000 in the replay's VM, ADDFB2 (XR24), and per frame: wait for the previous flip's event, switch the target address, apply the anim data, submit, then SETCRTC (frame 0) or PAGE_FLIP+event. Prints the interval statistics of the flip events. Pacing is the panel's 60 Hz.

## Cube through KMS (same boot)
`a8-gpu-drm kms sCube-full.rpl 600` (rotating textured depth-tested cube, CPU-written vertex table per frame): **599 flip events, interval min 16659 us, max 16689 us, average 16667 us** = 60.0 Hz with no missed refresh in 10 s (a miss would show as ~33333 us); GPU time 4.56 ms average per frame (the 523 ms maximum is the first frame after idle); no adbe/powervr/DART messages. End to end the picture path is now GPU -> scanout buffer -> flip, no CPU copy; the previous /dev/fb0 copy path gave ~30 fps.

## Touch-driven cube (stage C11)
apple_z2 loads in the C10 payload once the touch firmware is on the iPad (`/lib/firmware/apple/j81-fwstart.z2fw` sent over serial): `iPad5,3 Touchscreen` registers as event2, `apple-z2-irq` on GPIO 84, 349104 bytes of input events in 30 s of touching. `touchcube` (boot/orchard-stage/j81-gpu-stage/src/touchcube.c) turns the events into a rotating cube (drag + inertia, pinch zoom, Home quits) and writes the vertex table to /tmp/cube.vtx; the runner (`kms FILE N LIVE`) reads it each frame. Result (Martin, live): the cube follows the finger; 5351 frames after ~90 s with no adbe/powervr/z2 error in dmesg.
