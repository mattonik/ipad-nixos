# Research request 53 result: flag `0x8` is the end-of-render event; whether it arrived is now readable

Offline only. Nothing touched the hardware, and no fetched code was run.

## Sources

- **The context:** run `g2dbg_spin256prog-a` (module h83; `g2pc`, `g2s`, `g2x`) and the research log up to run 145.
- **Our 19H394 firmware decode** (fwdis):
  - the event-mask store (seg0 `0x10020938`–`0x10020944`);
  - the IRQ event handler (core memory `0x80009970`) and the event dispatcher (seg0 `0x100037b0`);
  - the microsequence runner and its op-1 yield (request 52);
  - the compute start and finish routines.
- **Orchard Linux `9d08503bd9`:** `t7000_fill_3d`, `t7000_3d_wait` and `s8003_publish`.
- **Orchard Mesa `7df85604e5`:** `pvr_arch_g5p.c`, the A8 end of tile, lines 1183–1240.
- **Orchard's A8 notes:** `n102/SHADERS.md`, `MEMORY.md` and `BRINGUP.md` (from request 51's context).

## Tags

- **fwdis**.
- **capture**.
- **orchard**.
- **orchard-mesa**.
- **inferred**.

## Short answer

1. **Flag `0x8` is EVENT_STATUS bit 3, PIXELBE_END_RENDER** (Rogue layout; inferred, strong). The firmware stores its event mask `0x83ec` at `[A1GbP+100] + 0x2b8` (fwdis, seg0 `0x10020944`). On every GPU interrupt the IRQ handler ORs `EVENT_STATUS & mask` into the pending word next to it at `+0x2bc` (core memory `0x80009a44`–`0x80009a6c`). The dispatcher then clears only the bits it handles itself (TA side: `0x80`, `0x40`; `0x200`; `0x8000`). The bits it leaves are what op 1 waits for and consumes. **Bit 3 is in the mask, so a PBE end-of-render would be latched and consumed,** and EVENT_STATUS would never show it.

   The step from the op word `0x201` to the mask `0x8` sits in an instruction our disassembler can't decode. That mapping is from your runtime reading (`[ctx+0xc]` = 8). Which interrupt source (2 or 3) carries the 3D event is unknown. The 3D runner is re-run from dispatcher case 3.
2. **Two cases remain, and one read separates them:**
   - **the PBE never raised end-of-render:** ZLS finished (bit 14, outside the mask, still set), but the end-of-tile emit never completed;
   - **the event came but the 3D runner was never re-run.**

   **New read-only step `g2ev`:** find the event-mask word `0x000083ec` in the heap. The runner contexts are in the heap (`g2pc` found them at `0x177c8`), so the engine block probably is too. Validate the hit with the debug-flag copy at `+0x170` (= STATE+0), then read the pending word at `+0x2bc`. **Bit 3 set → the event came; bit 3 clear → it never came.** No GPU register is read. Then **`g2kick`**: a second `0x11` doorbell (Orchard: a doorbell for an entry the firmware has taken adds no work), and `g2pc`/`g2p` again.
3. **If end-of-render never came:**
   - **Not the cause, already as Apple/Orchard:**
     - our end-of-tile program (Apple's A8 `1e010070`, through Mesa's A8 path);
     - its 4-dword DMA `{target, 2, 0}`;
     - INFO `0x202`;
     - empty-rectangle PBE words for targets 1–7;
     - ISP_CTL bit 17 (process empty tiles: Orchard's A8 clears are empty TA + 3D, and they work).
   - **The cheapest new change: `g3a`** (new): request 45's `g3-clear64` with **Apple's one captured A8 pass shape**, one 64×64 BGRA8 twiddled target, PBE `0x0200000168800000`/`0x6000003f6000003f`. Mesa's A8 path refuses anything else ("only that pass shape is captured"). `g3-clear64` itself is the same target but linear (`0x0200007c68800000`/`0x0000003f0000003f`), and neither has run.
   - Then Mesa's 3D extras (restore, eot_resume; module), then a one-triangle TA (G5; request 45's t2 design, not built).
4. **Compute:** the new job records time the compute job at **640 ticks** start→finish, and the TA at **623**. Both are close to the firmware's own path through start, wait and finish. **So the compute's completion event arrives almost at once, whatever the kernel's length, and the finish ends the job** (its preamble writes RGX `0x4000` = 1 among others). That is the "fixed time" (inferred).
   - **c3a's 13 rounds (against 8) is one sample.** Rounds per tick across runs will tell clock noise from a real gain; `g2s` gives the ticks.
   - **No start-op register is a time budget:** the start loads `0x4c0`, `0x4c8`, `0x68`, `0x498`, `0x4b8`, `0x480`, the `0xe040` array, `0x4a8`/`0x4b0` and the kick `0x478`.
   - Keep c3b, then c2.

## 1. The flag (t1)

| Fact | Where | Tag |
|---|---|---|
| `[A1GbP+100] + 0x2b8` = `0x83ec` (bits 2, 3, 5–9, 15) | seg0 `0x10020938`/`0x10020944` | fwdis |
| The pending word `+0x2bc` \|= EVENT_STATUS & mask, copied to `[A1GbP+36] + 0x138` | core memory `0x80009a44`–`0x80009a94` | fwdis |
| The dispatcher (sources 0–4) clears the bits it handles: source 0 `0x80`, `0x40`; source 2 `0x8000`; source 4 `0x200`. Source 1 does nothing; source 3 re-runs the microsequence runner. | seg0 `0x100037b0`, the table at `0x100037e8` | fwdis |
| Op 1 needs all its mask bits in the flag word, clears them and goes on; otherwise it saves its mask at `ctx+0xc` and yields | core memory `0x80005ba4`, `0x80006620` | fwdis |
| 3D mask = `0x8` | `g2pc` scan 2 | capture |
| `0x8` = PIXELBE_END_RENDER | Rogue's EVENT_STATUS layout; the 3D's natural end event | inferred |
| ZLS_FINISHED (`0x4000`) is outside the mask, so it is still visible | `g2x` | capture |

