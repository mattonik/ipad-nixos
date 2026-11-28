# Research request 49 result: the G2 3D job is consumed but never finishes

Offline only; nothing touched the hardware and no fetched code was run.

## Sources

- **The context:** run 133 (G2) and run 132 (G1), module h79.
- **Orchard's Linux driver:** the A9 `s8003_3d_wait` and `s8003_fill_3d`, the A8 `t7000_3d_wait` and `t7000_fill_3d` (orchard).
- **Our 19H394 firmware decode:** core memory and seg0 (fwdis).
- **Requests 43 and 45.**

## Tags

- **capture**.
- **code**.
- **fwdis**.
- **orchard**.
- **inferred**.

## EVENT_STATUS bit 14 (t2)

**`0x4000` is the bit the 3D job's completion wait polls for, and only that wait clears it.** The microsequence we copied from Orchard's A9 path (`s8003_3d_wait`) contains:
- `0x13000a 0x4000 0x4000`: poll RGX `0x130` until bit 14 is set (op `0xa`, handler `0x80005b50`, decoded);
- `0x138204 0x4000`: then write `0x4000` to RGX `0x138` (EVENT_CLEAR).

Bit 14 is not in the firmware's event mask `0x83ec`, so no event handler clears it.

**By Rogue's register layout, bit 14 is ZLS_FINISHED:** the ISP's depth/stencil load-store has finished, which happens even when no depth is used. That layout is recalled, not in the context's XML. It matches every bit we can check:
- compute 4 and TA 0x20 (A10 notes);
- the firmware's group `0x12c`;
- our fault runs' `0x200` (MMU_PAGE_FAULT).

**It is a normal progress bit, not an error. The host does not need to acknowledge it.**

**What it tells us:** the ISP finished the render, but the firmware never reached the poll that would have cleared it. **The 3D job stalls earlier in its wait sequence.**

## Why the job does not finish (t1)

The 3D wait, in order (firmware ops decoded; opcode = word & `0x3f`):
1. **`0x201`** (op 1): wait for a firmware event flag, set by the event handler. Probably the end-of-render event; not fully decoded.
2. Clear EVENT_STATUS bit 4.
3. **Write RGX `0x8388` = 0, then poll `0x1040` until `& 0x1f == 0x1f`;** the same for index 1.
4. Read ZLSCTL; a conditional step on it.
5. **Poll EVENT_STATUS bit 14**, then clear it.
6. The `0x1040` polls again, with mask 8.

The job is stuck at step 1 or step 3. There are two leading causes.

**A. The pixel side never finishes.** In that case end of render (bit 3) never comes, and step 1 waits forever. The ISP finishing (bit 14) while the PBE never writes the target (still sentinel) fits this. Our record takes the **A9's pixel-output words**:
- `0x408` → RGX `0x4070`;
- the partition count 8 → `0xfd8`;
- eight `0x3c3` output-partition words in the per-cluster `0xe080` array.

Orchard's **A8** record writes `0x1fc`, 0 and **no partition words**. The A8X's pixel hardware is the A8's family (A8 USC forms and A8 PBE words: requests 43, 45). A wrong output-partition setup would leave pixel tasks without output buffers, while the ISP and ZLS still finish.

**B. The wait polls the wrong pipe.** The A9 wait selects the pipe through `0x8388` before each `0x1040` poll. J81's own pipe-idle loops (seg0 `0x10018bf4`, `0x10018cb4`) select it through **`0x8238`**, loop over the pipes, and use the same masks 8 and `0x1f`. On J81, `0x8388` is the occlusion index for `0xfc0`. Orchard's A8 wait polls `0x1040` once with no index write, and adds an op `0xf` on the channel object.

**C. Not the compute cut-off (task 5).** The cut-off ends the job (stamp written) with work lost; here the job never ends. The render counterparts of the compute store/resume programs are:
- the restore words W+0x600..0x614;
- `eot_resume` W+0x694..;
- the partial-render background (`pds_pr_bgnd`).

All are zero, and only partial renders or a 3D context store use them. **Low.**

## Addendum 1 folded in (run 134)

`ADDENDUM-1-g2x-g2t.md` and its log arrived after the request's SHA256SUMS, so they are not covered by it.

