# Research request 54 result: find out whether the pixel programs run at all; compute ends on the firmware's own path

Offline only. Nothing touched the hardware, and no fetched code was run.

## Sources

- **The context:** `multi-b` (module h86, three shots), the research log, and results 49–53.
- **Our 19H394 firmware decode** (fwdis): the compute start/finish routines and the job-ring poster (requests 52–53).
- **Orchard Linux `9d08503bd9`:** `t7000_fill_3d`.
- **Orchard Mesa `7df85604e5`:** `pvr_arch_cmd_buffer.c` 2423–2457 and 2726–2740 (the compute fence kernel), and `pvr_arch_g5p.c` (the A8 end of tile).
- **Orchard's A8 notes:** `n102/BRINGUP.md` (TE_PSG `0x22000`) and `SHADERS.md`.
- **Request 45's** `gfx45.py` and `g2-clear32.gfx`, and the request 36–51 kernel library's A8 encoders.

## Tags

- **capture**.
- **fwdis**.
- **orchard**.
- **orchard-mesa**.
- **code**.
- **inferred**.

## Short answer

1. **The full job ring of `multi-b` shows how far the 3D gets** (t1):
   - TA start (code 0);
   - TA finish (code 1), **640 ticks later**;
   - TA stamp written (code `0xa`, `c0141844` = 1);
   - code **`0xb`** `{c0141844, c0144000, 1}`: **the 3D's CMD_WAIT on the TA stamp is satisfied;**
   - code **4**, 3283 ticks later: **the 3D start**.

   No 3D finish follows. Compute start→finish is **639 ticks** (codes 7, 8); TA start→finish is 640.
2. **`g2ev` found no engine block** (0 hits with the debug-copy check) and **the second doorbell did nothing.** So "the event came but nobody looked" is no more likely than before, and a second doorbell is not the fix. The `g2ev` check may simply be too strict: the variant below lists every `0x83ec` word unchecked.
3. **3D, the next questions are "does any pixel program run at all?" and "does the A8 TE_PSG matter?"** Three new payloads, built (`payloads/`), answer the first in one boot by putting a marker store into the programs themselves:
   - **`g2me`:** the end-of-tile program first stores `0x600DE071` through s0/s1. Its PDS DMA already puts the target address there (`{target lo, hi, 2, 0}`). So **target word 0 = `0x600DE071` means the end-of-tile task ran.**
   - **`g2mc`:** the clear (background) program first stores `0x600DC1EA` to target word 1 (immediate address). Word 1 set means the ISP launched the background pixel task.
   - **`g2mb`:** both.
   - **`g2psg`:** the TA's TE_PSG = `0x00022000`, **the A8's value** (Orchard n102: "The TA `TE_PSG` word is `0x22000` (A9 `0x20000`)"). Ours has always been the A9's; this one is untested.

   **Reading the target after a marker shot:**

   | Target after the shot | Meaning |
   |---|---|
   | All clear colour | It renders: the markers were overwritten by the PBE |
   | Marker(s), rest sentinel | The programs ran but the PBE never wrote. The end-of-render problem is the PBE/emit side: the PBE state, the emit, or the output partitions |
   | All sentinel | No pixel task ran (or its store was lost). The problem is before the USC: the ISP→PDS launch, `EVENT_PIXEL_PDS_*`, or the PDS allocation |

   **Ranked after them:**
   - Mesa's 3D extras (restore/eot_resume; module, gated by a blob flag);
   - G5, a one-triangle TA (request 45's t2 design; a large build, worth it only if the markers show the ISP never launches pixel tasks for an empty scene);
   - m1.

   **(c) bit 14 then bit 3:** nothing in the decoded firmware waits on bit 14 before bit 3. Bit 14 is outside the event mask and only our wait's word 45 polls it. Whether the PBE is kicked by the ZLS finish is a hardware question: **unknown**.

   **Safe status reads at the stall:** none known beyond `0x130` and the registers `g2x` already reads. Use firmware memory and the markers instead.
4. **Compute: the cut-off is the firmware's own start→finish path (639 ticks, the same as an empty TA's 640), so it doesn't depend on the kernel.** The completion event the compute wait (`0x101`, then `0x4a0` bit 0) needs is there almost at once, and the finish routine tears the job down.

   **Why the blob matters** (inferred): with STATE+0 = 1, the compute start and finish routines each post a job record before going on. That means a ring write, a ring-full check and a timestamp read: firmware time between the CDM kick and the teardown. **More firmware time between kick and finish means more rounds:** 13 with records against 7–8 without. The graphics payload itself is probably irrelevant; shot C2 below separates the two.

   **No record field or start-op register sets a time budget.** The start loads `0x4c0`, `0x4c8`, `0x68`, `0x498`, `0x4b8`, `0x480`, the `0xe040` array, `0x4a8`/`0x4b0` and the kick `0x478`. c2 being neutral fits this.

   **The real fix has to make the completion event wait for the tasks.** Mesa's A8/A9 path ends every compute pass with a **separate fence kernel**: `is_fence`, `sd_type` PDS, `usc_target` ANY, 1×1×1, the device's compute fence PDS program, shareds deallocated. Then comes the stream terminate (`pvr_arch_compute_generate_fence`, called after the G5P end-pass hook). Our stream's K3/K4 tail is Apple's last two A8 records, and f1/f5/f6 (flush and fenced variants) were tried or built. **Whether the hook replaces Mesa's fence on the G5P path is unknown:** the hook body isn't in the context.

