# Research request 55 result: no pixel task launches; events `0x105`/`0x106` are the firmware's housekeeping tick; the fastest way forward is Apple's own A8X 3D record

Offline only. Nothing touched the hardware, and no fetched code was run.

## Sources

- **The context:** `multi-f` (batch A) and `multi-g` (batch B), module h87, and the results of requests 49–54.
- **Our 19H394 firmware decode** (fwdis): seg0 `0x10010038`–`0x10010298`, the periodic tick.
- **The 19H394 AGXG4G kext text** (private, searched for constants only).
- **Orchard Linux `9d08503bd9`:** `s8003_fill_3d`, `s8003_rt_derive`, `t7000_fill_3d`, the A8 platform block, and the A8 PM notes.
- **Orchard Mesa `7df85604e5`:** this context has the PDS encoder headers but no USC vertex-output encoder.
- **Request 45's** `gfx45.py`, `tri45.py`, `t2-triangle.tsv` and `g2-clear32.gfx`.

## Tags

- **fwdis**.
- **capture**.
- **orchard**.
- **orchard-mesa**.
- **code**.
- **inferred**.

## Short answer

1. **Events `0x105`/`0x106` are not render events** (fwdis). They are the entry and exit posts of the firmware's **periodic housekeeping tick**, seg0 `0x10010038`:
   - it increments a tick counter at `[A1GbP+56]`;
   - if debug bit 1 is set, it posts `0x105`;
   - it reloads the debug word from STATE (`0x1000131c`);
   - it runs timer-gated checks (`0x10000388(counter, period)`): governor, power, and the utilisation code-4 path;
   - it posts `0x106` on the way out.

   **The pair is expected on an idle GPU**, about 24000 ticks apart. It says nothing about the ISP or PM.

   **STATE+0 = 3 is hazardous:** two records per tick nearly filled the ring (producer 252, consumer 238), and a full ring stalls the firmware (request 38). Keep STATE+0 = 1. The `0x103` event records can be had only by draining the ring every few ms.
2. **No pixel task launches.** No clear (background) task and no end-of-tile task ran; the marker words never landed. Yet the 3D start ran and EVENT_STATUS bit 14 (ZLS finished) still comes. **Our 3D record equals Orchard's A9 `s8003_fill_3d` word for word** in every pixel-relevant field (t1):
   - `W+0x20`–`0x38`: region headers, positions, state 0, padding, region 80;
   - `W+0xa8` = `0x14`;
   - the BGRND words at `W+0xb0`/`0xc0`/`0xc8`;
   - the `W+0x3a0` block (`0x3a4` = 1.0f, `0x3a8` = `0x300`, `0x3b0` = `0x1f`, end of tile, ISP_CTL with process-empty-tiles, `0x408`, 8);
   - output width 2 at `W+0x6b0`;
   - `0x08002358` at `W+0x868`.

   The PDS and USC execution bases (`0x3_00000000`, CONFIG `+0x20`/`+0x28`) are Orchard's A8 values; compute runs with them. **The words that differ are the A8X-only ones,** and those are what to test:
   - **(a) Pixel output partitions:** the 8-entry `0xe080` array at `W+0x118` (`0x3c3` ×8), and `0xfd8` = 8. The A8X has 8 clusters in **two groups** (Orchard: chip info `{3, 2, 0, 8}`). Whether the second group's partitions are valid is unknown. **New payloads:** `g2q4` (partition count 4) and `g2q4z` (count 4, the second group's four words zeroed).
   - **(b) Record tail fields after the grown arrays** (pixel output width, end-of-tile copies, `0x868`). Orchard's A8X note says the tails move. **I could not check this:** the 19H394 AGXG4G kext contains none of the record's constants (`0x08002358`, `0x3c3`, ISP_CTL), so Apple builds the 3D record outside that kext (where is unknown).
