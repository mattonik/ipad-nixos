# Stage C7 (2026-12-04): texture sampling on the A8X through the DRM driver (request 104)

Payload `artifacts/live/private/stage-c7-payload-20261204/linux.bin` (sha256 13a4411c...8181). Replays from the researcher's `t5-texture-edit-lists.tsv` via `gen_j81_clear_rpl.py --variant T* --tex ...`. One boot, no kernel change, no fault/timeout, no reset.

| Variant | Check (32x32, pixel (15,15) = word 255) | Result |
|---|---|---|
| T1 constant (0.5,0.5) | 0xff809090 (texel (4,4)) | PASS: TEXSTATE image+sampler words, 8-dword DOUTD into common 0/4, `1a 59` sample, wait, emitpix all work |
| T2 nearest, interpolated (u,v) | 0xff807070 | PASS: f32 iterator `18 11`, Morton with x on the even bits (the render target's order) is right; no need for T2alt/T2L |
| T3c bilinear at (0.5,0.5) | 0xff808080 | PASS (sampler 02002450) |
| T3 bilinear, interpolated | 0xff807878 | PASS: exactly 0.25 between texel 3 (0x70) and 4 (0x90) at u = 3.75 |

Unverified: the T2 picture on the panel beyond the one pixel (the sampled words), twiddled base alignment, linear STRIDE form (sT2L untried), rewriting a texture between jobs, mipmaps, wrap modes other than clamp.
