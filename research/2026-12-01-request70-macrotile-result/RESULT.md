# Research request 70 result: the macrotile array is well-formed and the ISP never finishes macrotile 0; the array sits on a PM/META-protected page, which Orchard's working A8 path avoids

Offline only. Nothing touched the hardware.

## Sources

- **The context:**
  - batch MT (`2026-12-01-j81-batchMT-check.txt`, three shots);
  - the battery log through "Batch MT result";
  - module h102 (`j81-gpu.c`);
  - `j81_f3a_build.py`.
- **Our 19H394 firmware decode** (private; addresses and offsets only):
  - the 3D/TA scene-record load `0x10017a4c`;
  - the event-ring writer `0x1001ff34`;
  - the main loop `0x80009b34`;
  - the firmware's 3D wait-list builder `0x80008f24` and its op emitters.
- **Orchard Linux `9d08503bd9`** `pvr_apple_s8003.c`: the A8 `t7000_pm_*` path, `T7000_VM_FLAGS`, `T7000_FW_FLAGS`, and the A9 `s8003` PM set.
- **Orchard's A10 `RENDER.md`:** the macrotile notes, ISP_RGN, and the events of a working render.
- **Orchard's A8 `a8_n102_BRINGUP.md`.**
- **Upstream `pvr_rogue_cr_defs.h`:** the EVENT_STATUS bits.

## Tags

- **code**.
- **fwdis**.
- **orchard**.
- **capture**.
- **inferred**.

## Short answer

### 1. What the pairs are (t1)

**Each pair is one macrotile's region-header pointer:**
- word 0 bits 30:24 = the macrotile index;
- word 0 bit 31 = the last entry;
- word 0 bits 6:0 = RGN VA bits 7:1;
- word 1 = RGN VA bits 39:8.

**All 16 pairs decode exactly to RGN(i) = `0x210000` + `0x50`·i** (checked by script).
- **`0x50` bytes = 16 tiles × the 5-byte region header,** the same as ISP_RGN `0xf28` = `0x14` dwords.
- So the `0x28` "stride" is `0x50` bytes in half-word units, and the second word steps every 256 bytes. It is not `0x2100` + k.

**It is a 4 × 4 grid** of macrotiles of 4 × 4 tiles of 32 × 32 px, i.e. 512 × 512 px.
- That is the upstream rounding Orchard quotes: `round_up(ceil(tiles/4), 4)` = 4 tiles per macrotile for any size up to 512.
- Our 32 × 32 target is tile 0 of macrotile 0.
- It fits ISP_MTILE_SIZE `0xf18` = `0x00040004`.

**Who writes it:**
- the module zeroes aux in `g1pm`;
- neither the kext (per Orchard, iOS only allocates it) nor the firmware's record load stores to it;
- so the GPU's PM writes it during the TA (inferred; Orchard's mask table lists a PM "MTILE array" register at `0x240`).

**Who reads it:** the 3D start's record load writes S + `0xa8` into `0xf20` with one 64-bit store, the full `0x1_01000000` (fwdis). The ISP walks the array from there and fetches `0xf28` dwords of region headers per entry.

**Words 32 and up are the MList** (S + `0xa0` = aux + `0x80`):
- **They are single u32 page frame numbers (PA >> 12),** not `{pfn, 0x80 | valid}`: `0x80111b` = PA `0x8_0111b000`.
- **They are the PM's page-table pages.** Empty scene: tree V's three levels (root `0x111b` = S + `0x10`). Triangle: also tree C (root `0x1108` = S + `0x30`) and a third tree.

**Following the chains:**
- Tile 0's header points at control-stream PM VA 0.
- Tree C maps that to pool page `0x0c`, which holds `2c070000 00000009 c0000000`, the same words as Orchard's working A10 triangle.
- Tree V maps PM VA 0 to pool page `0x1f`, the primitive block.

**Every structure the ISP reaches through the PM is consistent.**

### 2. Against Orchard (t2)

**There is no word-level reference.** The A10 note quotes only "`0x00400400` pairs", with no indices, offsets or region-header base, so the A10 comparison is **unknown**.

**What does match:**
- Orchard's A8 and A9 code uses the same layout (`+0xa8` array of `0x80` bytes, `+0xa0` MList at `+0x80`, `+0xb0` VHEAP at `+0x10080`);
- the same `0xf18`/`0xf28`;
- the same control stream.

**No word in our array would make the ISP wait.** The difference that remains is not in the array's content but in its mapping.

