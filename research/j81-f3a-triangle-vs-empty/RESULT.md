# Research request 76 result: the triangle's TA output is a complete Rogue scene; the empty scene gets further because it never takes the per-primitive path

Offline only. Nothing touched the hardware. Nothing was downloaded or run, apart from local Python to check bit fields.

## Sources

- **The context:**
  - batch checks MT, LD and PP (`g1rg`, `g1rd`, `g1pd`, `g1pf`, `g1mt`, S record, `g2mr`, regs `0x1268`…`0x398`);
  - the research log;
  - `j81-gpu.c` (VM map, PT0B layout, zero-page flag);
  - `j81_f3a_build.py`.
- **Earlier results:**
  - `j81-f3a-macrotile-1` (t1, the array decode);
  - `j81-f3a-link-1` and `j81-f3a-3dpm-1` (pool trees, t1b, the 3D loader map);
  - `j81-f3a-g5-2` (our PPP words);
  - `j81-f3a-binning-1/payloads/g5i.gfx` (the input triangle).
- **Orchard Mesa `7df85604e5`:**
  - `csbgen/rogue/ipf.xml`: CONTROL_STREAM, PRIMITIVE_FORMAT/BASE, COMPRESSION_SIZE_WORD, ISP_COMPRESSION_WORD_0/1, INDEX_DATA, ISP_VERTEX_XY;
  - `ppp.xml`: ISPCTL/ISPA/ISPB, PDS state;
  - `cr.xml`: ISP_CTL, ISP_ZLSCTL, ISP_RGN, ISP_SCISSOR/DBIAS_BASE;
  - `pvr_arch_g5p.c` and `pvr_arch_g5p_gfx.c`: the A8 fragment words, the scissor/dbias pools, VARYINGBASE = HALT.
- **Orchard Linux `9d08503bd9`:** `t7000_fill_ta`, `t7000_fill_3d`, `s8003_rt_derive`.
- **Orchard docs:**
  - `a10/RENDER.md`: the A10 TA output, the 3D events `0x4110`, the VA 0 write;
  - `a9/FIRST-TRIANGLE.md`: the TPC fault, the VA 0 sink, clear before triangle.
- **Upstream `pvr_rogue_cr_defs.h`:**
  - `0x1268` = BIF_PM_CAT_BASE_VCE1, `0x1270` = TE1, `0x1280` = ALIST1;
  - `0x1038` = ISP_STATUS (EOR, ACTIVE, SPLIT_MAX);
  - `0x5040` = ISP_TPF_CHECKSUM;
  - the EVENT_STATUS bits.

## Tags

**code**, **fwdis**, **orchard**, **capture**, **inferred**. Apple binaries were used for nothing new here.

## Short answers

### 1. The triangle scene, decoded (t1)

**Every word we have decodes, and the ISP part rebuilds the input triangle exactly.**

**The chain:** tile 0's region header → TE VA 0 (tree TE1) → pool `0xc000` → primitive base VCE VA `0x24` (tree VCE1) → pool `0x1f024`.

**The control stream** `2c070000 00000009 c0000000`:
- PRIM, ISP state read, 3 state words, 1 primitive, mask FULL, base present;
- PRIMITIVE_BASE 9 → byte `0x24`;
- TERMINATE.

It is word for word Orchard's working A10 triangle (orchard).

**The primitive block** (pool `0x1f000`):

