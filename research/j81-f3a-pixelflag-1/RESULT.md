# Research request 65 result: flag `0x8` has one producer, the GPU's end-of-render interrupt; the 3D start kicks the ISP correctly, and a firmware skip path gives a clean test of everything after it

Offline only. Nothing touched the hardware, and no fetched code was run.

## Sources

- **The context:**
  - `notes/` (the battery log including the ZK and Z results, `2026-11-30-j81-batchZK-check.txt`, `batchZ-check.txt`, and requests 49–64);
  - module h95 `j81-gpu.c` (`f3_g2fr`, `f3_g1ta`, `f3_g2x4`).
- **Our 19H394 firmware decode** (fwdis; private; only addresses, register offsets and small constants are used here):
  - the event-mask setup, seg0 `0x10020928`;
  - the GPU interrupt handler, core memory `0x80009970`;
  - the event dispatcher, seg0 `0x100037b0`;
  - the microsequence runner, `0x80004738`, and its op 1;
  - the 3D start op handler, core memory `0x80006a44`;
  - the 3D kick `0x8000902c` and the skip path `0x80009180`;
  - the PM scene-record load, seg0 `0x10005d84` → `0x10017a4c`;
  - the 3D register loader, `0x80007ba4` (request 61).
- **Orchard:** `a8/n102/BRINGUP.md` §5 (the EVENT_STATUS polling hazard), and `s8003_fill_3d`, `t7000_fill_3d` and `t7000_3d_write`.

## Tags

- **fwdis**.
- **capture**.
- **orchard**.
- **inferred**.

## Short answer

### 1. What sets flag `0x8` (question 1)

Only the GPU interrupt handler (t1):
- **At boot**, the firmware sets the event mask to `0x83ec` at engine block `+0x2b8` and programs the interrupt routing words (RGX `0xad8`, `0xad0`, `0xb58`, `0xb70`, `0xb78`).
- **On each GPU interrupt**, `0x80009970`:
  - reads the event status;
  - ORs `status & 0x83ec` into the pending word `+0x2bc`;
  - writes the pending word to RGX `0x138` (EVENT_CLEAR);
  - posts event record `0x102`/`0x103` when debug bit 1 is set.
- **The dispatcher** clears the bits it owns (`0x80`, `0x40`, `0x8000`, `0x200`). Source 3 re-runs the microsequence runner with `[A1GbP+104]` as its flag word.
- **The runner's op 1** (word 26, `0x201`, mask `0x8`) continues only when all its mask bits are present, and consumes them.

