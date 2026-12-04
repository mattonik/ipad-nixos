# Hardening results on J81 (2026-12-04), stage C9 payload, no kernel change

Scripts: `boot/orchard-stage/hardening/` (multi.sh, suspend.sh); soak via the runner's loop mode. All on the booted iPad, one boot, dmesg grep for timed out|fault|reset|error|warn|BUG|DC: empty after every test.

| Test | Result |
|---|---|
| H1 soak, 32x32 variant 2, 20000 frames in one VM/context | avg 1.43 ms, one frame over 20 ms (the first one, 519 ms = firmware restart after idle), no stall |
| H1 soak, full panel 1536x2048 ramp, 1000 frames | avg 3.66 ms, max 5.4 ms, none over 30 ms |
| H2 four processes at once, 300 frames each, own VM/context each | all four finished all frames, every final result equals the single-process count (904 triangle-clear words), no fault/timeout |
| H3 six runtime-PM suspend/resume cycles (wait for `suspended`, then render twice) | every cycle rendered correctly: first job ~520 ms (firmware restart; one 560 ms), second job ~3.3 ms; status was `suspended` each time (waited 12-13 s, the 10 s autosuspend) |