## 1. The 3D, step by step (t1, t2)

| Step | Evidence | State |
|---|---|---|
| work ring → pointer ring → CMD_WAIT | job record code `0xb` (TA stamp, 3D channel, 1) | done |
| 3D start op `0x25` | job record code 4; registers read back | done |
| ISP/ZLS over the tiles | EVENT_STATUS bit 14 | done |
| background pixel task (clear program) | none | **unknown → `g2mc`** |
| end-of-tile PDS → USC → emit | g2d (skipping it) changed nothing | **unknown → `g2me`** |
| PBE writes the target, then PIXELBE_END_RENDER (flag `0x8`) | target all sentinel; wait parked at word 26 | not done |

## 2. Compute (t4)

| Shot data | Rounds | STATE+0 | Graphics payload |
|---|---|---|---|
| shot 1 (g3a blob) | 13/12/1 | 1 | yes |
| shot 2 (g2dbg blob) | 12/13 | 1 | yes |
| shot 3 (plain) | 7/8/1 | 0 | no |
| job ring: start→finish | 639 ticks (compute), 640 (TA) | 1 | — |

**The stuck group at round 1** is the last 32-lane group dispatched. It had barely started at teardown, which fits a cut-off at a fixed point after the kick.

## 3. Batches

### Batch A, 3D (6 shots, kind g; each shot's compute job is plain `spin256prog`, STATE+0 = 1)

| # | Shot (blob) | Change | Expected / meaning |
|---|---|---|---|
| A1 | `g2psg_spin256prog` | TA TE_PSG `0x22000` | 3D stamp 1 = the TA's PSG was the cause; else as before |
| A2 | `g2mc_spin256prog` | clear-program marker | target word 1 = `0x600DC1EA`: background pixel tasks run |
| A3 | `g2me_spin256prog` | end-of-tile marker | target word 0 = `0x600DE071`: the end-of-tile task runs |
| A4 | `g2mb_spin256prog` | both markers | confirms A2/A3 in one target |
| A5 | `g2me_spin256prog` again | none | a repeat of A3, as a noise check on the marker reading |
| A6 | `g2dbg3_spin256prog` | STATE+0 = 3 (event records `0x103`) | **Last:** bit 1 takes a different path in the IRQ handler (hang risk). Lists which EVENT_STATUS bits the firmware latched during the 3D. |

**Order:** A1–A4 change only payload words (low risk: a store to the mapped target page). A6 goes last.

### Batch B, compute (6 shots, kind c, plain compute blob)

| # | Shot | Change | Expected / meaning |
|---|---|---|---|
| B1 | `spin256prog` | STATE+0 = 0 (= shot 3) | 7–8 rounds: noise check |
| B2 | `spin256prog_dbg` | STATE+0 = 1, no graphics | about 13 rounds = the debug posts, not the graphics, lengthen the window |
| B3 | `saxpy256_dbg` | STATE+0 = 1 | PASS; job ring start→finish about 640 ticks = independent of the kernel |
| B4 | `spin32_dbg` | STATE+0 = 1 | PASS; ticks as B3 |
| B5 | `spin256prog_pad` | module `useqpad` (blob-gated): 5 extra timestamp ops (`0x80000018` ×5 words) between the start's timestamp and `0x101` | rounds rise with the padding = the window is firmware path time (inferred model) |
| B6 | `spin256prog_dbg3` | STATE+0 = 3 | **Last** (hang risk): the event record for the compute's release (which EVENT_STATUS bit, how many ticks after start) |

**Then, only if B2–B5 confirm the model:** a fenced end of pass as Mesa emits it (a fence kernel record ahead of the terminate). Its words need Mesa's compute fence PDS program, which isn't in the context. It's listed as the next request's input.

## Not resolved

- How `0x201` maps to `0x8`.
- Where the engine block is (`g2ev`: 0 validated hits).
- Whether the ZLS finish kicks the PBE.
- Whether the G5P end-pass hook replaces Mesa's fence kernel.
- Mesa's compute fence PDS program words.
- What RGX `0x4000` (finish preamble) does.

## Files

- `t1-job-ring-multi-b.tsv`: the 9 job records of shots 1 and 2, decoded.
- `t2-3d-steps.tsv`.
- `t3-3d-variants.tsv`: ranked, with expected target words.
- `t4-compute.tsv`.
- `t5-batch-a.tsv` and `t6-batch-b.tsv`: the two 6-shot lists.
- `t7-module-changes.md`: `g2ev2` (unchecked hits), `useqpad` (blob-gated), and the Mesa 3D extras (blob-gated).
- `g2mark.py`: builds the variants from request 45's `g2-clear32.gfx`.
- `payloads/`: `g2me`, `g2mc`, `g2mb`, `g2psg` (`.gfx` and `.expect`; the `.expect` is the clear colour, and a marker word in place of it is the diagnostic reading).
- `SHA256SUMS`.
