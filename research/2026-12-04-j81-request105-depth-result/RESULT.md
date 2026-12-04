# Request 105 result: three depth-tested triangles need one VDM count word, one ISPA word, a new vertex program and no depth buffer in memory

Offline only. Nothing touched the hardware. The private Apple decodes were not needed.

## Sources

- **Context:**
  - the stage C6/C7 results;
  - my request 103/104 RESULTs and `t5-edit-lists.tsv` (variant "2" is the base here);
  - `g5i.gfx`, decoded locally;
  - `gen_j81_clear_rpl.py`. I ran it on every new variant (`--tri --variant D* --edits t5-depth-edit-lists.tsv`). Every old-value assert passes, and the VDM and programs pages decode back as intended.
- **Earlier decodes:**
  - request 96 and request 101's `t5-vdm-page-addresses.tsv` (the stream, the MSB bytes, TERMINATE0 at +0x804);
  - requests 76/81 (the ISPA copy in the primitive block, pool+0x1f028);
  - request 91 (roadmap c1/c2, the ZLS words);
  - `j81-f3a-3dpm-1/t3-3d-loader-map.tsv` (W+0x80..0xa0 → 0xf48..0xf68, W+0x1d8 → 0xfd0, W+0x3a4 → 0xf80).
- **Our generators:**
  - `j81-f3a-binning-1/g5w.py` (the vertex encoders). My copy re-encodes g5i's vertex program byte for byte.
  - `j81-f3a-timelimit-1/j81_kernel_library.py`: forms32 passed on hardware, which proves full 32-bit imul and the literal shift right.
- **Orchard Linux `9d08503bd9`:** `s8003_fill_3d` (the zls[6] slots), `t7000_fill_3d`, `pvr_apple.h` `pvr_apple_g5p_frag_regs`, `pvr_apple_t8010.c` (the A10 is the only path that reads the main-stream zlsctl).
- **The series:** amended 0014, `t7001_fill_3d` (it zeroes W+0x108..0x157).
- **OrchardLinux/mesa `7df85604e5`** (local copy in the 2026-11-29 request contexts):
  - `csbgen/rogue/ppp.xml` (STATE_ISPA/ISPB/ISPCTL/PPP_CTRL, CMPMODE);
  - `vdm.xml` (INDEX_LIST0-4);
  - `pvr_arch_g5p_vertex.c` (`g5p_vertex_index_list`: the A8 form is count, instances − 1, first vertex).
- **OrchardLinux/mesa `main`**, read on github.com/raw.githubusercontent.com for files missing from the local copy:
  - `csbgen/rogue/cr.xml` (ISP_ZLSCTL, ISP_ZLOAD_BASE, ISP_ZLS_PIXELS, ISP_CTL, ZLS_FORMAT_TYPE);
  - `vulkan/pvr_g5p_ds.c` and `pvr_arch_g5p_ds.c` (`pvr_g5p_ds_isp`, `pvr_g5p_ds_zls`, `pvr_g5p_ds_zls_none`, the A8 admit rule).
- **OrchardLinux/gpu docs:**
  - `MEMORY.md` (the A8 ZLS word, tile rounding, rectangular planes);
  - `a10/MESA.md` (the ISP_AA mode 1 store lesson, 0xfd8 "without depth");
  - `a10/RENDER.md` (the viewport block, depth 0..1).

## Tags

- **code:** our code, payloads and generators; Mesa's and Orchard's source and XML.
- **capture:** our hardware results (stages C3–C7, forms32).
- **orchard:** Orchard's docs and the Apple captures they report.
- **inferred:** my reading, not proven.

## Short answers

### 1. Several draws in the VDM stream (t1)

**The stream today** (code, capture):
- VDM_STATE0/3/4/5 at +0x000..+0x00c;
- the VARYING PPP_STATE at +0x010;
- VDM_STATE0/2 at +0x018;
- eight more PPP_STATE pairs at +0x020..+0x05c;
- one INDEX_LIST at +0x060: `6e000600`, count `3`, instances − 1 = `0`, first vertex `0`;
- the terminate PPP_STATE `{00000301, 00231800}` at +0x070;
- STREAM_TERMINATE `c0000000` at +0x078.

