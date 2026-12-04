# Stage C6 (2026-12-04): shaded triangles on the A8X through the DRM driver (request 103)

Payload `artifacts/live/private/stage-c6-payload-20261204/linux.bin` (sha256 3992d86e...3f00); replays built from the researcher's `t5-edit-lists.tsv` by `gen_j81_clear_rpl.py --variant V --edits ...` (old values asserted). One boot, no kernel change, no reset, no fault or timeout in dmesg.

| Variant | Check | Result |
|---|---|---|
| 3a (`s3a.rpl`) | pixel (15,15) = 16x+8 | 0xf8 PASS: the raster-position read `1c 21 DD 68` works, absolute coordinates; 1-word emitpix and EOT format 8 work |
| 3b-32 | pixel (15,15) = 0xff787880 | exact PASS: bank-0 shifts/mov_imm/iadd forms work |
| 3b-full | (1535,2047) = 0xffbfff80 | exact PASS: full-panel ramp, shown on /dev/fb0 |
| 2 (Gouraud, SIZEINFO1 0x00800420) | pixel (15,15) = 0xff807878 (predicted 0.47, 0.47, 0.5) | PASS first try: DOUTI coefficient program, narrow iterator, vout slots 4-7, VDM_STATE4 8, OUTPUT_SEL 0x08010000 all work; photo shows the smooth gradient |

Unverified: the hue-to-channel naming on the panel (show_on_panel swaps R/B; the numbers match the prediction). Not tried: Gouraud on the full panel (only 32x32 variant built).
Background pixels read 0x3c00 in the integer-format variants (the unchanged background program writes f16 raw): expected.
