# Research request 69 result: an absorbed fault is now unlikely; the ISP is most likely waiting on memory it can read, and the macrotile array is the first thing to look at

Offline only. Nothing touched the hardware.

## Sources

- **Our 19H394 firmware decode** (private; addresses and offsets only):
  - the MMU-fault handler `0x1001a264`–`0x1001a900`;
  - dispatcher source 4;
  - two candidate channel-head readers (`0x10005fdc`, `0x1000f3c8`).
- **The upstream `pvr_rogue_cr_defs.h`:** ISP_CTL, ISP_STATUS, BIF_PM_CAT_BASE, the fault banks.
- **The context:**
  - the battery log, including "CORRECTION (2026-12-01)" and batches F3D/F3D2/F3D3;
  - the F3D3 check output (fault census);
  - module h101.
- **Requests 61–68**, including the iPadOS captures of runs 24 and 26.
- **Orchard Linux `9d08503bd9`:** the A8 `t7000_*` path and the A10 notes ("the MTILE array filled (`0x00400400` pairs)").

## Tags

- **code**.
- **fwdis**.
- **orchard**.
- **capture**.
- **inferred**.

## Short answer

### 1. Seeing a fault after the handler (t1)

**Events never stay visible.** The IRQ handler clears every event it latches (EVENT_CLEAR), so bit 9 never stays in `0x130`.

**What the MMU-fault handler does:**
- it reads the TEXAS bank (`0x1430`/`0x1438`) and then the BIF bank (`0x12b0`/`0x12b8`), and writes RGX `0x8200` = 0 first (its meaning is unknown);
- it decodes the data type and requester;
- it dispatches per data master;
- it writes a fault code into a firmware-internal state object (`[[A1GbP+28]+116] + 0x18`);
- dispatcher source 4 then sets that object to 2 and calls `0x1000cb9c`, the lockup recovery (inferred).

**I found no store to the bank registers in the decoded part,** so "the firmware clears the bank" is **unknown**, not shown.

**Two host-RAM places would show a fault that already happened:**
- **The event ring** (builder RINGS `EVENT`: control heap `0x4c000`, buffer `0x4d000`). Orchard's A8 recovery path posts a type-4 event there.
- **With STATE+0 bit 1,** the ROOT `+0x30` ring's `0x102`/`0x103` records, which carry the pending word including bit 9.

**Against a fault:**
- the census reads all zero;
- the parked runner context is identical in every shot (a recovery would abort or reset the job).

**An absorbed fault is now unlikely (inferred).** The event-ring read settles it at no cost.

### 2. The head words (t2)

**Apple's `+0x08`/`+0x0c` are live queue state, not constants.** Run 26 shows (D, 3); run 24 shows (D + 0xc, 0): a cursor that moved 3 words as the count fell from 3 to 0 (inferred).
- Our TA head has (TQ, 4) for its 4-entry queue.
- Writing 3 there leaves the TA one entry short, which fits "the TA never reaches stamp 1" (inferred).
- `+0x14` (`0x24`) matches the channel object's 36-byte array entry size.

**Which firmware code reads `+0x0c` is unknown;** two candidate readers decoded here were not the channel head.

**Don't copy the snapshot.** At most, try `+0x14`/`+0x1c`/`+0x24`/`+0x38` on the 3D channel only.

