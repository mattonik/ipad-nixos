# Research request 60 result: the TA does bin the triangle; the "missing link" is most likely just how its pointer is encoded

Offline only. Nothing touched the hardware, and no fetched code was run.

## Sources

- **The context:** `batchW-multi-u` and `request59-batchW-check.txt` (`g1pd`, `g1rd`, `g1pb` per shot), and module h92 (`g1pm`, `g1ta`).
- **Orchard Mesa `7df85604e5`:** `csbgen/rogue/ipf.xml` (CONTROL_STREAM, PRIMITIVE_FORMAT, PRIMITIVE_BASE, decoded with our `csbpack.py`) and `cr.xml` (the PM_VHEAP_TABLE, PM_MTILE_ARRAY and PM_MLIST0_BASE structs).
- **Orchard Linux and notes:** the PM set described as "pages the PM keeps its own tables in".

## Tags

- **code**.
- **capture**.
- **orchard-mesa**.
- **inferred**.

## Short answer

1. **The pool words decode to a complete binned triangle** (t1):
   - **`pool+0xc000`: a tile control stream.**
     - `2c170000` = PRIMITIVE_FORMAT {type PRIM, ISP state read, state size 3, `cs_prim_total` **2**, mask FULL, base present} for the full triangle. `2c070000` is the same with `cs_prim_total` **0**: one primitive for the inside triangle, three for the full one (the clipper's split). **The TA did see and clip the triangle.**
     - `00000009` = PRIMITIVE_BASE (`cs_prim_base` 9, an address with shift 2).
     - `c0000000` = CONTROL_STREAM TERMINATE.
   - **`pool+0x6000`–`0x601c`, `+0x7000`, `+0x0000`: page entries** {low 20 bits of a physical page number, valid} + `8`. The numbers fall in our pool's physical range, assuming `f3.dma` + `F3_PMPOOL` starts at page `…100`:
     - the first, `0113f001`, is page 63, **the top of our free list** (`g1pm` filled it ascending; the PM pops from the top);
     - `0110c001`, `0110b001`, `0110a001`, `01109001` and `01106001` follow.

     **`0x6000`'s first entry, page `…10C`, is `pool+0xc000`.** So this is the PM's virtual-heap page table, and **virtual parameter page 0 is the control stream** (inferred). The PM allocated its own table pages from the free list: the A9 model's "pages the PM keeps its own tables in".
   - **`0x1000` `08011001`, `0x8000` `08011071`, `0x5000` {1, `80000000`, 1, `84000000`}:** unknown. These are likely the primitive block (vertex data) and PM list words; the A8 PM list format isn't in any file.
2. **"No tile linked" is probably a misreading of the region headers.** The 64 bytes `g1rd` returns are **5-byte entries**: a flag byte and then a 4-byte control-stream pointer.
   - Entry 0's flag is `0x90`, entries 1, 2, 4… `0x60`, and entries 3, 12 `0x70`; every pointer is 0.
   - **Pointer 0 is a valid virtual parameter address,** and the page table maps it to the control stream at `pool+0xc000`. So tile 0's header may well point at the triangle (inferred).
   - **The empty TA writing the same bytes isn't proof against this:** with no primitive it also points at "page 0", but the PM never maps that page.
   - **The decisive check is the flag bits,** whose meaning (empty / first / last) is **unknown**.
3. **The TPC staying 0 is expected for a single primitive** (inferred): the tail pointer stays in the TE's cache, and the TPC in memory matters only for a stream continued across TA kicks or partial renders. **It is not a binning observable.**
4. **Question 3 (is the TA waiting?):** no sign of it. The TA finishes (stamp 1), and its control stream ends in a TERMINATE. **A deferred write-back can't be excluded** (unknown), but nothing we read is missing a terminate.
5. **So the blocker is again the 3D.** The 3D must reach the parameter data through the same PM virtual heap, which means its PM context must name the same page table. The 3D side loads the same free-list base (`0x218` = `0x210`), but the vheap/MList/mtile-array bases (PM_VHEAP_TABLE, PM_MLIST0_BASE, PM_MTILE_ARRAY in `cr.xml`) are **unread so far**.

   Our scene record points them at the aux tables (VA `0x1_01000000`), **but the PM wrote its page table into the pool, not the aux pages.** Either the A8X PM ignores the aux fields, or it read different addresses. **This is the leading "what is missing" (rank 1):**
   - dump `F3_PMAUX` and the scene record after the TA;
   - if the aux pages are untouched, the 3D's PM would look up the wrong tables.

   **Even so, the 3D stall predates binning:** the empty clear never launched its background task either, so the pixel-launch blocker (requests 54–56) is still open independently.

## Ranked next steps (question 4)

| Rank | What | How |
|---|---|---|
| 1 | Did the PM use our aux tables? | read-only `g1ax`: `F3_PMAUX` words 0–31 (all aux pages: non-zero counts per 4 KiB) and PM control `+0x80`–`+0xbc` (the scene record) after the TA |
| 2 | The region-header flags with and without a primitive | read-only `g1rg`: the whole 320-word region array as entry flag bytes; compare an empty TA with `g5i` in one boot |
| 3 | The first primitive block | `g1pd` extended to 64 KiB → 256 KiB; decode `0x1000`/`0x8000` with `ipf.xml` ISP_VERTEX words |
| 4 | 3D with a real scene | `g5i` + 3D + `g2x4`; the target and the parked word as before (the pixel-launch question) |

## Batch Y (six shots; h92 + `g1ax` + `g1rg`; kind `h`; STATE+0 = 1)

| # | Shot | Expected / meaning |
|---|---|---|
| Y1 | `g2-clear32` (empty TA) | the region flags baseline; aux untouched (expected) |
| Y2 | `g5i` | flag byte of entry 0 ≠ Y1's = the header marks tile 0 non-empty. Aux non-zero = the PM uses our tables |
| Y3 | `g5f` | three primitives; the same header/aux reading |
| Y4 | `g5i`, pool dump to 256 KiB | every primitive-block word |
| Y5 | `g5i` + 3D + `g2x4` | the 3D-side PM words after a real scene |
| Y6 | `g2-clear32` | closing control |

## Next file, if needed

None of the context files gives the A8 PM list or region-flag format. If Y2's aux stays untouched: Orchard Linux's A9 PM setup comment block in `pvr_apple_s8003.c` around `s8003_pm_set` (the scene record's field names).

## Files

- `t1-pool-decode.tsv`.
- `t2-region-entries.tsv`.
- `t3-module-changes.md`.
- `t4-batch-y.tsv`.
- `SHA256SUMS`.

**No new `.gfx`:** batch Y uses `g2-clear32`, `g5i` and `g5f`.