| Words | Content |
|---|---|
| w0 | `7f000000`, the same as A10's. Probably a mask of the 7 PDS words that follow (inferred). |
| w1 | 0 (unknown) |
| w2–w8 | PDS state: SHADERBASE `0x1000`, TEXUNICODEBASE `0x1040`, SIZEINFO1 `0x00800000`, VARYINGBASE `0x1490` (the HALT, as Orchard's A8 uses without varyings), TEXTUREDATABASE 0, UNIFORMDATABASE `0x1440`, SIZEINFO2 `0x00800000`. A10 has the same order (`1c0`, `c0`, `00800000`, `140`). |
| w9–w11 (= base) | ISPCTL `03c40000` (validid 0, upass 15, bpres; scissor and bias off), ISPA `003e0f00` (opaque, ALWAYS, no depth write), ISPB `0e000000` |
| w12 | COMPRESSION_SIZE: ISP table 0, TSP format 1 dword, TSP table 4 bytes, TSP vertex 0 |
| w13–w14 | per-byte-lane formats (x1 and y1 UNIQUE_2, the rest UNIQUE_1); vertex_total 2 (3 vertices) |
| w15 | INDEX_DATA `00424140`: indices 0, 1, 2, all edge flags set, front facing |
| w16–w19 | X lanes `00 08 18 10`, Y lanes the same, Z `0x3f000000` (0.5), selects `0x24` |

w16–w19 decode to (8,8), (24,8), (8,24) at z 0.5. That is g5i's (−0.5,−0.5), (0.5,−0.5), (−0.5,0.5) on 32×32 (capture, code, inferred).

**Nothing is missing that the ISP visibly needs:**
- the end-of-stream marker is there;
- the last-macrotile bit is there;
- the pointer to the primitive block is there;
- the count is 16 macrotiles of 16 tiles with ISP_RGN `0x14`.

**Open items:**
- **The TSP part (likely harmless).** w12 announces 1 format dword and a 4-byte table, but no RHW `3f800000` appears in words 20–63. Unknown whether it lives elsewhere or reads 0.0. It matters only for perspective-correct varyings, which we don't have (inferred).
- **Unknown fields:** region-header bits 4, 6 and 7. Bit 5 = empty (capture). Bit 7 is probably "last tile", because A10's last on-screen tile is also `0x90` (inferred).
- **Never dumped:** the ALIST leaf page `0x13f` and the pool beyond `0x1f024`.
- **One difference from Orchard's A8:** `0xfb0`/`0xfb8` = 0, where Orchard always passes zeroed tables. Scissor and bias are off, so this should not matter (inferred).

### 2. Why ZLS finishes only in the empty scene (t2)

**ZLS_FINISHED needs every tile to have left the ISP.** It latches even with ZLSCTL = 0. A10's working render also ends with it (`0x4110`), and Apple polls it after END_RENDER (fwdis). So in the empty scene the ISP reached the end of the render (inferred).

**Why it gets there:** with every tile marked empty, the ISP never touches TE1 or VCE1 (TE1 is 0 there). It reads no ISP state or vertices, runs no TPF fetch, and launches only the background task.

**What follows for the empty scene:** its stall is behind the ISP, in PDS/USC/PBE. END_MACROTILE and END_RENDER never come.

**With the triangle, raster unit 0 never finishes** (`0x1040` bit 0, batch PP). So the end of the render never reaches the ZLS.

**The steps only the triangle runs** (t2 steps 6–13):
- the control-stream fetch through TE1;
- the primitive-block fetch through VCE1;
- the ISP state check;
- vertex decompression and setup;
- rasterising a real tag;
- TPF (the TSP vertex fetch through VCE1);
- a second pixel task built from the block's PDS words, plus the HALT coefficient program.

The scissor/dbias lookup should not run (scenable and dbenable are 0).

**Two readings fit, and t3 rank 3 splits them** (inferred):
- **(A) A fetch never returns.** A PM-virtual read through the 3D-side catalogue never completes, with no fault.
- **(B) Back-pressure from the same pixel-side blocker.** The empty scene hits it after the ISP. The triangle hits it inside the ISP, because tile 0 needs a per-primitive TSP/PDS task before it can retire.

**What leans which way:**
- **For (B):** the triangle's pixel task uses the same kick and DMA programs as the background, and the background task's end never shows up as END_RENDER either.
- **For (A):** the TE1 and VCE1 read path is exercised only here.

### 3. Ranked tests (t3)

1. **Poll on the empty scene.** Put the batch PP poll `{0x8238204, 0}` + `{0x104000a, 1, 1}` on g2dbg. It should pass if ZLS_FINISHED means the ISP finished.
2. **Poll ISP_STATUS in both scenes.** Poll `0x1038` EOR: `{0x103800a, 1, 1}`.
3. **Make the triangle leave no tag.** g5iN: ISPA front `003e0f00` → `00300f00` (depth NEVER). The ISP still fetches and rasterises, but no triangle tag survives.
   - ZLS_FINISHED latches → reading (B);
   - it doesn't → reading (A).
   - Variant 3b: tag-write-disable.
4. **Host patches between TA and 3D, with an SLC flush and invalidate.**
   - Tile 0 flag `0x90` → `0xb0`: a control; expect empty-scene behaviour.
   - pool `0xc000` ← `c0000000`: tests the TE1 read on its own.
5. **Read-only dumps:**
   - the pool from `0x1f100` to `0x40000`, including the ALIST leaf `0x3f000`;
   - whether VA 0 is mapped (PC[0]);
   - the VHEAP table.
6. **Field change:** real zeroed scissor/dbias pages (W+`0x60`/`0x68`). Expect no change.

## Files

- `t1-tri-scene-decode.tsv`: every word, against its expected value, with a verdict.
- `t2-isp-steps.tsv`: the ISP/3D steps, whether each depends on primitive data, and the evidence.
- `t3-ranked-tests.tsv`.
