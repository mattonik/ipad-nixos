# Research request 56 result: G5 is still blocked by the vertex fetch; batch P's readings are consistent; the untested "all A8 values together" variant and an iOS record capture are next

Offline only. Nothing touched the hardware, and no fetched code was run.

## Sources

- **The context:** `batchP-multi-m` (module h89), notes up to request 55, and module h89 `j81-gpu.c`.
- **Orchard Mesa `7df85604e5`:**
  - `g5p/g5p_usc.c` and `.h` (`g5p_usc_vout`, the A8 notes);
  - `g5p_recipes.c`;
  - `vulkan/pds/pvr_rogue_pds_encode.h` and `_defs.h` (DDMAD, DOUT);
  - `csbgen/rogue/ppp.xml`, `vdm.xml` and `cr.xml`;
  - `vulkan/pvr_arch_job_render.c` (ISP_ZLSCTL) and `pvr_arch_cmd_buffer.c` (the PPP header).
- **Orchard Linux:** `s8003_fill_3d`.
- **Request 45's** `gfx45.py`, `tri45.py` and `t2-triangle.tsv`.

## Tags

- **code**.
- **orchard-mesa**.
- **orchard**.
- **capture**.
- **inferred**.

## Short answer

1. **G5 can't be completed from this context. The remaining gap is the vertex fetch, not the vertex output.**
   - **Settled now:**
     - **Vertex output:** Orchard's note says Apple's A8 compiler emits vertex programs "byte for byte" as the A9 does, so `g5p_usc_vout` applies to the A8X. Position into slots 0–3 from temps is `1e14`, `1e15 0201 0100`, `1e15 0401 0200`, then the last, `5e15 06c1 0300` (t1). These are request 45's words.
     - **Apple's captured A8 fetch word `e0180002`** decodes with Rogue's layout, which our hardware-tested DOUT encoder matches: DDMAD with src0 = const32 6 (stride), src1 = temp 0 (the vertex index), src2 = const64 0 (base, data dwords 0–1), src3 = const64 2 (the DMA control, dwords 4–5).
   - **Not settled:**
     - **(a)** The capture's `fc00000a` DOUTU also names const64 0, the same dwords as the base. The transcription or the A8 operand form is unknown.
     - **(b)** The DMA control word (destination: unified store, offset AO, size) and **which USC bank the vertex program reads the fetched position from.** `g5p_usc_move(dst, src, bank)` needs the vertex-input bank, which the compiler's vertex-input lowering decides.
     - **(c)** The order of the A8's VDM draw words. Request 45's t2 has the packed `VDM_STATE0`–`5` and `INDEX_LIST0` (A8 `0x6e000000` | topology), but not the emission sequence of `pvr_arch_g5p_vertex.c`.
   - **A point or sprite is not simpler.** The PPP has no point object type (`OBJTYPE`: TRIANGLE, LINE, SPRITE_*…), and every primitive needs per-vertex positions, so the fetch (or a vertex index in the USC) is unavoidable. **Question 2's "smallest non-empty TA" therefore can't be built from this context either.**
   - **Files to add (question 5),** all OrchardLinux/mesa `7df85604e5`:
     - **`src/imagination/vulkan/pds/pvr_pds.c`** (`pvr_pds_vertex_shader`: the DDMAD data layout, the vertex-index temp, the DMA control word);
     - **`src/imagination/vulkan/pvr_arch_g5p_vertex.c`** (cited in request 45's t2 at lines 89–121: the A8 VDM index list and fetch);
     - **the file request 45's t2 cites as `gfx.c` 2851–2899** (VDM_STATE emission; probably `pvr_arch_g5p_gfx.c`);
     - **the g5p compiler file that lowers vertex inputs** (the `load_input` path for the vertex stage under `src/imagination/g5p/`).
2. **Batch P's readings are consistent and rule nothing new in or out:**
   - **`g2x4` `0x210`/`0x218` = `0xc0150000`** is the low half of **`0xe1c0150000`**, our free list (`F3_GPU_VA` + `0x150000`, PM control `+0x14`). The TA and 3D sides point at the same, correct list.
   - **`g2rgn` unchanged is expected even if the ISP walks every tile.** The ISP reads region headers and the TPC and doesn't write them, so this read can't tell "walked" from "not walked". Drop it as a discriminator.
   - **`g2ctx`:** the 3D runner is parked at word 26, awaiting `0x8`, as before.
   - **Our ZLS images (all 0) are what Mesa sends with no depth attachment** (`pvr_arch_job_render.c` packs ISP_ZLSCTL only when there's a depth or stencil attachment). The scissor, dbias and occlusion-query words match Orchard's A9 fill.
3. **The three most likely remaining causes, ranked:**
   1. **A8X-only record contents that no A9 template has.** The record tail after the grown cluster arrays, and anything Apple's A8X driver adds. **Test: capture a real iOS 3D record on J81.** A clear issued by any iOS app is enough: dump the `0x8c0` bytes behind the 3D channel's pointer ring. This decides everything below; it's a capture, not a batch shot.
   2. **The A8 values may only work together.** Each A8 value was tried alone: A8 pixel-output words (g2a, worse: no ZLS), A8 ISP_CTL (g2b), A8 TE_PSG (g2psg). **`g2c` (A8 pixel words + A8 ISP_CTL, built in request 49) never ran.** **New `g2all8`** = g2c + A8 TE_PSG `0x22000`. Orchard's A8 runs these values together and clears work.
   3. **Pixel back-end power or clock** (a pixel-only island off while the TA, ISP and compute run). `gfx_ps` = `0x3ff` in every log (all ten bits set). Which bit is the pixel back-end, and whether AUTO_PM gates it, is **unknown**; no safe one-change test is known. A read of the PMGR/Fender state at the stall would be the first step.

## Batches

### Batch Q, question 3 (h89; STATE+0 = 1; each shot also runs plain `spin256prog`)

| # | Shot | Change | Expected / meaning |
|---|---|---|---|
| Q1 | `g2c` (request 49, `payloads/`) | A8 pixel-output words + A8 ISP_CTL | ZLS bit 14 absent (as g2a) = the A8 pixel words still break ZLS; target written = fixed |
| Q2 | `g2all8` (new) | Q1 + A8 TE_PSG | target written = the A8 values work only together |
| Q3 | `g2b8psg` (new) | A8 ISP_CTL + TE_PSG, A9 pixel words | separates the pixel words from the other two |
| Q4 | `g3all8` (new) | `g3a` (64×64 twiddled) with every A8 value | Apple's captured pass shape with the A8 values |
| Q5 | `g2-clear32` | baseline | control |
| Q6 | `g2all8` + `g2x4` | the PM register read last | the 3D-side PM words with the A8 set |

Q3 and Q4 are built by `a8set.py`. It also rebuilds `g2all8` from `g2-clear32` identically (checked).

### Batch T, triangle: blocked until the four files above arrive

The vertex program, PDS fetch, VDM index list and PPP block will then be built on request 45's t2 words, with the A8 vout words above.

## Not resolved

- The A8 vertex-fetch operands and the vertex-input bank.
- The A8 VDM draw sequence.
- Which A8X-only record field blocks the pixel launch.
- The pixel back-end power state.

## Files

- `t1-g5-pieces.tsv`: each G5 piece with its status and words.
- `t2-batch-p-readings.tsv`.
- `t3-candidates.tsv`.
- `t4-batch-q.tsv`.
- `g2all8.py` and `a8set.py`.
- `payloads/`: `g2all8`, `g2b8psg`, `g3all8` and `g2c` (each with its `.expect`; g2c copied unchanged from request 49).
- `SHA256SUMS`.
