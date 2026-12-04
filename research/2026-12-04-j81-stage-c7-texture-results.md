# Stage C7 (2026-12-04): texture sampling on the A8X through the DRM driver (request 104)

Payload `artifacts/live/private/stage-c7-payload-20261204/linux.bin` (sha256 13a4411c...8181). Replays from the researcher's `t5-texture-edit-lists.tsv` via `gen_j81_clear_rpl.py --variant T* --tex ...`. One boot, no kernel change, no fault/timeout, no reset.

| Variant | Check (32x32, pixel (15,15) = word 255) | Result |
|---|---|---|
| T1 constant (0.5,0.5) | 0xff809090 (texel (4,4)) | PASS: TEXSTATE image+sampler words, 8-dword DOUTD into common 0/4, `1a 59` sample, wait, emitpix all work |
| T2 nearest, interpolated (u,v) | 0xff807070 | PASS: f32 iterator `18 11`, Morton with x on the even bits (the render target's order) is right; no need for T2alt/T2L |
| T3c bilinear at (0.5,0.5) | 0xff808080 | PASS (sampler 02002450) |
| T3 bilinear, interpolated | 0xff807878 | PASS: exactly 0.25 between texel 3 (0x70) and 4 (0x90) at u = 3.75 |

Unverified: the T2 picture on the panel beyond the one pixel (the sampled words), twiddled base alignment, linear STRIDE form (sT2L untried), rewriting a texture between jobs, mipmaps, wrap modes other than clamp.

## Full-panel textured render (same day)
`sT2-full.rpl` (nearest) and `sT3-full.rpl` (bilinear): the T2/T3 edit lists on the 1536x2048 linear target, non-cover (the g5i triangle spans the middle quarter, pixels 384..1152 x 512..1536, so the whole 8x8 texture is visible, ~96x128 px per texel). Replays hot-swapped over serial into /tmp of the live boot (same payload; build.sh now also writes them). Result: jobs ended in ~0.5 s each, no fault/timeout/reset; 393216 of 3145728 pixels are not the clear colour = exactly half of the 768x1024 bounding box (the triangle); the full target was shown on /dev/fb0. Panel picture to be confirmed by eye.