**Not decoded:**
- how `0x201` becomes `0x8` (the TA's `0x801` and the compute's `0x101` would cross-check it);
- whether the runner's flag word (`[A1GbP+104]`) is the pending word itself. `g2ev` plus the kick answers it in practice.

## 2. The job records (t2)

**The ROOT `+0x30` ring has 44-byte (11-word) records:**
- words 0–3: `{5, timestamp, 0x10, 1 (or an object)}`;
- word 6: the channel or object;
- word 7: the code.

| # | Timestamp | Object | Code | Reading |
|---|---|---|---|---|
| 0 | `865d4a7a` | compute ch `c0130000` | 7 | compute start |
| 1 | `865d4cfa` (+640) | compute ch | 8 | compute finish |
| 2 | `865d5661` | `c0130944` (compute stamp), 1 | `0xe` | stamp written |
| 3 | `876a8de5` | PM set `c0148000`, `0x40` | `0xf` | PM load |
| 4 | `876a9aea` | TA ch `c0140000` | 0 | TA start |
| 5 | `876a9d59` (+623) | TA ch | 1 | TA finish |
| 6 | `876aa832` | ? | ? | cut off |
| 7, 8 | — | — | — | not dumped |

**The dump ended at word 70; producer = 9 means records 6–8 exist.** The 3D's records (likely codes 2 and 3, by the TA/compute pattern) are probably among them. **So "no 3D record" is not shown yet:** extend `g2s` to 12 calls (99 words).

## 3. 3D variants, ranked (t3)

| Rank | Variant | Type | One change | PASS |
|---|---|---|---|---|
| 0 | `g2ev` + `g2kick` + `g2s` to 99 words | module (read-only, plus one doorbell) | diagnostic | pending bit 3 set: the event came (then the kick should finish the job); clear: the PBE never ended |
| 1 | **`g3a`** (new, `payloads/`) | payload | Apple's captured pass shape: a 64×64 twiddled target with Apple's PBE words | 3D stamp 1; 4096 target words = clear colour (a uniform clear reads the same twiddled or linear) |
| 1b | `g3-clear64` (request 45) | payload | the same target, linear | as 1; run it only if g3a passes, to split size from layout |
| 2 | Mesa 3D extras | module, 5 lines | restore `{0x01800000, 0x00800000, 0, 0}`, eot_resume = eot | as 1 |
| 3 | G5: one triangle in the TA | payload, new (request 45 t2 design) | a non-empty scene | as 1 |
| 4 | m1 (Orchard's A8 24-word wait) | module | only if the job ever gets past word 26 | — |
| — | g2a/g2b/g2d/g2e, ISP_CTL, empty PBE rectangles, EOT program/DMA | — | done or already Apple's/Orchard's | — |

**Safe reads at the stuck point:**
- no new RGX register (`0x1040`, `0xfc0`, `0x138` hung; others are unknown);
- read firmware memory instead: the pending word (`g2ev`), the context (`g2pc`), the job ring (`g2s`);
- `0x130` stays safe.

## 4. Compute (t4)

| Change | Status | Note |
|---|---|---|
| c3a | 13 rounds (c1: 8, before: 6) | one run; compare rounds ÷ (finish − start ticks) across runs |
| c3b (terminate addresses) | next | 2 lines |
| c2 (state buffer) | after c3b | about 20 lines |
| the finish timing | 640 ticks, roughly the TA's 623 | the compute's completion event arrives without waiting for its tasks (inferred) |

## 5. The next five boots (t5)

| Boot | Module | Compute | 3D | What it tells |
|---|---|---|---|---|
| 1 | h84 = h83 + `g2ev` + `g2kick` + longer `g2s` | `spin256prog` + c3b | g2-clear32: `g2pc` → `g2ev` → `g2kick` (50 ms) → `g2pc`/`g2p` → `g2s` ×12 | event came or not; does a kick finish it; the 3D's codes; compute ticks |
| 2 | — | + c2 | **`g3a`** | does Apple's pass shape end the render |
| 3 | + Mesa 3D extras | `spin256g32prog` | the better of g2/g3 with the extras | — |
| 4 | — | `matmul16` | G5 (build first) | non-empty scene |
| 5 | STATE+0 = 3 (event records) if still unclear | `mandel32` | m1 | — |

**If boot 1's pending word shows bit 3 and the kick finishes the job, the 3D path works.** Then the doorbell or runner wake-up is ours to fix (ring `0x11` after the render, as the A8 driver's 250 µs poll would), and boots 2–5 move on to triangles.

## Not resolved

- How `0x201` maps to `0x8`, and which interrupt source carries the 3D event.
- Whether the flag word is the pending word.
- Records 6–8.
- Why the compute event arrives before its tasks finish.
- What RGX `0x4000` is.

## Files

- `t1-flag-bit3.tsv`.
- `t2-job-records.tsv`.
- `t3-3d-variants.tsv`.
- `t4-compute.tsv`.
- `t5-next-boots.tsv`.
- `t6-module-changes.md`: `g2ev`, `g2kick`, `g2s` (99 words) and c3b.
- `SHA256SUMS`.

- `payloads/g3a.gfx` and `.expect`, built by `g3var.py` from request 45's `g3-clear64.gfx` (`research/j81-f3a-graphics-words-1/payloads/`); only the name and the target-0 PBE pair differ.
