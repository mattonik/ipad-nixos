# Request 80 result: the triangle's per-primitive PDS words and programs are the ones that just rendered the clear; what is left is triangle-only hardware work

Offline only. Nothing touched the hardware.

## Sources

- **Context:**
  - the battery log (sections "Batch PP3" and "Batch PX");
  - the PX and PP3 check files (`g1pf`, `g1pd`, `g2r`);
  - module h107 (`j81-gpu.c`) and `j81_f3a_build.py`.
- **Our payload:** `j81-f3a-binning-1/payloads/g5i.gfx`. Its programs page and VDM/PPP page are decoded word by word here.
- **Earlier results:**
  - request 76 (`out81`: the scene and primitive-block decode);
  - request 74 (`out79`);
  - my request 75 (`out80`).
- **OrchardLinux/mesa `7df85604e5`:**
  - `pvr_arch_g5p_gfx.c`: the fragment launch, loader, VARYINGBASE, PPP emission, OUTPUT_SEL, ISP words;
  - `pvr_arch_g5p.c`: the A8/A9 end of tile and background;
  - `g5p_mrt_programs.h` and `g5p_usc.c`;
  - csbgen `ppp.xml`, `ipf.xml` and `cr.xml`.
- **Orchard docs:**
  - `a9/FIRST-TRIANGLE.md` (step 10);
  - `a10/RENDER.md` (the A10 triangle's PPP state and programs);
  - `SHADERS.md`.

## Tags

- **code:** our code and payloads, Mesa's source and XML.
- **capture:** our hardware logs.
- **orchard:** Orchard's driver and docs.
- **inferred:** my reading, not proven.

No Apple binary was used.

## First, a correction to request 75

**I was wrong about `0x628`.** In request 75 I wrote that `0x202` was exactly right for our programs and that `0x402` would be a harmless over-allocation. Batch PX shows the reverse on J81 (capture):
- `0x402` renders;
- `0x202` and `0x204` stall exactly like `0x628` = 0 (`g2d`).

**What this implies (inferred):**
- **This core counts EVENT_PIXEL_PDS_INFO's USC shared-register size at twice the unit Rogue's XML documents.** For our 4 dwords, a bit-9 value of 1 is effectively zero: the end-of-tile task gets no common store and never stores the tile.
- **Equivalent readings** (PX cannot tell them apart):
  - the field effectively starts at bit 10 in 16-dword units;
  - or the unit at bit 9 is 8 dwords with a 16-dword granule.
- **The rule to use is Apple's A9 one:** `2 × ceil(dwords / 16) << 9` (Mesa's non-A8 `g5p_mrt_eot_info`, A10 capture `0x402`). Here the A8X behaves like the A9, not like the A8 iPod (`0x202`).
- **It does not generalise to the other size fields.** PDS_BGRND3 = `0x0080000000800000` (usc_sharedsize 1) worked undoubled in the same PX shot. The background read its colour correctly from the common store.
- **`const_size` is also counted as documented:** `0x402` keeps 2.

## Short answers

### 1. What the triangle needs beyond the clear (t1)

**The per-primitive pixel task is already the clear's task** (code, capture). It reuses the same proven pieces:
- **SHADERBASE `0x1000`:** the same fragment kick as PDS_BGRND0 (DOUTU to USC `0x1200`, code at `+0x20`).
- **TEXUNICODEBASE `0x1040`:** the same uniform DMA program.
- **SIZEINFO1 / SIZEINFO2 = `0x00800000` / `0x00800000`:** exactly the two halves of PDS_BGRND3, which PX proved. ppp.xml gives SIZEINFO1 = BGRND3 bits 0–31 and SIZEINFO2 = bits 32–63, field for field.
- **VARYINGBASE `0x1490`:** the device HALT with pds_varyingsize 0, so no coefficient program runs. Mesa's A8 path does the same.

**The rest of the triangle's state also checks out:**
- **UNIFORMDATABASE `0x1440`:** `{0x3_00001460, 0x90000004}`, which DMAs (0, 1, 0, 1) and should give `0xff00ff00`. It is the only per-primitive byte range the clear never ran, and it decodes right.
- **PPP state:** OUTPUT_SEL `0x04010000`, ISP words, WCLAMP, PPP_CTRL `0x6a0`, ISPDBSC and STREAM_OUT `1/0x11/halt` are Mesa's A8 forms (A10 equals them where it has them).
- **TSP data:** the compression size word says 1 format dword plus one 4-byte value (the RHW), no per-vertex bytes. That data sits after word 20, which **no dump has read**; request 76's "w20..w63 zero" came from a scan that stopped at `0x1f024`.

