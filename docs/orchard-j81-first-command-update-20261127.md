# Update for Orchard: J81 first command consumed (run 85). PR is posted, short message below is NOT posted (Martin posts)

PR: https://github.com/OrchardLinux/gpu/pull/12 (branch `mattonik:j81-first-command-20261127`, commit `cbe8eb4`): `a8x/FIRMWARE-BOOT.md` section "The first command" (result, the pins, the stall before them, questions for Orchard). Pushed and updated 27 November 2026 after run 85.

## Short message for Discord / X
J81 (A8X, iPad Air 2): Apple's META firmware now consumes its first host command under Linux (empty type 8 on the device-control ring: consumer index moves, CONTROL+0x1024 counts, thread 0 answers the slave port). The missing piece was the governor pins from Orchard's A9 notes (POLICY +0x0c = 4, POLICY +0x688/68c/6f0/6f4, CONTROL +0x1028..+0x1040) — after ~20 boots of host-side dead ends. Thank you @brkosebay. No job yet; slot load next. Details and the stall before it: https://github.com/OrchardLinux/gpu/pull/12
