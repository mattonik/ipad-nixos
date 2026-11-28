# Research request 41 result: matmul16 stores nothing; mandel32's fault

Offline only; nothing touched the hardware and no fetched code was run.

## Sources

- The context: the logs of runs 113–116, the library, and module h76.
- Request 36–40 results.
- Orchard's G5P jump comment (`g5p_usc.c`, read in request 37).
- The Rogue REQ_STATUS layout.

## Tags

- **capture**.
- **code**.
- **orchard-mesa**.
- **inferred**.

## Short answer

### The code is logically right

A new **word-level emulator** (`emu.py`) runs all 53 library tests it can model against their `.expect` files, and every one matches, including `matmul16` and `mandel32`. It:
- decodes the actual 16-bit words, with instruction lengths from bit 8;
- tracks each lane's mask-stack counter;
- models memory, the binding DMA and the workgroup and local IDs.

It also agrees with the hardware on every kernel that passed. So `matmul16`'s failure is a hardware behaviour that only it (and `mandel32`) exercises, not a wrong word in the kernel's logic.

The launch (t5) is not the culprit by itself either: K0, PDS, KERNEL3–8, the binding, the count dword 6 = `0x00200020` and the `0199` prologue are `saxpy256`'s exactly, apart from the 16-register allocation.

### What only the failing kernels do (t1)

Only `matmul16` and `mandel32` have:
- **(A) the workgroup-ID launch with 16 registers**, K0 `0x44106` and temps `0x20`. The passing `lim48r16` had 16 registers with a plain launch (`0x4106`); the passing `saxpy256` had the workgroup ID with 8 (`0x42106`).
- **(B) the mask-stack register above r7** (r12, r15). Every passing kernel uses r3–r7.
- **(C) one-source or immediate forms reading r8–r15** (`cmp_imm` on r9, shifts and add-immediates on r8–r10). `lim48r16` used r11 only through two-source forms and as store data.
- **(D) a backward jump of 168 or 210 bytes**, with offset bit 7 clear. Every passing loop jumps back 44 bytes.
- **(E) loads inside a loop** (`matmul16` only).

### Ranking for matmul16

The job completes, nothing is stored and nothing faults. That is the signature of no lane being active at the store: either from the start, as in run 96, or after the loop.
1. **A and B best fit "no lane ever active".** A bad allocation or a stack register outside what the stack ops handle would disable every lane from the prologue on. The whole kernel then runs empty and the store skip is taken, with no fault. **Unknown which**; ladder steps 1–2 separate them.
2. **C would more likely give wrong values or a loop that never ends**, not silence. It is ranked below.
3. **D would likely fault** (an instruction fetch outside the page) or loop. A completed job with no fault argues against it, unless every lane was already inactive. Ladder step 4 isolates it in a proven kernel. The encoding itself is right: our words `0101 ff59 feff` decode to −168 under both Apple's and Orchard's rule (G5P comment), and the emulator follows them.

### mandel32 in run 115 (t4)

The fault decodes as a **READ** at `0x3_00200400`:
- TAG_ID 14, the same requester as run 100's store fault;
- TAG_SB 14;
- RNW = 1.

`mandel32` has no buffer load at all. A read there fits **`matmul16`'s load of A + r6 or B + r7** (A = `0x3_00000800`), i.e. job 2's code running with job 3's registers. **The leading reading is stale USC instruction-cache lines between jobs.** Every job's kernel sat at heap `+0x300`; run 114 repeated the same kernel, so it couldn't show this. That is inferred. The alternative, a mis-taken jump fetch, is tested by steps 4 and 9.

**`mandel32` alone has never run**, so its own status is unknown.

### Corrected words or fields

**None can be named before the ladder.** Every word in the failing kernels is what the generator intends (emulator) and what Orchard's encoders produce (requests 37 and 40). The fix follows from the ladder:

| If this step fails | Then |
|---|---|
| 1 | use the word that passes in 1a or 1b |
| 2 | keep the stack register at r7 or below |
| 3 | keep one-source operands at r7 or below |
| 4 | keep loops under 128 bytes |
| 11 | give each job its own kernel offset (`matmul16k5` at `+0x500`, `mandel32k7` at `+0x700` are generated) |

## The test ladder (t3)

One boot each. Each step adds one feature to a passing test; stop at the first failure.

| Step | Payload | Adds |
|---|---|---|
| 1 | `saxr16` | `saxpy256`'s code with K0 `0x44106` and temps `0x20` |
| 1a | `saxk0r16` | split of 1: K0 only |
| 1b | `saxtr16` | split of 1: temps only |
| 2 | `saxst12` | + stack in r12 |
| 3 | `saxhi` | + one-source r9/r10 |
| 4 | `looplong` | `loop5x4` with `matmul16`'s exact −168 jump; plain, 8 registers |
| 5 | `matk1` | one iteration, no jump taken |
| 6 | `matk2` | one backward jump |
| 7 | `matmul16` | the full 16 iterations |
| 8 | `mand0` | `mandel32`'s setup, zero iterations: all 0 |
| 9 | `mandit1` | one pass and one −210 jump: all 1 |
| 10 | `mandel32` | alone |
| 11 | multi-job: `saxpy256`, then `lid32` | a different kernel at the same address |
| 12 | multi-job: `saxpy256`, `matmul16k5`, `mandel32k7` | demo3 with distinct kernel offsets |

All 43 earlier payloads regenerate byte-identical.

## Module side (t5)

Nothing in h76 explains a silent failure of a single job:
- the image fits exactly (inputs `+0x800`–`+0xfff`);
- binding, PDS, arguments and kernel don't overlap;
- the heap page is readable by the GPU;
- the cluster mask and KERNEL8 are `saxpy256`'s;
- the module passes K0 and the PDS words through unchanged.

The one module-related issue is multi-job: `f3jn` puts every job's kernel at the same heap offset (step 11).

## Not resolved

- Which of A–C disables the lanes.
- Whether the A8X's USC instruction cache needs anything between jobs.
- `mandel32` alone.
- The meaning of TAG_SB 14.

## Files

- `t1-feature-diff.tsv`: the five features, per kernel, with the hardware outcome.
- `t2-emulator.tsv`: 53 tests, all MATCH.
- `t3-ladder.tsv`: the ladder.
- `t4-mandel-fault.tsv`: the fault decode and readings.
- `t5-module.tsv`: the module checks.
- `emu.py`: the emulator. Usage: `emu.py PAYLOAD_DIR name:groups:lanes ...`.
- `j81_kernel_library.py`: per-test kernel offsets and the ladder variants added.
- `kernels/`: the ladder's words.
- `payloads/`: the ladder's payloads and `.expect` files.
- `SHA256SUMS`.
