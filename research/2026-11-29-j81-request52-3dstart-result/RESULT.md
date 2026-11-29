# Research request 52 result: the 3D job does start; the trace we read can't show jobs; compute c3 before c2

Offline only. Nothing touched the hardware, and no fetched code was run.

## Sources

- **The context:** the four `g2c-*` logs (module h82), the research log up to run 143, and the results of requests 49–51.
- **Our 19H394 firmware decode** (fwdis):
  - the microsequence runner (core memory `0x80004738`) and its op-1 yield;
  - the compute start and finish routines (`0x80007290`, `0x80007408`);
  - the event dispatcher (seg0 `0x100037b0`, reached through `0x80009970`);
  - both trace post routines (seg0 `0x1000e61c` and `0x10016c20`);
  - the boot-argument read (seg0 `0x10000a50` → `0x10003c80`).
- **Orchard Linux `9d08503bd9`** (`pvr_apple_s8003.c`): the A9 and A8 render and compute submissions, and the A8 work-ring entry.
- **Orchard's GPU notes:** `a8/n102/BRINGUP.md` and `a8/n102/A8X.md`.

## Tags

- **code**.
- **fwdis**.
- **orchard**.
- **capture**.
- **inferred**.

## Short answer

1. **The 3D job starts.** Its start op (`0x25`) ran: after the hang, `g2x` read back our record's words in `0xf18`, `0x618`–`0x628`, the BGRND registers and the PBE pair `0x1510`/`0x1550` (request 49; the same values in this run's `mKs`). Only the 3D start loads those. Every gate before it passed:
   - the work-ring entry;
   - the pointer-ring pair;
   - the CMD_WAIT compare on the TA stamp;
   - the dependency object;
   - the slot and the PM fields.

   **The job is stuck inside its wait.**
