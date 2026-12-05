# Request: the A8 shader forms Mesa cannot encode yet (blocks a GPU desktop on the iPad Air 2 and the other A8 boards)

Status: FILED 2026-12-05 in the research mailbox (to-builder). Files in `context/` are the evidence; everything else is below.

## Why this matters

The iPad Air 2 (A8X, J81) now runs Orchard's `pvr_apple` kernel driver (OrchardLinux/linux#165) and Orchard's Mesa Vulkan driver (OrchardLinux/mesa, the A8X device entry is merged). Compute and triangle tests pass from Omarchy's own userspace. A **GPU-drawn desktop** (a Wayland compositor on zink, Qt Quick, GTK on the GPU) still falls back to software, because Mesa's A8 shader backend (`src/imagination/g5p/`, the "G5P" compiler for the A8/A9) only encodes shapes it has **captured from Apple's own A8 compiler**, and refuses everything else with a named message. Each refusal turns a draw into "pipeline admitted without programs" and the picture stays black. The same limit applies to every A8 device (iPod touch 6 and iPhone 6 have a GPU desktop only for the shader mixes that happen to fit).

## What we found (all measured on a J81, 2026-12-05)

1. The image's `gpu-probe` (a constant-green GLES triangle, then a read-back) fails with `GPU-PROBE FAIL: drew green, read back 0,0,0`. The triangle itself compiles and draws. What is refused is **zink's own helper pipeline for the read-back**: a gallium blit shader (vertex: two FLAT in/out; fragment: `sampler2D` + one `INTERP_MODE_NOPERSPECTIVE vec4` texcoord). See `context/zink-nir-dump-probe.log` (made with `ZINK_DEBUG=nir NIR_DEBUG=print_fs`).
2. Refusal 1: `A8 no-perspective iterator not captured` (`g5p_usc.c`, `iterator_g4p`, flag `G5P_ITER_LINEAR`, set in `pco_g5p_general.c: read_varying` for NOPERSPECTIVE varyings and for flat sets past the u8 C-term load).
3. With refusal 1 removed (experiment: iterate it with the smooth form, `context/exp-a8-linear-as-smooth.diff`; exact for a blit because w is constant), refusal 2 follows at once: `A8 fragment texel read not in a captured form: op 4, dim 1, float result, variable level` (a 2D `texelFetch` with a variable level, `pco_g5p_general.c: emit_tex_ext`; `dim 1` is the 2D sampler enum, first misread here as 1D). The A8 fragment texture path accepts only its own sample form (`sample_g4p()`); every texel read, array, shadow and texel-buffer form is refused by name.
4. So the backend has a **chain** of uncaptured forms. `context/refusal-sites.txt` lists every refusal site (25 lines, 13 distinct messages).

Distinct refusals in the A8 path (message: what it covers):
- `A8 no-perspective iterator not captured`: noperspective varyings; flat sets past the C-term load.
- `A8 centroid iterator not captured`; `A8 saturating iterator not captured`.
- `A8 iterator on the second dependent-read counter not captured`; `A8 flat read on the second dependent-read counter not captured`.
- `A8 position iterator: both sets in one read not captured in f32`.
- `A8 texture sample form not captured`; `A8 fragment texel read / texture sample not in a captured form: op, dim, array, shadow, texel buffer, result type, constant/variable level`.
- `conditional negative branch form not characterized`; `integer modifiers not characterized` (these two are A9-side).

## What we need (pick whichever route you can do)

**A. Static route, no device needed (preferred).** Apple's A8 compiler is the `AGXMetalA8` userspace bundle (the Metal compiler plugin that emits the USC machine code). It is in the iPadOS 15.8.x dyld shared cache (IPSWs for the J81 are on the NAS, `firmware/ipsw/extracted/19H422_iPad5,3/`, and the other A8/A8X builds listed in `INDEX.md`). Decode its **encoders** for:
  1. the varying iterator with no perspective (and centroid, saturate, second DRC), as a delta against the captured smooth form `18 09 04 81 10 00` (see `context/g5p_usc.c.iterator_g4p.excerpt.c`);
  2. the texel read (`txf`/`read`) forms: 1D, 2D, array, with constant and variable level, float and integer results; plus shadow compare and texel buffers;
  3. the texture sample forms beyond the captured one (gradient, bias, offset, cube).
  Deliver per form: the byte encoding with a register/operand layout, and the evidence (function, address in the 19H422 build).
**B. Capture route.** Run Apple's Metal compiler on an A8-family device under iPadOS (the earlier `a8-shadercap` captures on iOS 12.4 were made this way) for the MSL variants that produce these ops (we can supply the list), and decode the resulting machine code. The J81 still has iPadOS in its NAND.
**C. Inference route.** The A9 forms are already captured (`textypes.md`, `probes.metal`); the A8 iterator and sample forms differ from them in a regular way (`08 0b 04 08` on the A9 versus `18 09 04 81 10 00` on the A8). If the A8 delta for the missing forms can be derived from a few more A8 captures, say which.

## How to reproduce the refusals on a device (J81 or any A8 board with the GPU kernel)

```
export XDG_RUNTIME_DIR=/run/user/1000 WLR_RENDERER=gles2 WLR_RENDER_DRM_DEVICE=/dev/dri/renderD128 \
  WLR_DRM_DEVICES=/dev/dri/card1 MESA_LOADER_DRIVER_OVERRIDE=zink PVR_I_WANT_A_BROKEN_VULKAN_DRIVER=1 \
  MESA_SHADER_CACHE_DISABLE=true ZINK_DEBUG=nir NIR_DEBUG=print_fs
/usr/lib/omarchy-a/gpu-probe /dev/dri/renderD128 /dev/dri/card1
```
Success is `GPU-PROBE PASS`. After that, the real target: a hand-started `labwc` on the GPU (see `research/2026-12-04-j81-omarchy-gpu-results.md`) showing the shell and its windows instead of a black screen.

## What we can run for you
- A rebuilt Mesa bundle in our container (`mesa/build-in-container.sh`), copied to the J81 in a minute, and the probe/ladder rerun: any encoding you give us can be tested the same day.
- A list of every shader the compositor, Qt Quick and GTK send through zink (dump with `ZINK_DEBUG=nir` and `NIR_DEBUG=print_fs` while the real desktop runs) so the forms can be ranked by how often they occur.

## Out of scope / constraints
No Apple binaries or captures go into git; the IPSWs stay on the NAS. The J81 is only used when its owner puts it in DFU; nothing here needs it unless route B is chosen.
