# Stage C5 result (2026-12-03): the post-3D wedge is fixed (request 102)

Payload stage-c5 (sha256 b63e4d0c...7f10), patch 14 amended with Apple's 19H394 3D record tail: stamp block at work +0x878/+0x87c/+0x880, start/finish words at W+0x868 (kept 0, A9 fixed word dropped). Runner barrier now refills the target with 0x5a5a5a5a.

One boot, no runtime-PM resets, no "hang:" lines in dmesg:
- b, c, t: pass, FAULT_LINES=0.
- r (clear x3, three processes/VMs): all PASS 1024/1024, ~3.1-3.5 ms each, FAULT_LINES=0 (was: run 2/3 wedge).
- r2 (two renders per VM, sentinel-checked): both runs PASS, batches 3.9 ms + 1.4 ms, FAULT_LINES=0 (the old 5.7 s second batch was the scheduler timeout + reset after the wedge).
- tri (triangle, 904 x 0xff0000ff + 120 x 0xff00ff00): run 1 and 2 PASS counts, FAULT_LINES=0.

Root cause (request 102): the firmware's 3D retirement reads its stamp block at record +0x878; our A9-form record had it at +0x888, so the retirement's mirror store used a zero address/value, which stopped the DM0 passes (DC ring never served). Apple's start/finish words also point 0x10 lower (W+0x868).
Not needed: TAKEN=1, park-VM mappings, DC NONE, PLATFORM +0x254, skip park.
