# Request 104 result: a textured triangle on the A8X is four programs-page blocks on top of the Gouraud variant, plus one texture BO

Offline only. Nothing touched the hardware. The private Apple decodes were not needed.

## Sources

- **Context:**
  - the stage C6 shaded results;
  - my request 103 RESULT and `t5-edit-lists.tsv` (variant "2" is the base here);
  - `g5i.gfx`;
  - `gen_j81_clear_rpl.py` (the `--variant`/`--edits` path, the BO records).
- **OrchardLinux/mesa `7df85604e5`** (local copies of the public tree):
  - `g5p/g5p_usc.c`: `sample_g4p` (Apple's A8 f_tex bytes) and `iterator_g4p`;
  - `vulkan/pvr_arch_tex_state.c`: the Rogue TEXSTATE packing and its A8 rules;
  - `vulkan/pvr_arch_g5p.c`: `g5p_load_background_g4p` (Apple's A8 load: state + sampler `00000fff 02022400 0 0` DMA'd into common dwords 0 and 4, controls `10000004 10008004 90010006`);
  - `vulkan/pvr_arch_g5p_gfx.c`: `loader_program`, `fs_uploads`, `static_frag`;
  - csbgen `texstate.xml`.
- **OrchardLinux/gpu `SHADERS.md`:**
  - the 12-byte sample instruction table;
  - Rogue texture state on the A8;
  - the common-store layout;
  - the wait between iterator and sample;
  - the plain iterator for coordinates.
- **Orchard `a10/RENDER.md`:** the tex capture (DOUTI `03050202 80400000`, uniform size 2) and the Morton y-first note.

## Tags

- **code:** our code and payloads; Mesa's source and XML.
- **capture:** our hardware results, stages C3–C6.
- **orchard:** Orchard's docs and the Apple captures they report.
- **inferred:** my reading, not proven.

## Short answers

### 1. Texture state, and where it lives (t1)

**The structure** (orchard, code): the A8 TPU takes **Rogue's TEXSTATE words**, image word 0/1 + sampler word 0/1. The sampler takes 4 dwords. Orchard saw the A9's state read garbage on the A8. Apple's A8 cube state `60008863 003f00fc 30008007 000040b0` decodes field for field with Rogue's layout.

**For an 8×8 RGBA8 twiddled texture at `0x1_01000000`:**

| Word | Value | Fields |
|---|---|---|
| image word 0 | `60000a61 0007001c` | 2D; identity swizzle (swiz0..3 = 0, 1, 2, 3); U8U8U8U8 = 12; width − 1 = 7, height − 1 = 7 |
| image word 1 | `00000001 00004040` | 1 level, mipmaps_present 0, alpha_msb 0 (the A8 rule for 8-bit RGBA), texaddr = address >> 2 at bit 16 |
| sampler | `00000fff 02002400 0 0` | Apple's A8 load sampler with `non_normalized_coords` (bit 49) cleared: point filtering, clamp to edge on u/v/w, LOD 0..0, dadjust `0xfff` (no bias) |

- **Bilinear:** sampler high word `02002450` (mag and min LINEAR).
- **Linear form:** textype STRIDE, with `STRIDE_IMAGE_WORD1` = stride − 1 in texels.

**Where it lives** (orchard): in the **common store**, image at dword 0 and sampler at dword 4 (the A8's single-image form names no slots). The pixel task's existing uniform/texture DMA copies it: one DOUTD of 8 dwords.

**There is no "TEXSTATE" DOUT item or magic.** Apple's A8 does the same with plain DOUTDs.

**What changes against variant 2:**

| Word | Change |
|---|---|
| TEXUNICODEBASE `0x1040` | unchanged (same DOUTD program) |
| UNIFORMDATABASE `0x1440` | the pointer stays; its data `+0x440` becomes `{0x3_00001380, 0x90000008}` (8 dwords into common 0) |
| state + sampler | at programs `+0x380`/`+0x390` |
| SIZEINFO1 / SIZEINFO2 | unchanged: 4 dwords of DMA data, 8 common dwords below one 16-dword unit |

### 2. The sample instruction (t2)

The A8 form is Apple's f_tex (Mesa `sample_g4p`, iOS capture): **`1a 59 00 41 00 01 88 01 00 01 00 80`**. Byte by byte:

| Byte | Value | Meaning |
|---|---|---|
| 0 | `1a` | sample |
| 1 | `59` | narrow result (4 × f16), sampler slot 1 |
| 2 | `00` | destination half 0 |
| 3–4 | `41 00` | image at common dword 0 |
| 6 | `88` | implicit LOD, sampler dword 4 |
| 8 | `00` | coordinate dword × 2: r0 = u, r1 = v, as f32 |

The 32-bit result form is `1a 79 …`.

**The coordinates come from the plain f32 iterator.** There is no special "iterate for TPU" form: Apple iterates a texture coordinate with the same plain iterator. Orchard found the **wait between iterator and sample** necessary on the A8.

**The smallest shader** (30 bytes):

| Bytes | Instruction |
|---|---|
| `18 11 00 81 04 00` | iterate u, v (2 × f32, set 1) |
| `4d 00` | wait |
| `1a 59 00 41 00 01 88 01 00 01 00 80` | sample |
| `4d 00` | wait |
| `1c 21 00 09 00 82` | emitpix 2 words |
| `00 80` | END |

The sample writes its f16 RGBA straight into the halves emitpix takes (orchard). **Proven on J81:** wait, emitpix and END. **Not proven:** the f32 iterator and the sample.

### 3. Vertex side (t3)

**Nothing changes** (code, capture). Variant 2's outputs 4 and 5 are already (i & 1)·1.0 and (i >> 1)·1.0, which are u, v = (0,0), (1,0), (0,1).

The existing vec4 DOUTI (4D, perspective, set 1) supplies them. The f32 iterator reads its components 0–1. There is **no texture-coordinate DOUTI mode**. A vec2 DOUTI (`03050202`, A10 capture) is optional.

Keep the perspective form: the A8's no-perspective iterator is uncaptured and read zeros in an Orchard port.

### 4. Memory (t4, t7)

**Placement:** a general-heap BO at **`0x1_01000000`**, one page. It sits above the full-panel target (`0x1_003a0000` + 12 MiB). The texaddr field is address >> 2; base alignment beyond a page is unknown (inferred).

**Twiddled power-of-two** is Apple's rule. The STRIDE form also samples on the A8, but its stride alignment is unknown, so T2L is a fallback.

**Morton order is not settled.** Our render target suggests x on the even bits; Orchard's A10 says y first. T2's picture decides it (inferred).

**No extra fence.** The replay writes BO contents before any job, and the GPU already reads CPU-written pages correctly (capture). Each run is a fresh VM. Rewriting a texture between jobs is untested.

### 5. Work-record fields (t4)

**Unchanged:** usc_pixel_output_ctrl, pixel_output_width 2, EVENT_PIXEL_PDS_INFO `0x402`, `0xfd8` = 4, the PBE words, `ta_program` and the scratch words.

**`tpu_border` = 0 is fine.** Clamp to edge never reads the border table (inferred).

**No TPU word is known** in the A8X 3D/TA records (the 3D loader map has none). Texture-cache partitioning is **unknown**.

### 6. Edit lists (t5, t7, t6)

Each T row-set is complete against the g5i base. It repeats variant 2's words, because the generator applies one variant's rows only. Each word appears once, with the g5i old value.

| Variant | What it tests | Expected |
|---|---|---|
| **T1** (68 words) | variant 2 + state/sampler + DMA data + pixel USC `r0 = r1 = 0.5`, sample, wait, emitpix | every triangle pixel = texel (4,4) = **`0xff809090`** (the same for either Morton order) |
| **T2** (63) | the 30-byte iterate/sample shader | texel (floor(8u), floor(8v)), 2×2 pixels per texel; e.g. pixel (9,9) = `0xff801010`, (15,15) = `0xff807070` |
| **T2L** | T2 with the linear STRIDE state and linear contents | as T2 |
| **T3** / **T3c** | sampler `02002450` | a smooth ramp between texel centres; T3c at (0.5, 0.5) = **`0xff808080`** |

**New BO** (t7): `0x1_01000000`, 4 KiB, 64 texel words `0xff80GGRR` with R = 32x + 16, G = 32y + 16, laid out in Morton order (or linearly for T2L). The generator needs one BO record (kind 0, data).

**Failure meanings** (t6):
- **all zero:** state or address words wrong, or the DMA did not land;
- **one constant wrong colour:** coordinates or swizzle;
- **transposed picture:** y-first Morton;
- **scrambled blocks:** not Morton;
- **constant texel (0,0):** an iterator slot problem;
- **stall:** smp or iterator encoding;
- **fault:** the fault address shows the texaddr shift.

## Not verified / unknown

- **Every new encoding is unproven on J81:**
  - the TEXSTATE words;
  - the sampler words (Apple's with one bit cleared; LINEAR bits from the XML);
  - the 8-dword DOUTD;
  - the f32 iterator `18 11`;
  - the sample `1a 59`.
- The TPU's Morton bit order.
- The stride alignment of the linear form.
- The twiddled base alignment.
- TPU cache rules between jobs.
- Whether the A8X needs any TPU setup Apple does outside these words (none known).

## Files

- `t1-texture-state.tsv`: the image and sampler words, field layouts, where they live.
- `t2-smp-encoding.tsv`: iterate → wait → sample → wait → emitpix, byte by byte.
- `t3-vertex-uv.tsv`: the vertex side (unchanged from variant 2).
- `t4-memory-and-records.tsv`: BO placement, layout, caches, record fields.
- `t5-texture-edit-lists.tsv`: variant / page / offset / old / new / proven? / purpose, for T1, T2, T2L, T3, T3c on top of variant 2.
- `t6-failure-signatures.tsv`: what each outcome means, and the next step.
- `t7-new-bos.tsv`: the texture BO (VA, size, contents in hex, twiddled and linear).

## Reviewer note (2026-12-04)

**The request's SHA256SUMS covered only part of the request.** It lists its five context files with paths relative to `context/`, and all five verify from there. INSTRUCTIONS.md is not listed, so it was read unverified.