**Recommended: one list of 3N indices.** Change only +0x064, 3 → 6 (two triangles) or 9 (three).
- The auto indices run 0..3N−1 in order, and the triangles are drawn in index order.
- The vertex program tells the triangles apart (question 2).
- No PPP or VDM state is needed per draw: PPP state is sticky, and the only depth word lives in the existing ISP block.

**Alternative B: one INDEX_LIST block per draw** (variants D1m/D2m).
- The block is `{6e000600, 3, 0, first vertex}`. Mesa's A8 path writes INDEX_LIST4 = the first vertex for non-indexed draws ("else the first vertex", from AGXMetalA8) (orchard).
- The terminate PPP_STATE and STREAM_TERMINATE then move 16 bytes, to +0x080..+0x088.
- A second INDEX_LIST and a nonzero INDEX_LIST4 have never flown on J81.

**Per-draw PPP or VDM state** (a uniform block for a flat colour, an ISP block, VDM_STATE2 for another vertex program) uses forms that fly today, but only at the start of the stream. None of it is needed here.

**The address-MSB rule:**
- Every PPP_STATE0 whose block is in the VDM page needs bits 7:0 = `01`.
- The generator ORs 1 only into the ten original offsets (+0x10, 0x20, 0x28, 0x30, 0x38, 0x40, 0x48, 0x50, 0x58, 0x70), after asserting their g5i values.
- So a new PPP_STATE0 (B's +0x080) carries the `01` itself.
- An edit at one of the ten offsets must name the post-OR old value (+0x070 old `00000301`).
- PPP_STATE1, VDM_STATE2/3 and the PDS words carry no MSB.
- INDEX_LIST0 bits 7:0 count only with index_addr_present.

### 2. Per-triangle position, z and colour from the vertex index (t2)

**Index arithmetic in one new vertex program, proven forms only.** It is simpler than per-draw uniforms. The vertex PDS has no DOUTD, and no vertex-side uniform path has ever flown.

**The program** goes at programs page +0x800; the vertex PDS data +0x400 changes `00001500` → `00001800`. It does this:
1. The g5i marker store, with its own r3 = 1 (marker 0x600d7e50 + i at 0x1_00203fc0 + 4i).
2. k = (i · 11) >> 5, which is i div 3 for i < 15, and j = i + (−3)·k.
3. jx = j & 1, jy = j >> 1, b0 = k & 1, b1 = k >> 1.
4. Each output's float bits are built as Z(k) + jx·X(k) + jy·Y(k), where each F(k) = F0 + b0·(F1 − F0) + b1·(F2 − F0). Every term is mov_imm, imul (once or twice) and iadd, all mod 2³², so any 3×3 table of bit patterns comes out exactly.
5. The outputs are x r2, y r4, z r1, w = A = 1.0 r7, ch0 r5, ch1 r3, ch2 = 0.5 r6. They stay inside r0..r7; the last colour's products are formed in place in b0 and b1, and r0 is never written.
6. Eight temp-form vouts (slots 0–7), END.

**Size:** 54 instructions (0x282 bytes) for D0–D2, 61 (0x2c2 bytes) for D3.

**Every instruction form has flown:**
- mov_imm, iadd, imul, and, shr and shl: the g5i vertex program, and forms32 with 32-bit products;
- the marker store;
- vout slots 0–7: g5i and variant 2.

The program itself is new. I emulated it for every index, and its output matches the t2 values (code).

**D2 differs from D1 only in 19 immediate words** (the triangle tables are swapped).

### 3. Depth (t3)

**(a) One word: VDM page +0x158 ISPA front `003e0f00` → `00120f00`.**
- `003e0f00` is TRIANGLE, OPAQUE, dwritedisable 1, dfbztestenable 1, ALWAYS, width 15.
- `00120f00` is LESS (dcmpmode bits 19:17 = 1) with dwritedisable bit 21 = 0. dfbztestenable bit 20 stays on, as Mesa's `pvr_g5p_ds_isp` always sets it.

**Correction to request 91:** its `00320f00` is LESS **with writes disabled**, so draw order would win. I keep it only as the control D1n (code, orchard).

**These stay:** FB `0e000000` (stencil ALWAYS), BA `00100f00` (unused while ISPCTL two_sided = 0; g5i renders with BA = NEVER) and ISPCTL `03c40000`.

**(b) No ZLS BO: the depth stays on chip.**
- With ZLSCTL 0, the background object writes ISP_BGOBJDEPTH `3f800000` (W+0x3a4 → 0xf80) into each tile at tile start. The depth is dropped at end of tile.
- **This is exactly Mesa's `pvr_g5p_ds_zls_none`:** ZLSCTL, bases and ZLS_PIXELS 0, bgobj_depth 1.0f, bgobj_vals enablebgtag | mask. That is our record today.
- **Mesa's depth clear is always the background object, never a load** (orchard code).

**If a store is ever wanted** (optional diagnostic D1z):
- **Format and layout:** D32F (F32Z = 0), twiddled over a plane whose sides are padded to a power of two; 4 KiB at 32×32, 16 MiB at full size, no stride.
- **ZLSCTL:** `000a2004` at 32×32, `00000001_f80a21fc` full.
- **Where it goes:** only through the **G5P ext zls[0..4]** (→ W+0x80..0xa0 → 0xf48..0xf68). The main-stream zlsctl, zload_store, zls_stride and sls_stride are ignored on the A8X path. Ext zls[5] is zeroed by `t7001_fill_3d`; the A8X takes 0xfd0 from W+0x1d8.
- **Not proven on J81, risky:** Orchard's A10 D32F twiddled stores hung or wrote almost nothing with ISP_AA 0.

**(c) The viewport needs no change.** +0x18c a2 = 0.0 and +0x190 m2 = 1.0, so window z = NDC z in 0..1. PPP_CTRL clip_mode FRONT_REAR keeps 0 ≤ z ≤ w; every z used is 0.25–0.8125. The ISP takes z from vertex slot 2; no PDS or USC word carries it.

### 4. Memory, placement and TA words (t4)

**No new BO, no PM or protected heap, no kernel change.**

**The TA carries no depth state.** The region headers, TE_MTILE words and 0xf18 are tile geometry. The TA copies ISPA into each primitive block: after the TA, pool+0x1f028 should read `00120f00` (code, capture).

**The end-of-tile program stays colour-only, and that is correct.** zstoreen and forcezstore are 0, so the tile depth is discarded. The ZLS stage still runs as today (ZLS_FINISHED, the wait's 0x4000 loop).

**Placement:**
- the vertex program at programs page +0x800..+0xac1;
- 6 or 9 markers in the existing marker BO.

### 5. Pixel side

**Nothing changes** (code, capture):
- the variant-2 pixel USC;
- usc_pixel_output_ctrl;
- EVENT_PIXEL_PDS_INFO `0x402` (the kernel doubles `0x202`);
- ISP_CTL `0x0023000f`;
- 0xfd8 = 4. Orchard's A10 note ties 0xfd8 to ZLS only with a depth attachment, and we have none.

OPAQUE with a depth test lets the ISP resolve visibility before shading, so hidden pixels are not even shaded (inferred).

### 6. Edit lists, expected pictures, failures (t5, t6)

**The variants.** Each row set in t5 is complete against g5i: variant 2's 52 rows plus the new rows. The same lists apply to the full gfx; the generator asserts every old value.

| Variant | What it is | Rows |
|---|---|---|
| **D0** | two triangles, depth off (ISPA unchanged) | +0x064 = 6, +0x400, the program |
| **D1** | D0 + ISPA `00120f00`; A near (z 0.25), drawn first; B far (z 0.75), drawn second | as D0 + ISPA |
| **D2** | D1 with the draw order reversed | 19 immediate words differ from D1 |
| **D1n** | the control: ISPA `00320f00` | as D1 |
| **D3** | three triangles, count 9 | as D1, count 9 |
| **D1m / D2m** | D1 as two INDEX_LISTs (alternative B), and the same with the two draws swapped | +0x06c..+0x088 |

**The D0–D2 triangles:**
- A: corners (6,6), (22,6), (6,22) in 32×32 pixels;
- B: corners (10,10), (26,10), (10,26).

**The D3 triangles** share one footprint, corners (6,6), (26,6), (6,26):
- A rises in x (z 0.25 → 0.75);
- B rises in y (z 0.25 → 0.8125);
- C is flat at 0.375.

Each one is in front somewhere, which no draw order can produce.

**Colours** (memory word):
- A `ff8040ff`;
- B `ff80ff40`;
- C `ff808080`;
- background `ff0000ff`.

**Expected results** (exact raster model; the hypotenuse fill rule is taken from g5i's 120-pixel count):

| Variant | Depth works | Draw order wins |
|---|---|---|
| **D1 = D2** (32×32) | A 120, B 92, background 812; (13,13) = A, (7,7) = A, (20,12) = B, (15,15) = B, (2,2) = background | (13,13) = B, A 92, B 120 |
| **D1 = D2** (1536×2048) | A 393216, B 294912 | - |
| **D3** (32×32) | A 75, B 60, C 55, background 834; (8,16) = A, (16,8) = B, (13,13) = C | all 190 = C |
| **D3** (full) | A ≈ 234666, B ≈ 208368, C ≈ 171366 | - |

**Failure signatures** (t6):
- **D1 = D0's picture:** draw order wins. Check pool+0x1f028, then BA, then LEQUAL.
- **D1 and D2 both B on top:** depth works but is inverted.
- **All background:** every depth test fails. Check 0xf80 and the viewport.
- **No markers, or a stall:** the program or the +0x400 word.
- **D1m showing only A with markers 0..2:** INDEX_LIST4 is ignored; stay with one list.

**Run order:**
1. D0, which proves multi-triangle geometry without depth;
2. D1, then D1n;
3. D2;
4. D3;
5. D1/D3 on the full panel;
6. D1m/D2m, only to settle question 1's alternative;
7. D1z, never needed for the goal.

## Not verified / unknown

- **Nothing new has flown on J81:**
  - ISPA LESS with depth write;
  - the on-chip depth test itself;
  - an index count above 3;
  - the new vertex program as a whole;
  - DOUTU target 0x1800;
  - a second INDEX_LIST and nonzero INDEX_LIST4.
- That ISPCTL two_sided = 0 really makes BA unused. g5i suggests it does.
- Whether the A8X's hardware fill rule matches g5i's at other edges. The counts assume the same rule; the probe points avoid edges.
- The D3 full-panel counts within about 0.2%, since pixels within 1e-5 in depth can flip.
- **Any ZLS store on the A8X** (D1z): the format, Morton bit order, whether the extents need power-of-two rounding, and whether ISP_AA must change. Mesa `main`'s `pvr_g5p_ds_pot_extents` defaults to false, which conflicts with Orchard's MEMORY.md note.
- **The full gfx:** that the 1536×2048 resized gfx keeps g5i's words at +0x064, +0x158, prog +0x400 and +0x800..+0xbff. The generator asserts them.

## Files

- `t1-multi-draw-vdm.tsv`: the stream words and the multi-draw options, with the MSB rule.
- `t2-per-triangle-params.tsv`: the vertex program listings (D1, D2, D3) with bytes, and the emulated outputs per index.
- `t3-depth-state-and-zls.tsv`: the ISP words, the viewport, the on-chip depth path, the ZLS fields and the D32F BO rules.
- `t4-placement-and-records.tsv`: the BOs, VAs, record words and command fields, with what changes (nothing outside the pages).
- `t5-depth-edit-lists.tsv`: variant / page / offset / old / new / proven? / purpose for D0, D1, D2, D1n, D3, D1m, D2m (1539 rows).
- `t6-expected-and-failures.tsv`: counts and probe words at 32×32 and full panel, for depth and for draw order, the markers, and the failure signatures.

## Reviewer note (2026-12-04)

**This result corrects request 91's depth value.** Request 91's roadmap gave ISPA `0x00320f00` for "depth LESS". By Mesa's field layout, that is LESS with depth writes off. The working value is `0x00120f00`; `0x00320f00` stays only as the control D1n. Use this result's value.
