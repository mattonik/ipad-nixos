# Research request 50 result: both stalls survive the cheap fixes

Offline only; nothing touched the hardware and no fetched code was run.

## Sources

- **The context:** the request 50 runs and logs, module h81, and our request 48/49 results.
- **Our 19H394 firmware decode:** core memory and seg0 (fwdis).
- **Mesa's `cr.xml`** (orchard-mesa) and **Orchard's notes** (orchard).

## Tags

- **capture**.
- **code**.
- **fwdis**.
- **orchard**.
- **orchard-mesa**.
- **inferred**.

## Compute: what ends a running task (t1)

### Two findings change the picture

1. **Trace code 4 is a utilisation sample** (seg0 `0x1000ee4c`–`0x1000f030`): elapsed time, a ×100 percentage, posted every ~2.5 ms. Our kernels run for tens of microseconds, so a 2.5 ms tick cannot hit 100% of runs. **It is not the trigger** (inferred).
2. **Our microsequence waits before the finish:**
   - start (`0x32`);
   - **wait for a firmware event flag (`0x101`)**;
   - **poll `0x4a0` until bit 0 is set (`0x004a000a 1 1`)**;
   - then the finish (`0x33`).

   The finish then runs its preamble (RGX **`0x4000` = 1**, a data-master-2 step, an MMU/cache invalidate at `0x1720`/`0x1740`, the SLC flush `0x3818` = 8) and waits for `0x4a0` bit 1 to clear.

   **`0x4a0` = 1 at the end of every run is therefore the normal end**, not proof of a context store. The test is to read `0x4a0` after a short passing job (saxpy256); 1 there as well confirms it.

### Ranked causes

1. **The task is lost when it is descheduled, not after a time.** Every failing kernel either waits on loads (more than 4) or runs more than 5 loop rounds. **No kernel that is long but has neither has been run.**
   - **`line380`** (380 adds, no load, no jump) decides it: **PASS** means time is not the cause, and the cause is what the kernel does; **FAIL** means time or instruction count.
2. **The CDM's end of pass and the finish's preamble** stopping work that is still running.
3. **A context store with HALT store/resume programs** (request 48). q1/q2 changed nothing; q3 (fence) remains.
4. **A watchdog register:** none was found among the start op's writes.

## 3D: what the job waits for before the pixel side (t2)

**g2a's result is informative.** With the A8 pixel-output words, EVENT_STATUS ends at **0**; with the A9 words it was `0x4000` (ZLS finished). **So the A8 words made the render go less far, and the A9 words are closer:** the new variants keep them.

**Step 1 of the 3D wait** (`0x201`) waits for a firmware event flag. The event handler sets it when a masked EVENT_STATUS bit arrives: for the 3D most likely end of render (bit 3). **`0x130` = 0 cannot say whether it came:** the handler clears the bits it takes.

**The trace dump can't show it either:**
- **J81's codes are 0, 1, 2, 3, 4 and 7** (the firmware's nine trace posts), not the A10's `0x102`/`0x103`.
- **After 3 s of polling,** the 256-entry ring holds only governor ticks.
- **Read the trace about 5 ms after the 3D kick,** or the whole ring, and look for codes 0/1/2/3/7.

**New diagnostics, one change each from `g2-clear32.gfx`:**
- **`g2d`:** EVENT_PIXEL_PDS_INFO = 0, so the end-of-tile task is **skipped** (`cr.xml`: "if zero pixel event task is skipped"). **A 3D stamp without pixels means the end-of-tile/PBE path is the hang.**
- **`g2e`:** BGRND3 `pds_uniformsize` = 0, so the clear-colour DMA program is not run.

**B, the wait's polls, made concrete (module):**
- **m2:** `f3_3dwait` with `0x8388204` → **`0x8238204`** in all four places (J81's own pipe selector); 84 words, the jump stays `-0x104`.
- **m1:** Orchard's A8 wait (24 words in t2); 74 words, finish jump **`-0xdc`**.

**Neither helps if step 1 never passes.** So the single most likely next step is **`g2d`**. Use m2 only after an early trace shows the end-of-render event.

## Safe diagnostics (t3)

The likely cause of the reset is **`0x1040`**, the per-pipe status the wait polls. Reading it, indexed by `0x8238`, at a stuck or absent pipe can hang the bus.

| Register | Advice |
|---|---|
| `0x1040`, `0xfc0` (indexed by `0x8388`), `0x138` (a clear register) | drop |
| `0x130`, `0x4070`, `0xfd8`, `0x8238`, `0x8388` | read each in its own step, in that order, so that a reset names the register |
| the trace | add the early dump |

## The next five boots (t4)

One compute and one 3D test per boot, as the combined runner does.

| Boot | Compute | 3D |
|---|---|---|
| 1 | **`line380`** | **`g2d`** |
| 2 | `spin256prog` | `g2e`, or an end-of-tile variant if g2d passed |
| 3 | `spin32` + a `0x4a0` read after saxpy256 | `g2b` |
| 4 | `spin256q3` | m2 with the early trace dump |
| 5 | mand0/mandel32 with whatever fixed compute | m1 |

## Files

- `t1-compute.tsv`: what can end a running task, with evidence and a test for each.
- `t2-3d.tsv`: the 3D findings, the new variants and m1/m2.
- `t3-safe-reads.tsv`: the risk of each register read.
- `t4-boot-order.tsv`: the next five boots.
- `g2var50.py`: builds the variants.
- `payloads/g2d.gfx`, `g2e.gfx` and their `.expect` files.
- `SHA256SUMS`.
