# Research request 48 result: a running kernel is cut off

Offline only; nothing touched the hardware and no fetched code was run.

## Sources

- **The context:** runs 130 and 131, module h78, the library.
- **Our 19H394 firmware decode:** core memory and seg0 (fwdis).
- **Mesa's `rogue/cr.xml`** field docs, through our packer from request 45 (orchard-mesa).
- **Orchard's notes**, from earlier requests (orchard).

## Tags

- **capture**.
- **code**.
- **fwdis**.
- **orchard-mesa**.
- **inferred**.

## What the cut-off is (t1)

### The leading reading: the CDM context-stores the running compute tasks, and our store and resume programs are HALTs

The kernel is cut off, not stuck. Request 47's spin256early marker shows it starts and stores through the normal path, and straight-line kernels (matu4, matmul16u) fail with no loop to get stuck in. What the firmware does around a compute job:

1. **Every compute start loads the CDM's context-store program registers.** The start op (`0x32` → `0x80007290` → `0x10018dac`) writes RGX `0x4a8` (u64) and `0x4b0` from the record's work area at W+0x21c/0x220/0x224.
   - By Rogue's register order these are **CDM_CONTEXT_PDS0/1**: "the PDS task data to produce the Store/Load PDS program task" (`cr.xml`). The addresses are inferred; the fields are the XML's.
2. **The firmware has a context-store request,** seg0 `0x10018e34`:
   - it loads `0x4a8`/`0x4b0` from W+0x23c..0x244;
   - writes RGX `0x490` = 1;
   - and polls it.

   The compute start calls it when the work area's first word is non-zero. A second CDM trigger writes `0x488` = 1 from a data-master-2 handler (seg0 `0x10002fc4`). Its meaning is unknown.
3. **The finish waits on RGX `0x4a0` bit 1** (request 47). By Rogue's layout that is CDM_CONTEXT_STORE_STATUS, bit 1 "need resume" (inferred).
4. **Our module fills both program slots with the payload's PDS program, a lone HALT:**
   - **store** at W+0x21c with descriptor W+0x224;
   - **resume** at W+0x22c with descriptor W+0x234;
   - the descriptor is `0x00900004` = data_size 2, unified_size 4, common_shared, with **no `fence`, no `usc_seq_dep` and no `pds_seq_dep`**.

**So when the CDM context-stores the job, each running task is "saved" by a HALT, which saves nothing, and "resumed" by a HALT.** The early store survives; the rest of the kernel is gone; nothing faults; the job completes. **What triggers the store** (a timeslice, the CDM's end of pass, or something else) **is unknown:** no timer path into `0x10018e34` or `0x488` was traced.

**Alternatives:**
- **(b) stuck in the loop:** ruled out for straight lines, and unlikely for spin256, whose loop words pass with 5 rounds.
- **(c) a fixed USC time limit:** possible; step 1 measures it.

## The ladder (t2)

One boot each, in this order.

| Step | Payload | Tells |
|---|---|---|
| 1 | **`spin256prog`** | a progress store (rounds done) at C[256+g] every round: **how far the kernel gets.** The same count in every lane means a budget; 256 with no sum means only the end is lost |
| 2 | **`spin256q1`** | the descriptor at W+0x244 → `0x10900004` (**`usc_seq_dep`**). PASS: the store/terminate task was cutting the kernel off, and this is the fix |
| 3 | `spin256q2` | `0x30900004` (`pds_seq_dep` + `usc_seq_dep`) |
| 4 | `spin256q3` | `0x00900005` (`fence`) |
| 5 | `spin32`, then `spin16`/`spin64`, `spin8`, `spin128` | binary search on the round count (5 pass, 256 fail) |
| 6 | `line200`, then `line100`/`line380`, `line50` | N adds in a straight line, no jump: instructions/time against jumps |
| 7 | `line360early` | the marker test on a straight line |
| 8 | `spin256g32` | 32 workgroups: do early-dispatched groups finish? |

- Steps 2–4 change **only the payload's `w244` line.** The module writes that word to W+0x224, +0x234 and +0x244, so **no module change** is needed.
- Request 47's `spin256f2`–`f4` remain untested. `f1`, the flush task, did not help (run 130).

## Fixes, ranked (t3)

1. **Make the store/terminate task wait for the USC:** `usc_seq_dep` (and `pds_seq_dep`, `fence`) in the descriptor. `cr.xml` documents these as the sequential-dependency and fence controls of exactly this PDS task. Steps 2–4.
2. **A real context store and resume program**, so a stored kernel continues as on iOS. This needs the A8's store/resume program words (not in the files) and a context state buffer (W+0x60). Large; last.
3. **Keep kernels short:** request 46's 16-job matmul, with its module change.
4. **Request 47's untested tails.**

**If step 2 passes,** set `w244` to `0x10900004` in every payload, the library's default, after one short regression (saxpy256). Then rerun matk3, matu4, matmul16u and matmul16.

## Graphics (task 5)

- **Render jobs use their own completion.** TA and 3D finish on their own events (TA finished, PIXELBE end of render), and the records carry their own resume words: the A9 3D record's `eot_resume`/`restore`, and the A10's 3D context resume op. That machinery is separate from the CDM's context store.
- **Unknown:** whether long pixel or vertex shaders are cut off the same way. The clear programs are a few instructions, so G1–G3 are not at risk.
- **If they are,** the counterpart is the 3D record's resume/restore words. Today the G2/G3 payloads leave them 0.

## Generation

- **The earlier tests regenerate byte-identical:** all 101 from request 47, and the context's payloads.
- **116 tests in all**, every one emulating to MATCH; `mmj01`–`mmj15` match in a chain.
- **New:** `spin256prog`, `spin8`/`16`/`32`/`64`/`128`, `line50`/`100`/`200`/`380`, `line360early`, `spin256q1`/`q2`/`q3`, `spin256g32`.
- **Library change:** a test's `w244` key sets the payload's descriptor word. The default `0x00900004` is unchanged.

## Files

- `t1-cutoff-evidence.tsv`: the firmware and module facts, with status.
- `t2-ladder.tsv`: the ladder.
- `t3-fixes.tsv`: the fixes, ranked.
- `j81_kernel_library.py`: with `k_spin_prog`, `k_line`, `k_spin_1buf` and the `w244` override.
- `emu.py`, `emu_count.py`.
- `kernels/`, `payloads/`: the new tests.
- `SHA256SUMS`.