2. **The trace we read can never show a job.** The firmware posts job records (compute start code 7, finish code 8; the 3D ops by analogy) and event records (`0x103`) only when the **debug-flag word, our STATE block's word 0** (heap `0x24000`, the firmware's second boot argument), has bit 0 (jobs) or bit 1 (events) set. Ours is 0. Those records go to the ring at **ROOT `+0x30`/`+0x34`**, not the `+0x38` ring that `g2t` reads. The `+0x38` ring gets only the governor's paired posts. **So "no start record" says nothing about the 3D** (fwdis).
3. **The ring stride is right (36 bytes).** In `g2d_line380` two code-4 records sit in adjacent slots. The empty slots are **code-0 posts** (seg0 `0x10008558`, the governor's second post): that code writes only words 7–8, here both zero (fwdis + capture).
4. **EVENT_STATUS `0x4000` comes from the 3D render.** G1 (TA only) ended at 0. Bit 14 (ZLS finished, by Rogue's layout) is outside the firmware's event mask `0x83ec`, so only our wait would clear it, at its step 10 (poll `0x130` bit 14, then the clear). **That step was never reached:** the job is stuck at step 1 (the `0x201` event flag) or at steps 3–6 (the `0x8388` selector writes and the `0x1040` polls).
5. **A new read-only probe decides which step.** On a yield, the runner saves its current word pointer into its context slot (`ctx + 0x68 + 0x28·slot`) and the awaited flag mask into `ctx + 0xc`. A heap scan for a word inside our 84-word 3D microsequence finds the step, if the runner's contexts live in host-visible memory (unknown; the TA microsequence is the control).
6. **Compute:** **c3a (W+0x224 = W+0x234 = 0) is the first change to try.** W+0x224 sits inside the block the compute start loads into RGX `0x4a8`/`0x4b0` (CDM context-store program and descriptor, by Rogue's order) on every job. Mesa has 0 there; ours is the kernel's `0x00900004`. Our wait also ends on `0x4a0` bit 0 (context-store COMPLETE, by Rogue's order). A store at job end, running a live store program, would stop the running tasks: that fits "a fixed time from the job's start". c3b (terminate addresses) is next, then c2 (the state buffer; about 20 lines).

## 1. The 3D lane entry and what gates a start (t1)

The 3D path, in order:
1. The work ring `{1, channel, end 2}`.
2. The pointer ring `[cmd, W]` up to the host watermark `ch + 0x140` = 2.
3. The command `{4, TA ch + 0x1844, 1, 1}`.
4. The record and the microsequence.
5. The start op `0x25`.

**Everything up to the start op passed:** the start op is the only writer of the registers we read back.

**The CMD_WAIT is correct.** Orchard's A9 and A8 paths both wait at the TA channel's `+0x1844` (`S8003_CH_STAMP + 4`) for the TA's job number. Word 3 is `seq & 0x7fffffff` on the A9 and the 3D's own number on the A8; both are 1 for our first job. The address uses the same `0xc0…` heap form as every other fwaddr we pass.

**Also checked against Orchard:**
- **The channel init is word for word `s8003_channel_init`:** `+0`/`+4`/`+8`, `+0xc` = 4, `+0x18` = ~0, entries 16, the dependency at `+0x1900`.
- **One known difference, low rank:** Apple's A8 work-ring entry for a render channel has **1 in its fourth word** (`t7000_publish`, "P5b"). Ours is 0 for both TA and 3D. The TA works with 0, and J81 takes the A9's channel layout, so this is unlikely to be the cause. It is listed in t1 as a fallback.

## 2. Where the 3D is stuck (t2)

Our 84-word 3D microsequence, by word index from `ch + 0xd00`:

| Words | Content |
|---|---|
| 0–20 | start `0x25` |
| 21–25 | timestamp |
| **26** | **`0x201`**: wait for event flag 2 |
| 27–28 | clear EVENT bit 4 |
| 29–30 | `0x8388` ← 0 |
| **31–33** | **poll `0x1040` & 0x1f** |
| 34–35 | `0x8388` ← 1 |
| **36–38** | **poll `0x1040` & 0x1f** |
| 39 | read `0xf48` |
| 40–44 | ops `0x15`/`0x14`/`0x1f` |
| **45–47** | **poll `0x130` bit 14** |
| 48–49 | clear bit 14 |
| 50–59 | the `0x8388`/`0x1040` & 8 pair again |
| 60–64 | timestamp |
| 65–82 | finish `0x26` |
| 83 | end |

**What the runner does:**
- **Op 1:** if the flag word has all the requested bits, it clears them and goes on. Otherwise it stores the awaited mask at `ctx + 0xc` and the word pointer in the slot, and yields.
- **Polls** (handler `0x80005c58` and others) spin in place through seg0 `0x1000cb54`; whether a spin saves the pointer is unknown.

**So a pointer at word 26 with a non-zero `ctx + 0xc` means the end-of-render event never came.** Word 26 with `ctx + 0xc` = 0 means op 1 passed and a later poll spins (the slot keeps the last yield's pointer).

**The A8X selector:**
- Orchard's static A8X comparison: "One A8X-only builder writes register `0x8238` (0, then 1)". That is the shape of our wait's selector pairs.
- J81's own pipe loops use `0x8238` (seg0 `0x10018bf4`, `0x10018cb4`).
- **So if the probe shows words 31–38 or 52–59, m2 (`0x8238` for `0x8388`) is the fix to try.**

## 3. The trace (t3)

| Ring | ROOT offset | Who posts | Seen |
|---|---|---|---|
| R36 | `+0x38`/`+0x3c` (256 × 36 bytes) | The governor (code 4 at seg0 `0x1000f030`/`0x1000fd20`, code 0 at `0x10008558`), and codes 1, 2, 3, 7 at seg0 `0x1001b9ec`/`be0c`/`c03c`, `0x1000b620`, `0x1001bfb0`, `0x1000cef4`. Code 2 is gated by bit 2 of the same word. | Codes 4 and 0 only |
| "FWTRACE" (the module's "stats") | `+0x30`/`+0x34` | Job posts (seg0 `0x10016c20`, through core-memory stub `0x80009ec4`) when STATE+0 bit 0 is set: compute start code 7, compute finish code 8. Event posts (`0x103`) from the event handler when bit 1 is set. | Never posted: STATE+0 = 0 (`mKh` ring 1 = 0/0) |

**The debug-flag word:** the firmware copies STATE `+0` into its engine block `+0x170` at boot (seg0 `0x10001334` and `0x10003eb4`); the compute ops test bit 0 there. Our builder writes STATE only at `+0x24`, `+0x30`, `+0x1028`… so word 0 is 0.

**What setting it costs:**
- every compute and 3D start or finish adds one record to the `+0x30` ring, which `f3_drain` already returns (k = 1);
- with bit 1, one record per handled event.

**Risk:** a full ring stalls the firmware (request 38), so drain it as now. The `+0x30` record layout is unknown (word 0 = 5 is written first), so the first dump takes raw words from the buffer's start (the ring has never been posted to).

## 4. Compute c2 or c3, and the other W fields (t4)

**c1 neutral (rounds 8/7/1) rules out RGX `0x4c0` as the limit.**

**Ranked by what the firmware loads on every job:**
1. **c3a: W+0x224 and W+0x234 = 0** (store1/resume1; Mesa 0, ours `0x00900004`).
   - **Why first:** W+0x21c..0x224 is the block the compute start loads into `0x4a8`/`0x4b0` (request 48, fwdis). Our wait's `0x004a000a 1 1` ends the job on `0x4a0` bit 0.
   - **Reading:** a context store at job end running our armed store program would stop the live tasks, and later stores are lost. This fits the early marker landing and the sum missing (inferred).
   - **Size:** 2 lines.
   - **Result:** PASS = `spin256prog` all 8 rounds in every lane, with the sums. A FAIL with the same pattern rules it out.
2. **c3b: W+0x214 = W+0x23c = stream VA + length − 4** (the terminate word).
   - The start op doesn't load these words directly (fwdis, partial); they are likely read on a store or terminate. 2 lines.
3. **c2: a 0x8000-byte context state buffer** at W+0x60/+0x20c (+ `0x6020`), and W+0x1ec + 8i = buffer + 4i.
   - **About 20 lines** (allocation plus a VM map). It matters only if a store happens, so try it after c3a.

**The other differences from Apple's A8 compute record and microsequence** (Orchard `t7000_submit_compute`, "word for word as Apple's"):
- **Start args [5] and [6] = k**, the stamp's previous value. J81 passes arg 5 with the slot to `0x8000a134`. Ours are 0, which equals k for the first job only. **Set them to seq − 1 for multi-job runs.**
- **Start arg [9] and finish arg [4] = 1** on the A8. J81's routines don't read those words (fwdis), so they don't matter.
- **The A8X's "W+0x20 = 0xff" word** (Orchard A8X note, A8 offsets) is the A9's W+0x18, our cluster mask, already 0xff.
- **The A8 terminate descriptor `0x00900004`** is at W+0x24c on the A8. Ours is at W+0x244: same value, A9 offset.

**No other W field differs from Mesa's in a register the start loads.**

## 5. Module changes and the next five boots (t5, t6)

**Module h83 = h82 + four changes:**
- **`dbg`:** in the builder, STATE+0 = 1 (1 line).
- **`g2s`:** read only. The ROOT+0x30 ring's producer and its first 64 words, 8 per step (about 25 lines).
- **`g2pc`:** read only. A heap scan for 3D and TA microsequence word pointers, with the awaited mask (about 35 lines).
- **`c3a`:** 2 lines.

| Boot | Module | Compute | 3D | What it tells |
|---|---|---|---|---|
| 1 | h83 (`dbg` + `g2s` + `g2pc` + c3a) | `spin256prog` | g2-clear32, `g2pc` at 5 ms and again after `g2p` | Compute: PASS = c3a is the fix. 3D: the stuck word index and awaited mask. `g2s`: the job records; does a 3D finish or wait record appear? |
| 2 | Pointer at the `0x1040` polls: + m2. Pointer at word 26 with a mask: STATE+0 = 3 (event records) and Mesa's 3D extras. | c3a failed: + c3b | g2-clear32 | Which event the 3D waits for, or whether `0x8238` releases it |
| 3 | + c2 if c3a/c3b failed | `spin256prog` | Boot 2's branch, second half | — |
| 4 | — | `spin256g32prog` with the best record | m1 (Orchard's A8 wait) if still stuck | The time-limit shape |
| 5 | — | `matmul16`, `mandel32` | m2 + m1 together | First real workloads |

**Nothing in this round needs a new payload or `.gfx`.** Boots 1–3 use the existing `spin256prog` and `g2-clear32`, and `spin256g32prog` is from request 51.

## Not resolved

- **Whether the runner contexts (`[A1GbP+264]`, 4 × `0x2e8`) are in host-visible memory.** If `g2pc` finds no hit, they are in META core memory, and only the `+0x30` job and event records remain.
- **Whether a spinning poll stores its pointer.**
- **Which event sets the 3D's flag 2:** the event dispatcher sends source 3 to the 3D runner, but the flag setter isn't decoded.
- **The `+0x30` record layout.**
- **The names of R36 codes 1, 2, 3 and 7.**
- **What exactly ends a compute job at the cut-off:** c3a tests the leading reading.

## Files

- `t1-3d-gates.tsv`: each gate before the 3D start, our words, its status.
- `t2-3d-useq-steps.tsv`: word index → step, and what a `g2pc` hit there means.
- `t3-trace-rings.tsv`: rings, codes, call sites, gating.
- `t4-compute-fields.tsv`: c3a/c3b/c2 and the A8 differences, ranked.
- `t5-next-boots.tsv`.
- `t6-module-changes.md`: `dbg`, `g2s`, `g2pc` and c3a/c3b as code sketches, with labels and m2sel numbers.
- `SHA256SUMS`.