**No firmware path ORs bit 3 into the pending word.** Its only writers are that one OR and four ANDs. So the flag is EVENT_STATUS bit 3 (PIXELBE_END_RENDER by Rogue's layout), raised by the pixel back end and nothing else. **The 3D waits for the hardware, not for a firmware message, a TA handshake or a PM fence.**

**One exception exists.** When the 3D start finds `[W+0x878]` ≠ 0, it does not kick the ISP. It writes RGX `0x130` = `0x4008` (bits 14 and 3, exactly the two events the 3D wait consumes) at `0x80009180`, then sets `[W+0x878]` = 1. This is Apple's "skip the render" path (inferred). Whether a write to `0x130` raises the events is **unknown**; Apple's code expects it to.

### 2. What the 3D start reads, against ours (question 2; t2)

The start op takes the 20 words we pass, as Orchard's A9 form does:
1. **Context switch** to slot 1, the TA's VM.
2. **PM load, 3D side** (`pm_id` 1; job code `0xf` seen). It reloads the bank registers from the S record and writes S record `+0xa8 & ~3` into RGX `0xf20`. By Rogue's 32-bit alignment rule, `0xf20` is ISP_MTILE_BASE (inferred): our aux page 0, the macrotile array the PM filled (aux non-zero count `0x22`/`0x28`).
3. **The register loader** (request 61 t3).
4. **Four branch words, all 0 in our record:**
   - `[W+0x6d8]`: resume;
   - `[W+0x7f0]`: partial-render bookkeeping;
   - `[W+0x7f4]` and `[W+0x878]`: skip.

   With all four at 0, the start takes the plain path: RGX `0x388` = 0, then **RGX `0xf00` = 1, the ISP kick**, then the 3D-start job record (code 4, seen in request 54).

**Every precondition the firmware checks passes:** the TA stamp wait (CMD_WAIT, code `0xb`), the lane, the slot, the PM load, and the branch words selecting the kick. Nothing in our record makes the firmware withhold the kick.

**W+0x20 is not read by the start op.** The region-header base sits there in Orchard's layout, but the loader and the fresh-start path read only the `W+0x58` and `W+0x3a0` structs and the branch words. On the J81 the ISP's view of the scene comes from the S record (ISP_MTILE_BASE, the PM banks), not from W+0x20 (inferred). That word is harmless, but it isn't the hardware's source either.

### 3. Why no pixel task launches (question 3)

The 3D is not gated on a TA-complete event we fail to deliver: the CMD_WAIT is satisfied and the start is traced. The kick register is written. After that the firmware only waits. **So the stall is inside the GPU, between the ISP kick and the pixel back end:**
- no background or end-of-tile task ever runs (the markers in requests 54–56);
- bit 14 (ZLS finished) still appears with the A9 pixel words, and not with the A8 ones (batches P and Q).

**Compute differs.** Its completion event (bit 2, CDM issue done) comes from the data master itself, at once (request 63), and its tasks run. The 3D's event needs the PBE to see an end of render, so a launch problem anywhere in ISP → PDS → USC → PBE shows only as silence.

Orchard's A8/A9 paths use the same kick and wait design, so nothing in their submit path is missing from ours.

**The candidates left are hardware state, not firmware state:**
- what the ISP finds through ISP_MTILE_BASE and the PM banks (a macrotile array the 3D can't walk would end the render with no tiles; the bit-14 timing separates this, experiment 4);
- something the pixel data master needs that compute and vertex work don't (unknown: e.g. a pixel task limit or partition the firmware never sets, or a power/clock island);
- Apple-side words in the command we have not seen (question 5).

## Ranked experiments (question 4; t3, t4)

| Rank | Experiment | Exact change | Expected | Risk |
|---|---|---|---|---|
| 1 | **Skip-kick probe** on g2-clear32 | blob flag bit 5: `W+0x878` = 1 (one line in `g2fr`, h96) | 3D stamp 1, a 3D finish record, target untouched | low: the firmware's own branch, no new host register access |
| 2 | Event records during the 3D | `J81_FWDEBUG=2`, `g2s` at 5 ms and at the stall; last shot of the boot | `0x102`/`0x103` records with the pending word: TA_FINISHED for the TA; nothing, or bit 14 only, after the 3D kick | medium: the tick posts `0x105`/`0x106` too and a full ring stalls the firmware |
| 3 | The same with the triangle (`g5i`) | as 2 | compare with 2 | medium |
| 4 | One EVENT_STATUS read 1 ms after the kick | one `readl(core_regs + 0x130)` in `g2fr` | `0x4000` at 1 ms = the ISP ended at once (no tiles walked: look at the macrotile array/ISP_MTILE_BASE); 0 at 1 ms = it ran for a while | medium: Orchard's A8 froze the SoC polling EVENT_STATUS during live jobs; one read only, never a loop |
| 5 | Offline: who sets `W+0x878`/`0x7f0`/`0x7f4`/`0x6d8` in Apple's 3D command path | AGXG4G 19H394 (in hand); AGXMetalA8X | the semantics of the skip and resume words | none |

**What experiment 1 decides:**
- **Stamp 1:** the rest of the wait works (the bit-4 clear, the `0x8388`/`0x1040` pipe polls, the bit-14 poll and the finish op), and the one missing input is the hardware end-of-render. All further work then goes to the ISP/pixel side.
- **Still parked:** `g2pc`/`g2ctx` show which word it parks on. Word 26 again means a `0x130` write does not raise events. A later word means that poll is also blocked.

**Register safety:**
- **No sweep and no PCIe2 or BAR2 access.**
- **Experiment 4 adds one read of `0x130`,** which is on the safe list at the stall. During a live job it carries Orchard's A8 hazard.
- **Experiments 1–3 read only RAM** besides the existing `g2x4`.

## Question 5: the user-mode driver

- **File:** `dyld_shared_cache_arm64` of the 19H394 iPad5,3 IPSW, image `/System/Library/Extensions/AGXMetalA8X.bundle/AGXMetalA8X`.
- **What to look for:**
  - The render-pass encoder's fragment-command fill, which feeds the kext's 3D command struct (request 62 t3).
  - Any flag that ends up in `W+0x878`, `W+0x7f0`, `W+0x7f4` or `W+0x6d8`: an "empty/skip render", load-action or partial-render flag.
  - The values a plain clear uses for the macrotile array and region setup.
- **The kext side first:** in the AGXG4G 19H394 kext we already have, the 3D command builder around HAL slot `0x1a0` (`0xfffffff0066980d4`). Find its stores to those four record offsets; a naive offset search finds too many candidates, so follow the function from request 62's entry. Recipe: request 62 `t5-recipe.md`.

## Not resolved

- Whether writing RGX `0x130` raises events (experiment 1 answers it).
- The exact ISP register roles of `0xf00`, `0xf20`, `0x388` and `0x3d0`: names by Rogue analogy only.
- Why the hardware never reaches end-of-render.

## Files

- `t1-flag-producer.tsv`.
- `t2-start-op-reads.tsv`.
- `t3-experiments.tsv`.
- `t4-module-changes.md`.
- `SHA256SUMS`.