- **The 3D start ran and loaded our words.** `g2x` reads back the record's values in every register: `0xf18`, `0x618`/`620`/`628`, BGRND, and the PBE pair at `0x1510`/`0x1550`.
- **ISP_CTL reads `0x0003000f`.** Bit 21 does not exist on the A8X; bits 17 (`process_empty_tiles`) and 16 are kept. So the A9 value is the A8 value without `pipe_enable`, which keeps **g2b** meaningful.
- **The trace holds no event handling at all:** only periodic code-4 records. So the firmware received **no** masked event (no end of render, no 3D memory free) and sits on the wait's **step 1** (op `0x201`, the event flag).
- **This puts cause A, the pixel side never finishing, first. Cause B (the `0x1040` polls) is now unlikely,** because the wait never got past step 1.
- **The order is unchanged: `g2a`, then `g2c`.** m1/m2 only if a later trace shows the end-of-render event without a finish.
- **`0x4a0` = 1** belongs to the compute job that ran first in that boot (request 48), not to the 3D job.

## Fixes, ranked (t3)

Payload variants change one thing each; every other line is your `g2-clear32.gfx`.

| Rank | Variant | Change |
|---|---|---|
| 1 | **`g2a`** | the A8's pixel-output words: `td_block32` `+0x24` (RGX `0x4070`) = `0x1fc`, `+0x28` (`0xfd8`) = 0, `td_block64` [24..31] (the `0xe080` partitions) = 0 |
| 2 | `g2b` | the A8's ISP_CTL `0x0003700f` (pipe_enable 7) |
| 3 | `g2c` | both |
| 4 | **m1/m2** (module) | the 3D wait for the A8X (below) |
| 5 | restore words | Mesa's `0x01800000` + `g5p_mrt_restore1(1)`: the value is not in the files |

### Module variants of the 3D wait (rank 4)

**m1: Orchard's A8 wait** (24 words, G = channel `0x48` `+0x724`):

`0x201, 0x138204, 0x10, 0xf, G, 0x14, 0x109f, 0x104000a, 0x1f, 0x1f, 0xf48008, 0x10000015, 4, 0, 0x14, 0x109f, 0x13000a, 0x4000, 0x4000, 0x138204, 0x4000, 0x104000a, 8, 8`

- The 3D microsequence becomes 21 + 5 + 24 + 5 + 18 + 1 = **74 words**.
- The finish op then sits at byte `0xdc`, so **its last argument becomes `-0xdc`** instead of `-0x104`.

**m2: our A9 wait with the A8X's pipe selector.** Every `0x8388204` becomes **`0x8238204`**; everything else is unchanged (84 words, `-0x104`).

**Order: g2a, then g2c, then m2, then m1.** Run 134's diagnostics already point to A (addendum above).

## Next-boot checks (t4)

**`g2t`, the trace:**
- **A healthy 3D job** shows event records (`0x102`/`0x103`: group, wait mask, events) that include **`0x8`**, then the 3D finish.
- **No `0x8` event** means cause A.
- **`0x8` seen but no finish** means cause B.

**`g2x`, the registers:**
- **`0x130`:** expect 0. `0x4000` = the wait never reached its bit-14 poll.
- **`0xf18`, `0xf38`, `0x618`/`620`/`628`, `0x6a0`–`0x6b8`, `0x1510`/`0x1550`:** expect the block values listed in t4. A difference means the 3D start didn't load the record as decoded.
- **Add read-only reads of `0x8238`, `0x1040` and `0x8388`:** `0x1040 & 0x1f` other than `0x1f` names the poll the wait is stuck on.

**Bus safety:** these are plain RGX register reads in power state 1, as the module already does, so none should hang the bus. Write nothing but the doorbells.

## Files

- `t1-3d-wait.tsv`: the 3D wait, word by word, A9 against A8.
- `t2-event-status.tsv`: the event bits and their cross-checks.
- `t3-fixes.tsv`: the fixes, ranked.
- `t4-next-boot.tsv`: the expected values and their meanings.
- `g2var.py`: builds the variants from `g2-clear32.gfx`.
- `payloads/g2a.gfx`, `g2b.gfx`, `g2c.gfx` and their `.expect` files (1024 × `0xff0000ff`).
- `SHA256SUMS`.
