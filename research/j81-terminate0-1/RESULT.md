# Request 96 result: VDM page +0x100 is not TERMINATE0 but the PPP varying-state header; the resize tool corrupts it, which hangs every resized TA. The real TERMINATE0 is at +0x804

Offline only. Nothing touched the hardware.

## Sources

- **This request:** the BS1/VP1 checks, `bs1-console.log` (per-shot `mRG`/`mPD`/`mPF` dumps), `j81_batch_bisect.sh`.
- **Request 94's context:** `j81_gfx_resize.py`, the builder, module h119.
- **The g5i payload:** `j81-f3a-binning-1/payloads/g5i.gfx`; its `vdm_hex` decoded here.
- **Orchard Mesa `7df85604e5`:**
  - `csbgen/rogue/ppp.xml` (STATE_HEADER bits, STATE_TERMINATE0/1);
  - `vdm.xml` (PPP_STATE0 word_count);
  - `pvr_arch_framebuffer.c` (the TERMINATE0 formula);
  - `pvr_arch_g5p_gfx.c` (the varying block).
- **Orchard docs:** `a10/RENDER.md` (the A10 terminate captures `02000000 00040001 00000000` at 64×64, `00bc003f` at 1536×2048).

## Tags

**code**, **orchard**, **capture**, **inferred**.

## Short answers

### 1. The layout of TERMINATE0, and what +0x100 really is (t1)

**STATE_TERMINATE0 (ppp.xml):**
- clip_right bits 26:18;
- clip_top bits 17:9;
- clip_bottom bits 8:0.

All three are in 32-px tile units, inclusive. TERMINATE1 holds clip_left (31:23) and render_target (10:0).

**But VDM page +0x100 is not a terminate word** (code). The g5i VDM stream's first PPP_STATE, {`0x00000400` = word_count 4, `0x00231100`}, points at +0x100. That is the 4-dword VARYING block {header `0x001c0000`, VARYING0/1/2 = 0}, and `0x001c0000` = pres_varying_word0 | word1 | word2 (bits 18–20).

**The real terminate state is the last PPP_STATE,** {`0x00000300`, `0x00231800`}:
- +`0x800` header `0x02000000` (pres_terminate);
- +`0x804` TERMINATE0 = 0 (right 0, bottom 0: one tile);
- +`0x808` TERMINATE1 = 0.

**What the resize tool's `0x00040001` at +0x100 does:** it decodes as a header of pres_ispctl + pres_varying_word0. That announces 2 words in a block declared as 4, with ISPCTL read as 0: a malformed PPP state block.

**The signature in BS1 shot 4 and LD5** (capture):
- tile 0 stays empty;
- only the TSP RHW `7f000000` and one stray word land at pool+`0x1f000`;
- the TA stops while emitting the first primitive block.

**The exact desync mechanism inside the PPP is inferred.**

### 2. Is `0x00040001` Orchard's 64×64 value? (t2)

**Yes, as a TERMINATE0.** Mesa's ⌈w/32⌉−1 << 18 | ⌈h/32⌉−1 gives `0x00040001`, which is Apple's own A10 64×64 capture. The same formula gives `0x00000000` for 32×32, our +0x804 value.

**`0x001c0000` was never a TERMINATE0.** It is Mesa's static varying header.

**Correct TERMINATE0 values at +0x804:**

| Target | TERMINATE0 |
|---|---|
| 64×64 | `0x00040001` |
| 128×128 | `0x000c0003` |
| 160×160 | `0x00100004` |
| 256×256 | `0x001c0007` |
| 1536×2048 | `0x00bc003f` (= the A10 capture) |

**Every failing resized blob** (T256a/b, LD3, LD4, LD5, VP1, POOL1, BS1 shot 4) **carried one of these values at +0x100,** corrupting the varying header. **The LD1/LD2 shots completed** because they ran unresized words (request 95).

**Correction to request 91:** my roadmap named the PPP terminate word without an offset. The tool's +0x100 was a misidentification of the varying block.

### 3. Coupling (t3)

**The real TERMINATE0 couples only with its own block** (header `0x02000000`, TERMINATE1) and logically with the render area.

**The other size words are independent PPP_STATE blocks or TA-record words**, and the tool edits them correctly:
- REGION_CLIP at +0x174/+0x178;
- the viewport;
- W+0x3ac/0x3b0 (BS1 shots 2 and 3 pass).

**From the BS1 flag dumps** (inferred):
- region-flag bit 7 (last tile) follows the TE screen W+0x3b0: tile 5 is `0xf0` in shot 2;
- bit 6 (outside) follows REGION_CLIP: LD5 had bit 6 clear on tiles 0/1/4/5.

**What a TERMINATE0 that disagrees with the TE screen does is unknown.** The baseline's one-tile terminate on a 2×2 target passed.

### 4. Ranked tests (t4)

1. **Fix the tool:** keep +0x100 = `0x001c0000` and write +0x804 = (tx−1)<<18 | (ty−1). Rebuild and run g5i64LIN4.
   - Expected: the TA completes with tiles 0/1/4/5 non-empty.
   - If the 3D then stalls, the next problem is 3D-side.
2. **Baseline + only +0x804 = `0x00040001`.**
3. **Baseline + only REGION_CLIP 1/1.**
4. **The 32×32 g5i blob with +0x100 ← `0x00040001`:** a mechanism control, expected to hang.
5. **The size ladder** with the fixed tool.

**The other "plausible 64 values" written at +0x100 are meaningless:** each is just another malformed header.

## Not verified / unknown

- **How the PPP reacts inside** to a header whose word count disagrees with PPP_STATE word_count: a hang, a desync, or a garbage ISPCTL.
- **Whether the real TERMINATE0 must agree with the TE screen.**
- **The bit 6/7 attributions**, inferred from three dumps.
- **The stray word at pool+`0x1f00c`** (`0x1f3d14ba`/`0x4e3914ba`): unknown.

## Files

- `t1-terminate0-fields.tsv`
- `t2-formula-and-values.tsv`
- `t3-coupled-words.tsv`
- `t4-ranked-tests.tsv`

## Reviewer check (2026-12-03)

**Checked against the g5i payload's `vdm_hex`** (`research/j81-f3a-binning-1/payloads/g5i.gfx`):
- **The stream points at +0x100.** At page +0x10 the stream holds `{0x00000400, 0x00231100}`, a PPP_STATE entry pointing at page base `0x231000` + 0x100.
- **+0x100 is a state block, not TERMINATE0.** It holds `{0x001c0000, 0, 0, 0}`.
- **+0x800 holds the real TERMINATE0.** It holds `{0x02000000, 0, 0, 0}`, so TERMINATE0 = 0 at +0x804, the right value for one 32×32 tile.
- **The resize tool writes the wrong word.** `j81_gfx_resize.py` line 38 writes `(tx−1) << 18 | (ty−1)` to +0x100 for every size above 32.

So the finding stands at the word level.
