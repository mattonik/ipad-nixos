# Request 94 result: the region headers, TPC and macrotile array are TA outputs, not prebuilt; every failing TA shot ran the 4-slice PM pool, and the "passing" ladder shots did not bin a resized scene

Offline only. Nothing touched the hardware.

## Sources

- **The context:**
  - the research log (T256, LD1–LD5, blob diffs);
  - the LD1, LD2 and LD4 check files (`g1pb`, `g1rg`, `g1rd`, `g1pd`, `g1pf`, `g2r`, `g2ctx`, event ring); LD3 is empty; the LD5 note;
  - request 59's result (PM `+0x20`/`+0x24` are host words, not a TA counter).
- **Source:** module h119 (`f3_g1pm`, the F3_RGN/F3_TPC handling, flag bits 27/28); `j81_gfx_resize.py`; the builder.
- **Orchard Linux:** `s8003_rt_derive`, `s8003_pm_build`, `t7000_fill_ta`.
- **Orchard Mesa:** `pvr_arch_framebuffer.c` (TERMINATE0), `pvr_arch_g5p_gfx.c` (REGION_CLIP), `ppp.xml`, `cr.xml`.
- **Orchard docs:** `MEMORY.md` (region headers and TPC sizes from the kext); `a10/MESA.md` (0xfd8 as ISP_ZLS_PIXELS on the A10).
- **My earlier results:** requests 70, 76, 81 and 85 (region flags, PM trees, free-list rebuild).

## Tags

**code**, **orchard**, **capture**, **inferred**. No Apple binary was used.

## Short answers

### 1. What a real driver puts there (t1)

**The host only provides zeroed buffers and size-derived words; the TA fills the structures itself** (orchard, capture).
- **Region headers:** 5·X·Y B. The TE writes all of them.
- **TPC:** 8·P² B. The TE uses it and invalidates it on terminate.
- **Macrotile array, MList, VHEAP:** written by the PM.

**Config words from W×H only:** TE screen, TE_MTILE, `0xc20`, ISP_RGN, `0xf18`, REGION_CLIP and TERMINATE. **Nothing depends on the geometry's bounding box** in Orchard's A8/A9 code or in the kext's formulas Orchard quotes.

**Worked examples** (up to 512 px the grid is 4×4 macrotiles of 4×4 tiles; full values in t1):
- **64×64, 32×32 triangle:** 1280 B / 2 KiB / `0x14` / `0x00040004`. Tiling `0x003f003f`/`0x1001`, TERMINATE0 `0x00040001`, clip 1/1. The expected TA output: tile 0 non-empty, tiles 1/4/5 on-screen empty, tile 5 last, the rest `0x60`/`0x70`.
- **128×128, 64×64 triangle:** the same sizes. Tiling `0x007f007f`/`0x3003`, TERMINATE0 `0x000c0003`, clip 3/3. The expected output: tiles 0/1/4/5 non-empty, the rest of macrotile 0 on-screen empty, tile 15 last.

### 2. Our fixed pieces (t2)

**We prebuild none of the three structures:**
- **F3_RGN and F3_TPC** are zeroed once at module load and never cleared between shots. The TE rewrites every header, and the TPC reads 0 after every TA.
- **The aux pages and the pool** are zeroed in every `g1pm`.
- **ISP_RGN, `0xf18`, TE_MTILE, `0xc20`, the region and TPC sizes** are correct by Orchard's formula up to 512 px.
- **The resize tool's words** follow Orchard/Mesa.

**So the "prebuilt layout" hypothesis has nothing to act on.**

**Two things the dumps show instead:**
- **The PM pool is the confounder.** Every `g2fr-ta-not-done` shot ran the 4-slice PM pool (blob flag bit 28): T256b, LD4 (`PM+0x20` = `0x80`, `+0x10` = `c014c0ec`) and LD5 (flags `0x10000000`). Every completing shot ran 2 slices (`0x40`, `c014c0a4`). `PM+0x20` is the host's slice count, not "TA ran".
- **The "passing" ladder shots did not bin a resized scene.** LD1 64/256 and LD2 160 show the 32×32 fingerprint: vertex lanes `10180800` = 8/24 px, and only tile 0 on screen. LD1 128 shows an empty one-tile screen. Only LD4 shows the resized words taking effect: a 4×4-tile on-screen macrotile, all empty, and no PM page at all.

**Inference:** the blobs that ran were not the ones the diffs describe, or some words did not reach the record.

**The 3D also failed for every target above 32 px:** the target stays sentinel, the 3D parks at `0x201`, or a type-4 lockup is posted.

### 3. A TA-side requirement for part-covering geometry (t3)

**None is known.** No bounding-box or tile-range field exists in the TA/PPP words, and Apple's derivation (via Orchard) uses only the render size.

**The best-supported explanation for `g2fr-ta-not-done` is a PM that never allocates** (inferred):
- in LD4 the pool shows not even the VCE tree that every empty scene allocates;
- the TE still wrote the region headers of an empty 4×4-tile screen;
- the one constant across the failing shots is the 4-slice pool.

**Open:** T256a failed with 2 slices; its cause is unknown, and no dump exists.

### 4. Ranked experiments (t4)

**The cheapest decisive test:** the LD5 blob (64×64, viewport 16) rebuilt with flag bit 28 cleared (2 slices).
- **The TA completes:** the 4-slice pool is the cause.
- **It still fails:** the partial cover is the cause.

**Then:**
- the 32×32 g5i blob with bit 28 set (should fail);
- a read-only dump of the live TA/PPP/3D words in every shot;
- the 64×64 viewport 16/24/32 ladder on 2 slices;
- the 3D-side size words (0xfd8 = `(w−1) | (h−1) << 15` as the second try).

## Not verified / unknown

- **Why a 4-slice PM set would stop the PM.** It is built like Orchard's for 4 blocks; the firmware's rebuild of it was never dumped.
- **Why T256a failed with 2 slices.**
- **Which blob words LD1/LD2 actually ran with.** The dumps and the log's diffs disagree.
- **Bit 4 and the last-tile bit** in the expected multi-tile region headers (inferred from A10).
- **Why the 3D does not finish** for 64–256 targets even with the 32×32 TA output (PBE words, scale words or 0xfd8).

## Files

- `t1-real-driver-structures.tsv`
- `t2-our-fixed-pieces.tsv`
- `t3-ta-requirements.tsv`
- `t4-ranked-experiments.tsv`

## Reviewer note (2026-12-02)

**The pool-size reading conflicts with the log, and needs one check before it is trusted.**
- **What the log says:** the blob-flag diff after LD4 reads "64 → 128vp64: flags 0x10000000 → 0x18000000". Module h119 (`j81-gpu.c:2544`) makes bit 28 (`0x10000000`) the 4-slice pool. So by the log, the 64×64 blob that completed already had 4 slices.
- **What the dump says:** that run's g1pb line reads PM+0x20 = 0x40 (2 slices).
- **So one of the two is wrong.** Either the logged flags or the blob that actually ran differs. This matches this result's own note that the LD1/LD2 dumps show the 32×32 fingerprint.
- **Before ranking anything else, confirm the flags word each shot really ran with.** Use the blob header and F3_FLAGS at the stall.
- **The decisive test still holds:** LD5 rebuilt with bit 28 cleared. Its outcome reads the same way whichever record is right.