**The mapping difference:**
- **Ours:** the aux pages get the heap's PTE flags, `valid | SLC bypass | PM/META protect` (bit 62; build line PTFLAGS = 1).
- **Orchard's A8 `t7000_pm_obj()`:** creates the macrotile arrays, MLists, VHEAP, free-list stack and pool with `T7000_VM_FLAGS` = device-cache bypass only.
- **Its `T7000_FW_FLAGS`** (bypass + PM/FW protect) are kept for the firmware's own memory.
- **Its A8 bring-up note:** hardware objects "need plain mapping flags; the PM/META-protect flags stop the alive event" [HW].
- **The A9 `s8003` path does protect its aux pages,** so the rule may be A8-specific (unknown).

**The macrotile array is the only 3D input that a non-PM, non-META unit (the ISP) reads from a protected page** (inferred). The region headers, TPC, programs and target are all mapped without bit 62.

### 3. Is "complete" a state?

**Not in the array.** The 3D leaves it unchanged, and it carries no per-macrotile state beyond the last-entry bit, which ours has.

**The state that is visible is EVENT_STATUS bit 4, ISP_END_MACROTILE:**
- It is outside the firmware's IRQ mask `0x83ec`.
- Our wait list (the same as the firmware's own builder `0x80008f24`) clears it only after the `0x201` wait.
- So one finished macrotile would leave it latched.
- **It is 0 in every shot.** `0x4000` (ZLS_FINISHED, also unmasked) does stay latched in shot 1, so unmasked bits do persist.
- Orchard's working A10 render ends with `0x4110` (END_MACROTILE, PM_3D_MEM_FREE, ZLS_FINISHED).

**So the ISP never finishes macrotile 0** (inferred). With no fault and the MMU idle, it is blocked at or before its first fetch. That is the macrotile-array entry through `0xf20`: the one ISP input on a protected page (inferred).

**Unknown:** what a protection violation does on this core. It may block silently, as the A8 hardware objects did for alive.

### 4. The event ring (t4)

**`80009c14` is the alive record's idle PC.** Record 0 = `{0, 0x80009c14, 0x8000a2c8, …}`, built on the main loop's stack at `0x80009b34`.

**The writer, `0x1001ff34`:**
- it posts `0x2c`-byte records in 256 slots;
- the producer is at control `+0x10`, the consumer at `+0`;
- it spins while the ring is full;
- it writes 1 to META `0x04000180` (host interrupt, inferred), then publishes.

**Why consumer 2 < producer 3:** `f3poll` drained the ring at producer 2, and nothing consumes after it. So one pending record is normal.

**Record 2 (buffer `+0x58`…`+0x83`) is the one posted after `f3poll`.** Its last word is `0xa`; **its type (word 0) is unknown.** A type-4 record there would be the recovery path.

**Dump step:** buffer words 0–32 and control `+0`/`+0x10` at the stall.

### 5. Next read-only dumps (t3)

1. **Read back `0xf20`/`0xf24`/`0xf28`/`0xf18`/`0xc38`/`0xc40`/`0x130`/`0x138` at the stall** (a g2x-style call). It confirms the loader wrote the array base. The disassembler names the wrong base register for the store, so do this once.
2. **The event-ring records 0–2** (33 words).
3. **`0x130` at the 5 ms point and at the stall.**
4. **Macrotile 0's 20 region-header words.**

**Not needed:**
- **aux pages 1–19:** only page 0 and the VHEAP page are used;
- **the TPC:** no diffs;
- **the mirrored region ring:** every ISP region read is inside `0x210000`–`0x2104ff`. This corrects my 12-01 dig note, which said "80 dwords" per macrotile: it is 80 bytes.

## Ranked experiments (t3)

| Rank | What | Cost | Risk |
|---|---|---|---|
| 1 | aux PT5 entries with `wfl` (valid \| SLC bypass, no bit 62), Orchard's A8 flags; with and without, empty and triangle | one line behind a blob flag bit | low (B1 booted with no bit 62 anywhere) |
| 2 | read back `0xf20`/`0xf24`/`0xf28` etc. at the stall | a read-only call | low |
| 3 | event-ring records 0–2 | host RAM | none |
| 4 | `0x130` timeline | read-only | none |
| 5 | macrotile 0's region-header block | host RAM | none |

**Run 1 to 3 in one batch.** Rank 1 is the only one that can change the outcome. Ranks 2 and 3 settle the two loose ends whatever it shows.

## Files

- `t1-field-decode.tsv`: the macrotile array, the MList and the region flags, decoded.
- `t2-orchard-compare.tsv`.
- `t3-experiments.tsv`.
- `t4-event-ring.tsv`: the record layout.
- `SHA256SUMS`.
