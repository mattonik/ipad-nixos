# Update for Orchard (draft, nothing posted yet): J81 first command, runs 66 to 84

Branch `j81-first-command-20261127` in `~/Work/Sandbox/orchardlinux/gpu` (one commit on `origin/main` `14745ea`, after PR #10 merged): extends `a8x/FIRMWARE-BOOT.md` with "The first command". Not pushed. Push target `mattonik/gpu` (remote `fork`), PR into `OrchardLinux/gpu`.

## PR title
a8x: J81 first host command is not consumed: what we measured and what we ruled out

## PR body
Follow-up to #10. With Orchard's A8/A9 page-table flags, the perf table, POLICY and hardware objects, J81's firmware is alive and idle, but the first host-to-firmware command (the empty type 8 on the device-control ring, Apple's host sequence write for write) is never consumed. `a8x/FIRMWARE-BOOT.md` gains a section with the measurements (RGX `0xb10` holds `0x10` after a counted kick and nothing else moves; `0xbc8` / `0xb08` ignore host writes; a slave-port request stays pending 30 s with the PMGR clock on; `EVENT_STATUS 0x130 = 0x200` with a BIF bank-1 instruction-fetch fault we have cleared, invalidated and mapped around without effect; our ConfigRAM list is Apple's word for word) and the list of host-side variables that are now negative. Inferred from the decode (via Orchard's `minim.py`, which works on the J81 text): thread 0 sleeps on a META trigger and the MTS-to-META delivery is what never happens.

It ends with questions we would like Orchard's help with: what an A8/A9 reads in `0xb10 / 0xb98 / 0xbb0 / 0x130 / 0xb08 / 0xb20 / 0xb54` and a pending slave-port request after alive and after the first kick; whether the first type-8 is consumed with the same host sequence; whether the timer tick starts with no host write after the release; anything A8X-specific in the MTS to META path.

No Apple data is committed. One device (iPad Air 2, 19H394 firmware).

Written with AI assistance (Claude) and checked on the hardware.

## Short message for Discord / X
J81 (A8X) update: Apple's META firmware is alive and idle under Linux with Orchard's A8/A9 flags, but the first host command (empty type 8 on the device-control ring, Apple's host sequence) is never consumed. The kick reaches the MTS (RGX 0xb10 = 0x10) and nothing wakes the firmware's thread 0; clocks are on, ConfigRAM is Apple's, MMU fault cleared/mapped/invalidated with no effect. Write-up with all numbers in a8x/FIRMWARE-BOOT.md (PR coming). If anyone with a working A8/A9 can read RGX 0xb10/0xb98/0xbb0/0x130/0xb08/0xb20 after alive and after the first kick, that would tell us a lot.
