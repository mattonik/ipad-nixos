# Request 83 result: the compute cut-off window in microseconds, what bounds a blit, and a drain to test

Offline only. Nothing touched the hardware, nothing was downloaded, and no fetched code was run.

## Sources

- **Firmware decode (fwdis):** `cm.dis` (timestamp op `0x18` at `0x80004fd8`, poll op `0xa` at `0x80005b50` and its retry path `0x80005e0c`, the op table at `0x80004924`) and `s0.dis` (job-record writer `0x10016c20`, timer correlation set-up `0x10020824`, governor update `0x10022b78`, the 64-bit helpers `0x10022fa4`/`0x10023534`, the governor's divide at `0x100163ec`).
- **Our code:** `j81-gpu.c` (`f3_job`, `f3_jn`, `f3_j1p`, `g2s`, the g3clk sampler), `j81_f3a_build.py` (perf table E2), `j81_kernel_library.py`, `j81_blit_library.py`.
- **Captures:** the research log (requests 47, 48, 53, 54, 63, batches CW, CW2, CW3, BL), `j81-f3a-4rounds-1/t1-job-ring-multi-b.tsv`.
- **Orchard:** `a10/COMPUTE.md`, `SHADERS.md`, `OPEN-PROBLEMS.md`, the iPod A8 capture notes `a8/M2-IOS-CAPTURE.md`, `pvr_apple_s8003.c` (`t7000_submit_compute`, `T7000_FW_TICKS_PER_US`), and `csbgen/rogue/cdm.xml` read on github.com/OrchardLinux/mesa.

## Tags

- **code**: our module, builder and libraries.
- **capture**: our hardware runs.
- **fwdis**: our firmware decode.
- **orchard**: Orchard's documents or source.
- **source**: Rogue cdm.xml.
- **inferred**: reasoning, not tested.

## Q1. The window in microseconds

**The firmware's tick is 24 MHz: 24 ticks per µs.** This is fwdis, and Orchard's A8 code agrees.

- **How the firmware gets its time:** the timestamp op and the job-record writer both read RGX TIMER `0x160`/`0x164`. They convert it as base + ((TIMER − TIMER base) × scale) >> 19, where scale = `0xc0000000` / MHz (seg0 `0x10020824`).
  - At init the MHz comes from config `+0x2a8`. On a governor change it comes from config `+0x2a4` + 4 × state (`0x10022b78`).
  - So 1 firmware tick = TIMER delta × 24 × 256 / MHz. TIMER counts at core clock / 256 (1.426 MHz at 365 MHz), and the output is in 24-MHz units.
  - The governor divides such times by 24 and then by 1000 to get ms (fwdis).
  - Orchard's A8 driver reads the same results as 24 ticks/µs, with 24000 and `0x5dbf` = 1 ms (orchard).
- **Cross-checks:**
  - Our empty TA job is 606–640 ticks (25–27 µs), the same as Orchard's iPod A8 at 25–31 µs.
  - The record times are plausible uptimes at 24 MHz: 61.3 s for the first job, 70.0 s for the next shot.
  - The CW host sampler bounds the GPU clock to at most 426 MHz, which fits perf state 1 = 365 MHz (capture, inferred).
- **The numbers** (the window values are inferred):

| Item | Duration |
|---|---|
| Unpadded start→finish (639–656 ticks) | **26.6–27.3 µs** |
| One pad op (1.43 spin256prog rounds) | **1.6–2.7 µs** (38–65 ticks) |
| Pad 50 | **0.11–0.16 ms** |
| Pad 300 | **0.5–0.84 ms** |
| Pad 400 (the module's maximum) | 0.67–1.1 ms |
| Pad 1000 | 1.6–2.7 ms (needs a bigger relocation area) |

- **The useqwait poll:** a tight spin on the RGX read with an abort check. It never yields (`0x80005e0c` → `0x80009f74`).
  - It is worth about 200–250 pad ops, so **about 0.3–0.7 ms**.
  - **useqwait + pad 50 ≈ 0.4–0.85 ms** (capture: CW2, CW3; inferred).
  - Whether the poll is a fixed delay or depends on the work is **unknown**. J1 decides it.
- **The window was measured with STATE+0 = 1.** STATE+0 = 0 removes about 8–13 µs at the base.

## Q2. What bounds the work that finishes (all inferred)

**The two delays sit in different places, and that matters (code):**
- the pads run **before** the `0x101` wait, so they overlap the CDM's issue;
- the useqwait runs **after** it, so it counts from the end of issue.

**What each job type needs to fit:**
- **Multi-wave job:** the CDM cannot finish issuing while the USCs are full. So "end of issue" comes when the last wave starts, and only the **last wave** has to fit inside the post-issue time: max(0, N·p − t_issue) + t_post.
- **Single-wave job** (spin256prog, 8 groups): the whole kernel has to fit. That is what the measurements so far tested.

**Time per job:** T_job ≈ T_launch + ⌈H / C⌉ × T_wave.
- **C:** about 16 rows per wave (8 clusters × 2 WGs of 256 lanes, with a residency cap of 512 per cluster).
- **T_wave:** max(instructions × ~10 cycles / 365 MHz + K × t_store, bytes per wave / ~10 GB/s).
- **t_store:** about 1–1.7 µs per store in a latency-bound task: spin256prog runs 1.1–1.8 µs per round, spin4096 under 0.2 µs.

**The blit shapes:**
- **Fill** (256 lanes × 6 px, a full row): 10–12 µs per 16-row wave. That is 0.6–0.75 µs per row, and 1.3–1.5 ms for a full frame, close to the bandwidth floor.
- **Blend:** 36–54 µs per wave, 2.3–3.4 µs per row, 4.6–7 ms for a full frame.

**Rows per job:**

| Window | Fill, if the whole job must fit | Blend, if the whole job must fit | Last-wave model |
|---|---|---|---|
| Pad 50 | 140–270 | 30–80 | pads alone fail once the issue outlasts them |
| Pad 300 | 680–1400 | 150–420 | pads alone fail once the issue outlasts them |
| Pad 1000 | 2048 (the full frame) | 470–1350 | pads alone fail once the issue outlasts them |
| useqwait + pad 50 | 600–1580 | 130–475 | **any height**: a 10–54 µs wave is far below a 0.3–0.7 ms useqwait |

**Clusters:** more clusters shorten the wave count, not the wave. Fill is already near memory bandwidth.

## Q3. A real drain

**On the A8X, the kext adds no drain** (fwdis, code from requests 31 and 63):
- it emits our 39 microsequence words;
- the finish stops the CDM: `0x4000` = 1, `0x688` = 4 and a spin on it, MCU fence `0x1740`/`0x1720`, SLC flush `0x3818` = 8 with a poll of `0x3820` bit 2, then the stamp once `0x4a0` bit 1 is clear;
- the A8X Metal driver's stream tail is **unknown**.

**Apple's A8 (iOS 12, iPod capture) ends a pass with three records before the terminate** (orchard; t2 has the words):
- **K2:** `00040008`, data | `0xa`. A DMA of 2 data units with 1 common chunk, and a USC program. Its contents were not captured.
- **K3:** `00000004`, data | `0xa`. The empty USC task, on all clusters.
- **K4:** `00000007`, data | `4`. A fenced, any-cluster, PDS-only DOUTC task.

**We run only K3 and K4.**
- **Rogue has no "wait for all tasks" record.** Its only mechanism is the fence bit plus a DOUTC (source: cdm.xml).
- **Type-3 blocks are Apple's A10 form.** Orchard's A9 tail, with its fence blocks, locked the A8 up, and so did a fence bit on a kernel record (orchard).

**New finding (code):** request 47's f1 flush test was malformed.
- Its K0 `0x00040004` loads 1 data unit, but its DOUTU (`f4000202`) reads data dwords 4–5.
- Apple's K2 uses 2 units (`0x40008`). So f1 is not evidence against K2.

**Exact words.** Only the 29-word baseline is proven; **everything else is a proposal to test**.

**Proven 29-word stream** (code, capture):
- `00040008 00000182 000001c0 0 0 0 40000000`
- `00042106 000001e0 00000200 <groups−1> 0 0 03fc0000`
- `00000004 0000010a 00000120 0 0 0 40000000`
- `00000007 00000144 00000160 0 0 0 40000000`
- `80000000`

**D0** (proposal, still 29 words):
- The K3 slot becomes `00040008 0000009a 000000b0 0 0 0 40000000`.
- The image is request 47's: data at `+0x090`, code `f0020000 f4000202 d3000000` at `+0x0b0`, source `{0x40, 0x10, 0, 0}` at `+0x0c0`, and the USC flush program at `+0x2a0`.

**D4** (proposal): stream word 21 = `00000005`, a fence acknowledged from all clusters instead of any.
- Why it might help (inferred): an any-cluster ack can come back before the busy clusters are done.

**D1** (proposal; uses the documented STREAM_LINK, but untested on J81):
- Stream words 14–15 become `40000003 00000c00`, a link to GPU VA `0x3_00000c00`.
- At image `+0xc00`, the continuation (22 words):
  - `00040008 00000c8a 00000ca0 0 0 0 40000000`
  - `00000004 0000010a 00000120 0 0 0 40000000`
  - `00000007 00000144 00000160 0 0 0 40000000`
  - `80000000`
- Flush data at `+0xc80`: `00000cb0 00000003 90000004 0 00000cc0 00000010 0 0`.
- Flush code at `+0xca0`, the source at `+0xcb0`, and the USC flush program at `+0xcc0`.
- **No module change, if STREAM_LINK works.** Otherwise D2: raise the stream cap from `0x80` to `0x100` with a J2P2 layout (about 10 lines) and use 36 words in line.
- K2's real A8 USC code is **unknown**. We use the A9 flush program in its place.

## Q4. A cheap budget measurement (t3)

1. **J1 (first, no module change):**
   - saxpy256 with STATE+0 = 1 under pad 0 / 50 / 300 / 400, useqwait, and useqwait + pad 50;
   - read the job ring with `g2s` ×13 (code 7 → 8 timestamps, ÷ 24 = µs). This gives p and the useqwait time in µs;
   - repeat useqwait with spin256prog and spin4096. The same wait time = a delay; a growing one = a gate.
2. **J3 blfillrep (no module change):**
   - 4R WGs × 256 lanes, WG g stores g >> 2 into quarter (g & 3) of the output page;
   - R = 16, 256, 2048 under pad 50, useqwait, and useqwait + pad 50;
   - count the words that equal R − 1.

**The decision:**
- **The model predicts:** pad 50 alone passes at R = 16 and fails at R = 2048, and useqwait passes at every R.
- **If that holds:** poll with useqwait and blit **one job per frame**. Splitting buys nothing, and the drain is a later clean-up.
- **If useqwait fails at large R:** the budget is the whole job. Then build the drain (D0 → D4 → D1), or split jobs below the failing R.

## Q5. Job splitting (only if J3 says so)

**Cheapest loop:**
- a new in-module step that reuses job 1's payload;
- per band, it patches KERNEL3 (stream word 10) and the dst constant;
- it uses seq k, ring slot (k − 1) % 16, and host watermark k % 16;
- it acknowledges the event ring every job (255 unacknowledged events stall the firmware: orchard);
- it lifts `f3_job`'s k ≤ 4 and blob-page copy.

**Per-job overhead:**
- **Firmware:** 27 µs, plus about 0.1–0.16 ms for pad 50 or 0.3–0.7 ms for useqwait (inferred). Firmware self-park between jobs adds about 435 µs (orchard).
- **Host build:** tens of µs (the 16 KiB memsets and sentinel fill can go for blits).
- **Poll:** `msleep(1)` sleeps at least 1 ms, often 1–2 jiffies. Polling the stamp `+0x944` with `usleep_range(10, 50)` or `read_poll_timeout` (Orchard: 20 µs) cuts that to tens of µs.
- **Interrupt:** the firmware-to-host AIC line (138), as Orchard retires jobs (orchard; untested here).

**Verdict:** at about 0.5–1 ms per job, 10 bands cost 5–10 ms against 1.4 ms of fill work. **Split only if J3 forces it.**

## Not verified / unknown

- **Whether useqwait is a delay or a gate, and its exact duration.** J1 measures it.
- **The issue-stall (last-wave) model.** J3 tests it.
- **Store latency, residency per cluster and the launch rate.** These are inferred.
- **The A8X Metal stream tail and K2's A8 program.**
- **Whether STREAM_LINK works on J81, and what W+0x214/W+0x23c (c3b) do with a linked stream.**
- **The pad cost with STATE+0 = 0.**

## Files

- `RESULT.md`
- `t1-window-model.tsv`: numbers with derivations and tags.
- `t2-end-of-pass-sequences.tsv`: Apple A8X kext and firmware, Apple A8 iOS 12, Orchard A8, A9, A10, Rogue encodings, ours.
- `t3-ranked-experiments.tsv`: J1, J3, J2, D0, D4, D1, J4, D3, J5.
