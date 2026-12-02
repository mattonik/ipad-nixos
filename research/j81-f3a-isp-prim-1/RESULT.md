# Request 81 result: the primitive block is complete (its TSP data sits at the block start); EOR says the fetches returned; the leading open step is the end of macrotile 0 (PM page return)

Offline only. Nothing touched the hardware, and nothing was downloaded or run.

## Sources

- **The context:**
  - the battery log (PP2, PP3, PX, PY);
  - the PY, PX and PP3 check files (`g1pf`, `g1pd`, the S record, regs);
  - module h107 and the builder.
- **Earlier results:**
  - my request 76 (`out81`);
  - request 80 (`out85`).
- **Orchard Mesa `7df85604e5`** (local copy): `ipf.xml`, `ppp.xml`, `cr.xml` (TE_PSG, ISP_CTL) and `pvr_arch_g5p_gfx.c` (A8 PPP words).
- **Orchard Linux:** `t7000_fill_ta`.
- **Orchard docs:** `a10/RENDER.md` (the A10 triangle TA output, 3D events) and `a9/FIRST-TRIANGLE.md`.
- **Upstream `pvr_rogue_cr_defs.h`:**
  - ISP_STATUS `0x1038` (EOR bit 0, ACTIVE bit 1, SPLIT_MAX bit 2);
  - ISP_RENDER `0xf08` (DISABLE_EOMT bit 5);
  - the BIF_PM_CAT_BASE names.

## Tags

**code**, **fwdis**, **orchard**, **capture**, **inferred**. No Apple binary was used.

## Short answers

### 1. The steps for one primitive (t1)

**The order:**
1. **The PM scene load.**
2. **The IPF:**
   - walks the macrotile array;
   - reads the region array;
   - decodes tile 0's header (`0x90`, TE VA 0);
   - reads the control stream through **TE1**;
   - reads the primitive block through **VCE1** from the base `0x24`: 3 state words, then the size/format words, index and vertex lanes.
3. **The ISP:**
   - state decode (validid, upass, ISPA/ISPB);
   - scissor/dbias only if enabled, and here neither is;
   - vertex decompression, edge setup, raster;
   - depth test and tag write.
4. **End of tile:** the TPF reads the TSP data and PDS words for the visible tags, then the pixel task.
5. **End of macrotile:** the macrotile's TE pages go back to the PM (END_MACROTILE bit 4, PM_3D_MEM_FREE bit 8).
6. **End of render:** ZLS_FINISHED, then the PBE's END_RENDER.

**The empty scene runs only the IPF walk, the background/end-of-tile tasks and the end of render.** It has no TE or ALIST pages.

**The region header carries no per-tile count we could find.** The list lengths come from the PRIM and TERMINATE words. The block length follows from the size and format words (inferred).

### 2. Our primitive block is complete (t2)

**The TSP data is there.** It is the two words *before* the PDS state, not a tail after the vertices (capture):
- PY's rhw-off shot dropped exactly those two words;
- it zeroed the compression size word (`00200800` → `0`);
- it moved PRIMITIVE_BASE from 9 to 7.

**What the two words hold:**
- `7f000000` = the RHW 1.0f with the sign bit dropped (`0x3f800000 << 1`), shared by all vertices;
- `0` = the TSP format word (all lanes UNIQUE_1).

A10's working triangle starts with the same two words. So the zero tail is simply the end of the block: our VDM/PPP/OUTPUT_SEL words did produce the TSP data. **This corrects my request 76:** I read `7f000000` as a PDS-word mask, which was wrong.

**The three format words:**
- **`00200800`:** ISP table 0 B; TSP 1 format dword + 4-byte table; 0 B per vertex.
- **`00090090`:** per-byte-lane formats. x1 and y1 have 2 unique values; the rest of x, y, z0 and z1 have one.
- **`00000200`:** 3 vertices, z2 and z3 one value each.

**No word count or end marker is stored.** The ISP can only derive the length from these words, and they are consistent.

**The decode reproduces g5i exactly:** (8,8), (24,8), (8,24), z 0.5. It matches A10's layout (identical control stream, same base 9, same preamble) and Orchard's A8 state words.

**Missing TSP data is ruled out** (PY R stalls without any).

### 3. ACTIVE + EOR

**The upstream meaning:** EOR = the ISP has received the end of the render from the IPF. ACTIVE = it is still busy.

**The IPF works in order.** So EOR means it walked past tile 0's stream and block to the last tile: **the TE1 and VCE1 fetches returned** (inferred). The ISP is waiting on its own work or downstream, not on a fetch response.

**Caveat:** PP3 read EOR with `0x628` = `0x202`. Under `0x402` only ACTIVE was re-read. t3 rank 1 confirms EOR.

**Empty scene vs triangle:**
- **Empty scene, under `0x202`:** ACTIVE with unit-0 bit 0 set and ZLS_FINISHED latched: finished and waiting for the pixel side. `0x402` fixed that side.
- **Triangle:** unit-0 bit 0 never sets and there is no ZLS_FINISHED, even with no tags (PY N). So the block sits in the ISP after its input, and not in the tag flush, TPF or pixel task.

**The one triangle-only step left is the end of macrotile 0** (inferred, unverified):
- it hands the TE pages back through ALIST1/MList;
- 3D-side `0x398` = 12 appears only with the triangle;
- END_MACROTILE never latches, though A10 sees it even when its PBE faults.

**The alternative:** a raster/setup hang on a well-formed primitive. Its state words equal Orchard's A8, so this is less likely.

### 4. Ranked experiments (t3), cheapest first

1. **Poll EOR under `0x402`:** `{0x8238204, 0}` + `{0x103800a, 1, 1}`. Pass → the fetch is not hung.
2. **Read-only at the stall:** `0x398`/`0x230` at 5 ms and at the stall, the ALIST leaf `pool+0x3f000`, `pool+0x5000`, the S record.
3. **Host patch: tile 0 flag `0x90` → `0xb0`,** with an SLC flush and invalidate.
   - Renders → the stall needs tile 0's work.
   - Stalls → the PM's 3D side (TE/ALIST pages) blocks.
4. **Host patch: `pool+0xc000` ← `c0000000`** (non-empty tile, no primitive). Separates TE1 from VCE1 and the processing.
5. **Block copy at VCE page 1:** `pool+0x1e000`, base `0x409`.
6. **DISABLE_EOMT:** `{0xf08204, 0x20}` after the kick. Tests the end-of-macrotile handshake.
7. **TE_PSG `0x22000`:** low prior.

**Not needed:** a host write of TSP words (the data is present).

## Unknown

- Whether EOR still reads set under `0x402`.
- The meaning of `0x398` and of the ALIST entries.
- Whether ISP_RENDER is read after the kick.
- Region-header bits 4 and 6.
- Which of the two TSP words is the table and which the format (sizes only).

## Files

- `t1-isp-steps-inputs.tsv`
- `t2-block-word-decode.tsv`
- `t3-ranked-experiments.tsv`