3. **An empty scene is unlikely to be the cause.** Orchard's A8 clears are themselves "an empty TA plus a 3D job" and run at 1.66 ms each (n102 notes); ISP_CTL has process-empty-tiles set. **G5 (one triangle) can't be built from this context:** the A8 USC vertex-output encoder (`g5p_usc_vout` / `g9p_isa.h` forms) isn't in it, and the vertex shader words are the missing piece. The fetch PDS (DDMAD, DOUTU) is now encodable from `pvr_rogue_pds_encode.h`. **Needed for G5:** Orchard Mesa's `src/imagination/g5p/` USC encoders, or Apple's captured A8 vertex program.
4. **The fastest discriminator is a real A8X 3D record from iOS on J81.** The project already captures from the iPad (logarchive and firmware observers). The 3D record iOS submits for a clear would settle (a) and (b) at once: dump the `0x8c0` bytes behind the 3D channel's pointer ring while iOS draws. This is a capture request for Martin, not a batch shot.

## Diagnostics that don't hang (question 4)

All of these read RAM only, except the last.

| Read | Where | What it tells |
|---|---|---|
| The 3D runner context, all `0x2e8` bytes | heap `0x177c8` (found by `g2pc`) | the awaited mask, slot pointers, and any other step or state words, before and after the stall |
| Region headers and the TPC, before the 3D and at the stall | `F3_RGN` (`0x440000`, VA `0x210000`) and `F3_TPC` (`0x450000`) | whether the ISP changed anything: a per-tile "done" write would show the ISP walked the tiles (unknown whether it writes any) |
| The 3D record after the stall | `W` `+0x000`–`0x8c0` | firmware write-backs (status, ZLS, times) |
| The PM set control block after the TA and after the 3D | `F3_PMSET` | whether the 3D side touched it |
| **Last, as a separate shot:** RGX `0x218`, `0x230`, `0x398` (the PM's 3D-side context: Orchard n102 "3D side through 0x218/0x230/0x398") and `0x210`, `0x220`, `0x390` (TA side) | registers | whether the 3D-side PM context loaded. Risk unknown, lower than `0x1040`'s (config registers, not a status poll) |

## Batches (question 5)

### Batch P, pixel launch (module h88 + `g2ctx`; STATE+0 = 1; compute job plain `spin256prog`)

| # | Shot | Change | Expected / meaning |
|---|---|---|---|
| P1 | `g2-clear32` + `g2ctx` + `g2rgn` | read-only dumps: context, region-header and TPC diff, W after the stall | a baseline for P2–P5; any region-header change = the ISP walked the tiles |
| P2 | `g2q4` | partition count 4 (`0xfd8`) | target clear colour or a marker = (a) is the cause |
| P3 | `g2mb` with `extras` (h87 blob bit 1) | Mesa's restore and eot_resume words | target written = the extras were needed |
| P4 | `g2q4z` | partition count 4 and `0xe080` entries 4–7 = 0 (first cluster group only) | as P2; separates "too many partitions" from "second group invalid" |
| P5 | `g2-clear32` with STATE+0 = 0 | control (no debug posts) | as P1; rules out the tick posts |
| P6 | `g2-clear32` + `g2x4` | the PM register read, last | the 3D-side PM context words |

**`g2mb`** (request 54) keeps the two markers, so a pixel task that runs but doesn't finish still shows. **Order:** read-only and payload shots first, the register read last.

### Batch G, triangle: blocked

It needs the A8 vertex-output USC encoder or Apple's vertex program (above). Until then, the iOS 3D-record capture (point 4) is worth more than any triangle shot.

## Compute (for the record)

The padding sweep is consistent with the model: rounds 7–8 at STATE+0 = 0, 14–15 at 1, 22–23 with 5 padding ops. The window is firmware path time, so the h88 sweep is the right next step.

## Not resolved

- Which A8X-only field blocks the pixel launch: (a), (b) or neither.
- Where Apple builds the A8X 3D record.
- Which interrupt source carries the 3D events.
- The G5 vertex shader words.

## Files

- `t1-pixel-fields.tsv`: each pixel-relevant record field, ours against Orchard's A9 and A8.
- `t2-events-105-106.tsv`.
- `t3-diagnostics.tsv`.
- `t4-batch-p.tsv`.
- `t5-g5-blockers.tsv`.
- `t6-module-changes.md`: `g2ctx`, `g2rgn`, `g2x4`. A tail-shift variant is not designed: moving `0x868` by `0x20` lands on our stamp words at `W+0x888`, so it needs the iOS record first.
- `g2q.py`, `payloads/g2q4.gfx` and `payloads/g2q4z.gfx` (each with its `.expect`).
- `SHA256SUMS`.
