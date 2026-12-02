# Request 85 result: a non-empty tile needs one step the empty tile never takes, the end of macrotile 0 with its page return; the free list itself looks right

Offline only. Nothing touched the hardware.

## Sources

- **The context:**
  - the research log (Batch PZ, PY, PX);
  - the PZ check (`g2pq`: pool+`0x3f000`, pool+`0x5000`; S record; regs; H0 completion), and the PY and MT checks;
  - module h108 (`f3_g1pm`, the h108 host patches, the poll/write header);
  - the builder.
- **Orchard Linux `9d08503bd9`:**
  - `s8003_pm_build` (A9);
  - `t7000_pm_build` and the A8 PM comments;
  - `s8003_pm_clean` and `s8003_pm_feedback`.
- **Orchard docs:**
  - `BRINGUP.md` §7–9 (A8 PM: 3D side `0x218`/`0x230`/`0x398`);
  - `a10/RENDER.md` (the free-list descriptor and `0x230` packing; the A10's faulted run with events `0x4110`);
  - `a9/HARD-PROBLEMS.md` J2, M8, J10;
  - `a9/FIRST-TRIANGLE.md`.
- **Orchard Mesa:** `cr.xml` (TE_PSG, ISP_ZLSCTL).
- **Upstream `pvr_rogue_cr_defs.h`:** ISP_RENDER, EVENT_STATUS, BIF_PM_CAT_BASE_*1.
- **My requests 76 and 81.**

## Tags

**code**, **fwdis**, **orchard**, **capture**, **inferred**. No Apple binary was used.

**Taken before the `0x628` = `0x402` fix:** batch MT/LD dumps (PM state only, unaffected), PP3, and the negatives in t3 rank 8.

## Short answers

### 1. What a non-empty tile adds (t1)

**In order, after the region header:**
1. **The control-stream read through TE1.**
   - It returned: EOR is set under `0x402` (PZ E, inferred).
   - H1 (TERMINATE-only stream) still stalls, so the primitive block, VCE1, raster and TSP are not needed.
2. **The same background and end-of-tile work as an empty tile.** It is proven by H0.
3. **ZLOAD/ZSTORE:** off (ZLSCTL `0`).
4. **The end of macrotile 0.**
   - The ISP signals EOMT (EVENT bit 4).
   - The PM walks the ALIST through ALIST1 (`0x1280`, tree A: leaf `pool+0x3f000` → pages `0x105`–`0x102`, data `pool+0x5000`).
   - It pushes macrotile 0's TE pages back on the 3D-side stack (`0x218`/`0x230`), which raises PM_3D_MEM_FREE (bit 8).
5. **The end of render:** unit 0 status (`0x1040` bit 0), ZLS_FINISHED, the MList free, END_RENDER.

**Step 4 is the first triangle-only step, and its event (END_MACROTILE) never appears** (capture). It is the leading suspect (inferred).

**What weighs against step 4:** H0 renders with the same TE/ALIST pages in place. So either the PM frees per macrotile only after a non-empty tile, or the blocker is something else in the non-empty path.

**Not involved:**
- **The TPC:** zero is the valid state (Orchard), and the 3D does not read it (inferred).
- **`0x230`/`0x398`:** they keep their values through a completed render (H0, PX), so they are not live drain counters.

### 2. PM inputs against Orchard (t2)

**Our set is Orchard's A9 form, word for word:**
- control `+0x10`/`+0x14`/`+0x1c`/`+0x20`/`+0x24`/`+0x34`/`+0x40`/`+0x54`/`+0x58`;
- 0x24-byte slices;
- 64 ascending 4 KiB PPNs;
- the S record at `+0x80`.

**The only A8 difference that touches pages is the page size:** `+0x34` = `0x4000`, where the A8 uses `0x1000`. The A8X has 4 KiB GPU pages, like the A8.

**The free list is not empty or wrong** (inferred, from the PTEs):
- **The empty scene** used pool pages `0x0d`–`0x1f`.
- **The triangle** used `0x00`–`0x1f`, then `0x3f`.
- That is exactly a firmware rebuild from the block list with block 1 listed first, popped from the top. 31 pages are left.

**S-record words:**
- **S+`0x00`** = 2, the ALIST entry count (pool+`0x5000` holds 2; inferred).
- **S+`0x08`** = 9, the MList count.
- **S+`0x98`** is **not** the ALIST1 source: `0x1280` comes from S+`0x90`. Its role is unknown.

**Register identity in both scenes:** 63 − (`0x230` >> 22) = MList count + `0x398` (3 + 0, 9 + 12). Its meaning is inferred only.

**Pool size:** 2 × 128 KiB, the same as Apple's fresh queue, and enough here.

### 3. DISABLE_EOMT

**What it should do:** upstream ISP_RENDER bit 5 disables the end-of-macrotile signal.

**Why D may have tested nothing:**
- the firmware's 3D loader writes `0xf08` = 0 itself;
- our write landed only after the kick;
- whether the ISP samples `0xf08` after the kick is unknown (t3 rank 5 reads it back).

**Does the `0x8` wait depend on EOMT/PM_3D_MEM_FREE?**
- The firmware waits only for PIXELBE_END_RENDER (fwdis).
- The hardware raises that after the ISP finishes the last tile (inferred).
- A10's faulted run shows END_MACROTILE, PM_3D_MEM_FREE and ZLS_FINISHED without END_RENDER (orchard), so on Apple's cores the page return completes before the PBE ends.
- Apple's wait list clears bit 4 after END_RENDER (fwdis), so EOMT is part of a normal render.

**Whether the ISP waits for the PM's free of every used macrotile is unknown.** It is the hypothesis t3 ranks 2–3 test.

### 4. Ranked experiments (t3)

1. **Dump the free list, PM control and block list** at TA end and at the stall. This settles "stack wrong vs right" and "did any return happen".
2. **Poll END_MACROTILE on H0:** flags `0x4000`|`0x2000`, header `0xffffffff`/`0x130`/`0x10`/`0x10`.
3. **The discriminator.** On H1 + uncached window, zero S+`0x90` so ALIST1 = 0.
   - render → the page return blocks;
   - PM fault → the return is attempted;
   - stall, no fault → the return never starts.
   - 3b: zero the ALIST entries instead.
4. **Zero S+`0x30` (TE1 = 0).** A PM fault proves the TE1 read happens.
5. **Read back `0xf08`** after the D write.
6. **Page size `+0x34` = `0x1000`.**
7. **4 blocks.**
8. **Re-fly the pre-`0x402` negatives:** flags `0x400`, `0x200`, `0x1000`, `0x80`/`0x800`.
9. **TE_PSG `0x22000`.**

## Not verified / unknown

- **Whether EOMT and the PM page return happen at all on this core.** END_MACROTILE was never seen latched in any shot, including the completed ones, because the post-wait list clears it.
- **What S+`0x00`, S+`0x18`/`0x38`/`0x98`, S+`0x50` and the ALIST entry fields mean.** The upper field of `0x230` and `0x398` are only the arithmetic identity above.
- **Whether the ISP samples ISP_RENDER after the kick.**
- **The free-list order after the firmware's rebuild.** It is inferred from which pages were used, never dumped (rank 1).
- **Whether the 3D side frees in 16 KiB units** (page size `0x4000`).

## Files

- `t1-nonempty-tile-steps.tsv`
- `t2-pm-inputs-vs-orchard.tsv`
- `t3-ranked-experiments.tsv`
