# Request 87 result: the non-empty tile stalls between "TE1 stream read issued" and "tile retired"; the TE1 read is real (Z3), the flags match A10's working last tile, and the next tests are unit-idle polls and EOR on the faulting read

Offline only. Nothing touched the hardware.

## Sources

- **The context:**
  - the research log (PX, PY, PZ, PA);
  - the PA and PZ checks (the PM-set dumps, f3x1a/f3x1c fault words, g2ctx);
  - my request 85 result;
  - module h111 (`f3_g1pm`, the finalize op 0x26 arguments, the poll/write header, the host patches).
- **The firmware decode** (private; offsets only):
  - the PM free-list loads at core memory `0x800095a4` (TA side: RGX `0x210`/`0x220`/`0x390`, strobe `0x208`) and `0x80009688` (3D side: `0x218` from control `+0x14`/`+0x18`, `0x230` = `+0x24 << 22 | +0x20`, `0x398` = `+0x38 | +0x3c`, strobe `0x200`);
  - the side-to-side copies at `0x80009768` and `0x8000986c`.
- **Orchard Linux:** `s8003_pm_build`, `t7000_pm_build`, `s8003_rt_derive`.
- **Orchard docs:** `BRINGUP.md` §8 and `a10/RENDER.md` (the A10 triangle's region headers).
- **Upstream `pvr_rogue_cr_defs.h`:**
  - TEXAS_BIF_FAULT_BANK0_MMU_STATUS/REQ_STATUS, BIF_MMU_STATUS, BIF_STATUS_MMU;
  - JONES_IDLE `0x8328`;
  - SLC_STATUS0/1;
  - the BIF_PM_CAT_BASE register order.

## Tags

**code**, **fwdis**, **orchard**, **capture**, **inferred**.

**Taken before the `0x628` = `0x402` fix:** PP3's ISP_STATUS reads, and the old negatives in t3 rank 10. All PA, PZ and PY readings are post-fix.

## Short answers

### 1. The steps after the TE1 read, and the PM control words (t1, t2)

**For H1** (non-empty, TERMINATE-only stream):
1. The region walk (as for empty tiles).
2. The stream read through TE1.
3. The parse of `c0000000`.
4. The ISP tile init with the background object.
5. The end-of-tile pixel tasks (proven by H0/PX).
6. A tile-retire step for a tile that owns TE pages (unknown).
7. END_MACROTILE and the PM's ALIST walk/free.
8. The end of render.

**Where the stall must be:** step 7 is never reached. PA shows no ALIST read (ALIST1 = 0, no fault) and no change in the PM set, and EOMT latches only on the empty path. So the stall is in steps 2–6: the read's response, the parse, or the tile-retire handshake.

**PM control word `+0`:** 0 → 1 only across a completed render. It is most likely written by the firmware's finalize op, whose arguments include the PM control address (code, inferred). It is a consequence of completion, so it cannot show whether the PM hardware got an end-of-tile message.

**The other control words:**

| Word | Value | Reading |
|---|---|---|
| `+0x08` / `+0x0c` | 1 / 1 | firmware-written at the TA. A8 has the PM id at `+0x08`; ours are unknown. |
| `+0x10` | `c014c0a4` | the newest block-list slice (META) |
| `+0x14` / `+0x18` | | the free-list GPU VA `0xe1_c0150000` → `0x210` / `0x218` |
| `+0x1c` | `0x100` | bytes |
| `+0x20` / `+0x24` | | pages / top → `0x230` (fwdis) |
| `+0x34` | `0x4000` | page size, not read by either load (use unknown) |
| `+0x38` / `+0x3c` | 0 | OR'ed into `0x398` |

**The live 3D `0x230`/`0x398` come from the TA side** (the `0x8000986c` copy), which explains why they carry the TA's end state (fwdis, inferred).

**The free list was rebuilt block 1 first** and left untouched, as request 85 predicted (capture).

### 2. Region flags and macrotile bookkeeping (t2)

**The flag bits:**
- **Bit 5:** empty.
- **Bit 6:** off-screen (inferred).
- **Bit 7:** last tile of the render (inferred).
- **Bit 4:** unknown.

**Our non-empty tile 0 = `0x90` is the same byte as A10's working last on-screen tile** (tile 5 of its 2×2 target), so the byte is not obviously wrong (orchard, inferred). A10's other non-empty tiles carry `0x00`.

**The macrotile array and region sizes match Orchard's `s8003_rt_derive`:** 16 tiles × 5 B, ISP_RGN `0x14`, last bit on entry 15. The empty path walks the same array to completion.

**Fields that could make the ISP wait, all untested:**
- bit 4;
- a last-tile semantics that expects further non-empty tiles;
- the later macrotile entries.

These are t3 ranks 5–7.

### 3. TEXAS `0x1430` = `0xd001` (Z3)

**The decode:** FAULT 1, read, 4 KiB page, data type 0, CAT_BASE 13. With REQ_STATUS `0x00042700_00000000`: RNW 1, TAG_ID 7, TAG_SB 2, address 0.

**Catalogue 13 is TE1** if PM catalogues number from 8 in register order (VCE0 `0x1248` = 8 … TE1 `0x1270` = 13). That matches the zeroed TE1 (inferred). **So the IPF really issues the TE VA 0 stream read.**

**A faulting read parks too, but that only shows a fault stalls the requester.** In the normal case there is no fault, and BIF_MMU_STATUS reads 0 at every stall (not busy or stalled).

**Whether the normal read returns data is still open.** EOR is set, but it could come from the region walk running ahead. Rank 1 (EOR on Z3) settles that.

### 4. Ranked experiments (t3), cheapest first

1. **EOR poll on Z3.** Pass → EOR doesn't prove the read returned.
2. **JONES_IDLE `0x8328` polls on H1**, one bit per shot: IPP `0x20`, PM `0x08`, BIF `0x01`, MMU `0x800`, TILING `0x40`. These say which unit holds the tile.
3. **BIF_STATUS_MMU `0x1358` requests == 0.**
4. **SLC_STATUS1 `0x3870`/`0x3820`** read at the stall.
5. **Flag-byte variants** `0x80`/`0x10`/`0xd0` (bit 4, bit 7, bit 6).
6. **All 16 tiles of macrotile 0 non-empty** (`0x00` …, `0x90` last).
7. **Macrotile array** word 0 ← `0x80000000` (single macrotile).
8. **PM control `+0` = 1** (predicted no effect).
9. **A write-mode sanity check** (EVENT_CLEAR on M).
10. **Re-fly the pre-fix negatives.**
11. **A 64×64 target.**

## Not verified / unknown

- **The meaning of PM control `+0`, `+0x08`, `+0x0c` and `+0x34`.** The `+0` writer is inferred from the finalize op's arguments, not from a decoded store.
- **The meaning of region-flag bit 4.** Bit 7 as "last tile" and bit 6 as "off-screen" are inferred.
- **The CAT_BASE numbering of PM catalogues and the requester of TAG_ID 7 / SB 2.** Upstream gives no table; the order is from register addresses.
- **What ISP_STATUS EOR means exactly:** whether it needs tile 0's stream to have returned.
- **Whether JONES_IDLE `0x8328` exists on this core, and whether host reads of SLC_STATUS are safe.**
- **The meaning of g2ctx "0 words changed" in Z3** (the park may have come before the 5 ms snapshot).

## Files

- `t1-steps-after-te1.tsv`
- `t2-region-and-pm-fields.tsv`
- `t3-ranked-experiments.tsv`