**So the doubling question:** the SIZEINFO fields need no doubling as far as the evidence goes (BGRND3 works undoubled), but it is untested (t3 rank 1).

**What is left is triangle-only hardware work** (inferred):
- the ISP rasterising a real primitive through VCE1;
- the tag flush to the TSP, with the TPF fetch of the TSP data;
- launching a per-primitive pixel task.

**PP3's readings predate the fix:** its `ISP_STATUS` = ACTIVE + EOR and unit-0 bit 0 were read with `0x628` = `0x202`. For the `0x402` triangle they are **unmeasured**.

### 2. Is the missing piece the fragment program? What Orchard writes (t2)

**Mesa's A8 flat-colour triangle** (code):
- **Fragment launch:** data `{DOUTU(fs USC, temps)}`, code at `+0x20` (one DOUT END).
- **Uniform loader:** with uploads, DOUTDs + HALT; otherwise TEXUNICODEBASE = the HALT.
- **SIZEINFO1:** pds_uniformsize ⌈4·dmas/4⌉ (1 without uploads).
- **SIZEINFO2:** usc_sharedsize ⌈common/16⌉, and only with uploads.
- **VARYINGBASE:** the HALT code.
- **OUTPUT_SEL:** vtxsize = VS outputs, rhw.
- **ISPCTL:** upass 15, bpres.
- **ISPA:** OPAQUE, ALWAYS, dwritedisable; ISPB scmp ALWAYS; BA `0x00100f00`.
- **PPP_CTRL:** `0x6a0`. **STREAM_OUT1:** `0x11`.
- **Per render:**
  - zeroed scissor/dbias pools;
  - BGRND3 `0x0080000000800000`;
  - EOT 4-dword A8 block, INFO `0x202` (the iPod value).

**The A9 differs in:**
- the extended PDS DOUT layout;
- the 7-dword PBE block;
- INFO `0x402`;
- PPP_CTRL `0x4a0`.

**The A10's constant-colour triangle:** SIZEINFO1/2 `0x00800000` both, TEXUNICODEBASE and VARYINGBASE both HALT, and a fragment USC of two move-immediates, emitpix and END (orchard).

**g5i differs from Mesa's A8 in three places:**
- **The fragment USC.** Ours is Apple's A8 background program (common-store converts, then emitpix) fed by a uniform DMA, not a Mesa-compiled program. It is a valid flat-colour fragment: it is exactly what ran in PX.
- **The scissor/dbias tables:** zero-page VA 0, not pools (inferred harmless: scenable = dbenable = 0).
- **INFO:** `0x402`, the J81 rule.

**So the fragment program is not the missing piece, as far as decoding can show** (inferred). The programs at `0x1000`/`0x1040`/`0x1440`/`0x1490` are present and valid.

### 3. Ranked experiments (t3)

All of these run on g5iF (`0x628` = `0x402`).

1. **SIZEINFO2 doubled:** VDM page `+0x120` = `0x01000000`, then also SIZEINFO1 `+0x11c` = `0x00800001`. This is the cheapest change that could complete the task. Low prior.
2. **Depth NEVER, so no triangle tags:** ISPA `+0x158` = `0x00300f00`, or tagwritedisable at ISPCTL `0x03e40000`.
   - it completes (all red): the blocker is tag flush → TSP/TPF → primitive task;
   - it still stalls: the blocker is ISP primitive processing.
3. **UNIFORMDATABASE** `+0x134` = `0x1060`, which makes the primitive task byte-identical to the background.
4. **OUTPUT_SEL rhw off** (`0x04000000`), which takes the TPF fetch out.
5. **A poll ladder under `0x402`:** CLK_STATUS TSP/PDS/USC bits, then `0x1038` and `0x1040`.
6. **A dump of the TSP data:** `pool+0x1f040..0x1f0ff`, plus the ALIST leaf.
7. **Re-fly the old triangle negatives with `0x402`:** Apple ISP_CTL `0x0003700f`, then an odd PIPE_NUM `0x0023100f`; Apple's pixel words; real scissor/dbias pages. Every triangle test before PX ran with a broken end-of-tile size.
8. **A programs-page integrity dump.**

## Unknown

- Which `0x402` reading (bit-10 field or 8-dword unit) is the true one.
- Where the TA put the TSP data (RHW), and whether its format word `0` is valid.
- Whether Mesa's A8 compiler would emit immediates or an upload for a constant colour (it does not change the verdict).

## Files

- `t1-primitive-block-decode.tsv`
- `t2-fragment-programs.tsv`
- `t3-ranked-experiments.tsv`
