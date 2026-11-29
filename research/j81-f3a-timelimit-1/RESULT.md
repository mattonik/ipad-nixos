# Research request 51 result: the compute time limit, and the 3D stall before the end-of-tile task

Offline only; nothing touched the hardware and no fetched code was run.

## Sources

- **The context:** runs up to 140, `line380`, `spin256prog`, `g2d`, module h81.
- **OrchardLinux/mesa `7df85604e5`:** `pvr_arch_g5p.c` (request 45's context), the compute and fragment stream extensions (orchard-mesa).
- **Orchard's `s8003_submit_compute`** (orchard).
- **Our 19H394 firmware decode** (fwdis) and the emulator (code).

## Tags

- **capture**.
- **code**.
- **fwdis**.
- **orchard**.
- **orchard-mesa**.
- **inferred**.

## The most likely cause of the compute limit: our compute record differs from Mesa's in the words the start op loads (t1)

Mesa's A9 compute stream extension (`g5p_compute_stream`, `pvr_arch_g5p.c` 1537–1566) is what Orchard's working A9 path puts into the same record. Ours differs in four places:

1. **W+0x10 `config[0]` = `0x40200003`** in Mesa; **ours is 0.** The compute start loads W+0x10 into RGX **`0x4c0`** on every job (32-bit block word 0). Its meaning is unknown; **it is the cheapest test (c1).**
2. **W+0x60 / W+0x20c, the "tail"** = a real **context state buffer** + `0x6020`. Mesa allocates 0x8000 bytes, GPU-uncached and zeroed. The start loads W+0x60 into RGX **`0x498`**, by Rogue's order and Orchard's A10 notes the CDM context state base. **Ours points at the CDM stream page itself.** Also: W+0x1ec + 8i = buffer + 4i (c2).
3. **W+0x214 / W+0x23c, terminate** = the address of the stream's terminate word. **Ours is the stream's start** (c3).
4. **W+0x224 / W+0x234** = 0 in Mesa; ours `0x00900004` (c3).

**The HALT store/resume programs are not the cause.** Mesa uses HALTs too ("serial execution: no captured save/restore window"), and long kernels run on the A9.

## The arithmetic (t2)

Dynamic instructions per lane (emulator):

| Kernel | Instructions | Loads | Result |
|---|---|---|---|
| looplong | 106 | 0 | pass |
| forms32 | 112 | 0 | pass |
| matk2 | 68 | 4 | pass |
| matu4 | 87 | 8 | fail |
| line380 | 397 | 0 | fail |
| spin256prog | about 76, with 7 stores, at the cut-off | — | fail |

**So it is not a fixed instruction count. It is a fixed time:** loads and stores take far longer than adds. **One group at round 1 means a group that started later:** the pattern looks like **(b), a fixed time from the job's start**, not a per-task budget.

At the A8X's 365–550 MHz DVFS states, the window is a few microseconds (inferred). That's roughly the firmware's own latency from the CDM's end of dispatch through the microsequence: the event flag, the `0x4a0` poll, and the finish's preamble (request 50).

**Cheapest discriminating test: `spin256g32prog`** (new): 32 groups, a per-round progress word at C[g].
- **(a)** the same rounds everywhere means a per-task budget;
- **(b)** rounds falling with the group index means a fixed time;
- **(c)** some groups at 0 and others full means preemption.

**A clock change** (halving the governor pin) would show (b) as fewer rounds, but needs a module change: later.

## Killed, or not dispatched past a first slice? (task 3)

A slice mode is unknown. Nothing in the firmware or Orchard's notes shows a USC slice that needs a CDM re-dispatch. **The early marker landing in every lane and the progress counter (rounds 6–7) show the tasks run and are stopped,** not held back.

**Resume:** Apple's A8 store/resume programs are not in any file. Mesa's A9 path works without them (HALTs).

## The 3D (t3)

**The stall happens before the end-of-tile task** (g2d made no change), and `0x4000` (ZLS finished) still comes. The firmware's 3D wait needs two things before its bit-14 poll: the event flag (step 1, `0x201`) and the `0x1040` pipe polls. **Which one holds is unknown** until the early trace shows what the firmware did right after the kick.

**The early trace dump (`g2t5`, module):**
- after the `0x11` doorbell, `msleep(5)`;
- then the trace producer and the last 32 records, over four steps.

J81's trace codes (0, 1, 2, 3, 7) are not named yet. Their call sites are listed in t3, so whatever appears names the stage the job reached.

**Mesa's 3D extras, which ours leave at 0:**
- **restore** `{0x01800000, 0x00800000, 0, 0}` at W+0x600/0x604/0x610/0x614;
- **`eot_resume` = `eot`** at W+0x694..0x69c.

**Ranking:** the early trace, then the extras, then g2e, then g2b, then m2/m1. **The compute time limit is unlikely to be the 3D's cause:** a clear's fragment tasks are tiny, and the 3D job never writes its stamp, where the compute job does.

## The next five boots (t4) and the module changes (t5)

| Boot | Module | Compute | 3D |
|---|---|---|---|
| 1 | **h82: c1 (`config[0]` = `0x40200003`) + g2t5** | `spin256prog` | g2-clear32 + early trace |
| 2 | + c2 (context state buffer) | `spin256prog` | g2 + Mesa's restore/eot_resume |
| 3 | + c3 (terminate addresses, store1/resume1 = 0) | `spin256g32prog` | g2b or g2e, by boot 1's trace |
| 4 | — | `spin256f5`/`f6` (fence variants, new) | m2, if the trace shows the end of render |
| 5 | — | matmul16 and mandel32 with the fix | m1 |

**Module changes:**
- **c1:** 2 lines.
- **c2:** about 20 lines (8 pages for the state buffer, mapped in the job's VM).
- **c3:** 3 lines.
- **g2t5:** about 30 lines.
- **3D extras:** 5 lines.

## Generation

- **The earlier tests regenerate byte-identical:** all 116 from request 48.
- **120 tests in all,** every one emulating to MATCH.
- **New:** `spin256g32prog`, `spin256f5` (K3 fenced), `spin256f6` (K4 on all clusters), `spin256progf4` (f4 + progress).

## Files

- `t1-compute-record.tsv`: our compute record against Mesa's, field by field.
- `t2-cutoff-arithmetic.tsv`: instruction counts and the reading.
- `t3-3d.tsv`: the 3D ranking.
- `t4-next-boots.tsv`: the next five boots.
- `t5-module-changes.tsv`: the module changes.
- `j81_kernel_library.py`, `emu.py`, `emu_count.py`, `emu_steps.py` (dynamic instruction counts).
- `kernels/`, `payloads/`: the new tests.
- `SHA256SUMS`.