**Why the uncached window broke the TA (inferred).** The firmware converts some META addresses to GPU VAs for the hardware (the PM's context store, the stamps) with the cached-window rule, so an uncached-window address handed on that way points elsewhere. Apple uses the uncached window only for the channel head, the pointer pair, the command and the record. Apply it to those alone.

### 3. Pixel-side prerequisites (t3), ranked

1. **The macrotile array.** S record `+0xa8` → RGX `0xf20` (ISP_MTILE_BASE by its alignment). The TA's PM fills aux page 0.
   - **It is the one input that can stall the ISP without a fault:** a valid, mapped array whose entries the ISP polls while it waits for a macrotile marked complete keeps the MMU idle and the ISP clocked. That is exactly batch CK's picture.
   - **The counts fit one pair per macrotile:** `0x22` = 34 non-zero words = 16 pairs + 2 for our 4 × 4, and Orchard's working A10 TA fills "`0x00400400` pairs".
   - **The content has never been dumped.**
2. **The region headers.** One page mapped once, while Orchard's A8 requires a mirrored 16-slice ring. That matters only if the ISP reads past the page, which would fault, and the census shows no fault.
3. **The PM 3D-side catalogue** (VCE1/TE1/ALIST1): valid S-record words. The ALIST source (`+0x90`/`+0x98`) is unwritten by us, used for deallocation (inferred).
4. **The VHEAP table** (aux + `0x10080`): zero, never written by the TA; whether the 3D reads it is unknown.
5. **Lower:** the hardware objects, the zero page and the TPC are mapped or not read by the ISP. Everything downstream (programs, target) never runs, so it can't hold the ISP.

**ISP_CTL decoded with the upstream layout:**
- **Ours (`0x0023000f`)** is PIPE_ENABLE = 0, one ISP pipe; bit 21 does not stick.
- **Apple's (`0x0003700f`)** is PIPE_ENABLE = 7, eight pipes, for the A8X's eight clusters.

Batch ZK delivered Apple's value through payload words. Confirm with g2x's `0xf38` readback in that log that the GPU really ran with eight pipes.

### 4. The mirrored region ring (t4 rank 4)

**The ring size is 64 KiB.** Slice = the region-header size rounded up to 4 KiB, which is 4 KiB here, and R = 16 slices.
- **Backing:** `F3_RGN` (`0x440000`) … `0x44ffff`. Free: `F3_TPC` starts at `0x450000`.
- **First mapping:** PT0B entries `0x10`–`0x1f` (VA `0x210000`–`0x21ffff`) → `F3_RGN` + i·`0x1000`.
- **The mirror:** entries `0x20`–`0x2f` (VA `0x220000`–`0x22ffff`) → the same 16 pages. VA `0x230000`, the TPC, is untouched.
- **Zero all 64 KiB once.** The TA and 3D bases stay `0x210000` (slice 0).

**It is about 6 lines in the `f3_load` mapping block,** plus a check that the blob's USC page `uva` doesn't fall in `0x211000`–`0x22ffff`.

**Expected:** a target write or stamp 1 if the ISP reads into the ring. Since a read of an unmapped page would have faulted, this ranks below the macrotile dump.

### 5. One new hypothesis: the ISP waits on macrotile completion

**The reasoning:** when the ISP runs and issues nothing, with the MMU idle and no fault, it is waiting on data it can read.

**The likeliest such data** is the macrotile array the PM shares between TA and 3D. Rogue's 3D can start before the TA finishes and gates each macrotile on its completion state.

**Two ways that state could stay "incomplete" (inferred):**
- our TA's terminate never sets it;
- the 3D reads the array at an offset the TA did not fill: per-S stride `0x80` (Orchard's A8: macrotile array per S record), and the S[0]/S[1] split.

**The test is read-only:** dump aux page 0 words 0–63 after the TA and after the stall, for an empty and a triangle scene.

## Ranked experiments (t4)

| Rank | What | Cost | Risk |
|---|---|---|---|
| 1 | dump the macrotile array (aux page 0, 64 words) after the TA and after the stall | a g1ax word-dump call | none (RAM) |
| 2 | read the event ring (heap `0x4c000`/`0x4d000`) after the stall | about 10 lines, read-only | none (RAM) |
| 3 | check ZK's `0xf38` readback (eight ISP pipes delivered?) | log only | none |
| 4 | mirrored region ring, 64 KiB, two mappings | about 6 lines | low |
| 5 | uncached window on Apple's four objects only | a flag-scope change | low |

## Files

- `t1-fault-evidence.tsv`.
- `t2-ta-head-words.tsv`.
- `t3-pixel-prereqs.tsv`.
- `t4-experiments.tsv`.
- `SHA256SUMS`.
