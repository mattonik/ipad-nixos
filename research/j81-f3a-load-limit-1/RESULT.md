# Research request 46 result: kernels with more than 4 loads per lane store nothing

Offline only; nothing touched the hardware and no fetched code was run.

## Sources

- The context: runs 126 and 127, the logs, and our request 44 generator.
- Orchard's A8 compiler: OrchardLinux/mesa `7df85604e5`, `g9p_compile.c` and `g9p_isa.h`, read in request 36 (orchard-mesa).
- Orchard's A8/A10 notes from request 43's context: `a10/COMPUTE.md`, `a10/ISA.md`, `a8/n102/SHADERS.md` (orchard).

## Tags

- **capture**.
- **code**.
- **orchard-mesa**.
- **inferred**.

## Short answer

### The mechanism (t1, ranked)

1. **Time, not loads (new, inferred).** The job may be reported complete while slow USC tasks are still running, and its end drops them before they store.
   - **The evidence is Orchard's A10 compute notes (shader 38).** There, without iPadOS's fenced tail, "fast pass, slow loses groups", and some runs "lose everything". 300-iteration kernels never passed before the fence, and results only become visible after FinalizeCompute.
   - **Every J81 kernel that fails is a slow one:** 6 or more serial load round trips, and loads are the slowest thing our kernels do. The loss is all-or-nothing and nothing faults, which fits a dropped task, not a broken one.
   - **Against:** our stream already has the fenced tail that fixed most A10 runs (K0 `fence` = 1, K1 `sd_type` PDS = the "| 4"). But the A10 still lost slow groups with it, and iPadOS's tail is a USC kernel (`c401`), where ours is a PDS DOUTC.
2. **A per-lane load limit of 4 or 5.**
   - **For:** the threshold sits between matk2 (4) and matk3 (6), and matu4 shows no loop is needed.
   - **Against:**
     - no counter field is known in the A8 load word;
     - Apple's A8 fragment programs read "in batches of eight, each waited for" (Orchard's A8 notes);
     - Orchard's compiler emits any number of global loads per thread, with one wait after each, and has no rule to split them.
3. **The 16-register allocation with loads in flight.** Weak: matk2 and the sax* controls pass with 16 registers.
4. **The wait word.** Ours is Orchard's and Apple's (`004d` after each load). The A10 shows a second form, `024d`, of unknown meaning.

**Ruled out:** the loop (matu4 and matmul16u fail with no jump) and code size (matk2 and matk3 have the same words).

### What Orchard's code says (task 1)

- **No load limit and no splitting.** `emit_mem` puts one `004d` after every load. `flush_loads` batches attribute loads under one wait, for vertex shaders only.
- **No task boundary instruction** exists in the compute path.
- **Apple's A8 fragment captures** wait for dependent reads in batches of eight. Only counter 0 is used; counter 1 is uncaptured.
- **No A8 compute capture** with more than 4 global loads per thread is reported: **unknown**, not ruled out.

### Mandelbrot (task 4)

mandel32 has no loads, so the load-count limit (rank 2) can't apply. **Under rank 1 it is at risk:** up to 32 rounds of about 20 instructions per lane make it a long kernel, close to `spin256`. Run `spin256` before `mandel32`. If `spin256` fails, mandel32 alone will fail the same way and needs the same fix, which then isn't about loads.

The rest is as in request 41: `mand0`, then `mandit1`, then `mandel32` alone. Use `mandel32k7` with its own kernel offset in multi-job runs.

## The test ladder (t2)

One boot each.

| Step | Payload | Decides |
|---|---|---|
| 0 | **matu4 again, with `f3j2r` repeated about 1 s later** (module steps only) | words that appear late are late stores: rank 1 |
| 1 | **`spin256`** | no loads, 255 backward jumps; FAIL = rank 1 |
| 2 | `spin4096` | a long kernel without loads |
| 3 | `ld4s` | control: 4 straight-line loads, summed |
| 4 | `ld5s`, `ld6s` | the threshold |
| 5 | `ld6same` | 6 loads of one address: fast and cached; PASS with `ld6s` FAIL = time or distinct lines |
| 6 | `ld6r8` | the same in 8 registers (K0 `0x42106`) |
| 7 | `ld6pair` | one wait per pair of loads |
| 8 | `ld8split` | a store after 4 loads, then 4 more; result at words 256–511 |
| 9 | `ldw2` | a two-dword load (size 5, `2d10 …`); the encoding is inferred from Orchard's size field and the A10's `2b12`. PASS halves matmul's loads |

**If rank 1 holds, the fix is in the stream's tail, not the kernel.** Try iPadOS's USC fence kernel (`c401`, then the jump to the end word), kicked by the fenced record. On the A10 that kernel needed K1 `| 4`, which we already set. This is a library and module change, not built here; it needs step 0 or 1 first.

## Matmul16 as 16 jobs (task 3)

**Payloads `mmj00`–`mmj15`.** Job k computes `C[g] = (k ? C[g] : 0) + A[i][k] · B[k][j]`:
- 2 loads for job 0, 3 for the others (A, B and the previous partial sum);
- the same launch as matmul16: 8 × 32 lanes, 16 registers;
- each job's expected output is `mm_c(g, k + 1)` (t3).

The emulator runs the 16-job chain with the output page carried over and ends at matmul16's result exactly. After job 2 it gives `00000033 00000003 00000006 ffffffd6`, the words matk2 read back on the iPad.

**Module and runner changes needed** (`j81-gpu.c` h76):
1. **Keep the output page between jobs.** Today `f3_job` clears it and fills it with the sentinel for every job (j81-gpu.c about lines 2127–2132). Fill it for job 1 only; jobs 2..N keep it.
2. **More than 4 jobs.** The blob has room for jobs 2–4 only (`F3_IMGMAX` ends at `F3_PC`). Move the extra job pages beyond `0x140000`: 15 × `0x2000`.
3. **Pages:** every job uses the same pages and VAs, as in run 114:
   - stream `0x200000`;
   - PDS `0x201000`;
   - heap image `0x3_00000000`, carrying A and B at `+0x800`/`+0xc00`, the same in every job;
   - output page `0x203000`.

   Only the kernel's constants (k) differ, so each job keeps the heap image layout. The kernels all sit at `+0x300`: request 41's stale-instruction-cache worry applies. If job 2 shows job 1's result again, give alternate jobs `koff` `+0x300`/`+0x500`.
4. **Order:** `f3j1` (mmj00), `f3j1p` ×4, then per job k = 2..16: `f3jn`, `f3j1p` ×4. Then `f3j2r`, `f3j2q` ×33 at the end. Reading after every job is optional: the expected words are in t3.

**If rank 1 is the cause,** each job here is short (2–3 loads), so the plan works either way. **If rank 2 is the cause and `ldw2` passes,** an 8-job version with two-dword loads fits under the limit.

## Generation

- **The earlier tests regenerate byte-identical:** all 66 from request 44, and the context's 8.
- **New tests:** `ld4s`, `ld5s`, `ld6s`, `ld6same`, `ld6r8`, `ld6pair`, `ld8split`, `ldw2`, `spin256`, `spin4096`, `mmj00`–`mmj15`.
- **Emulation:** all 77 tests that run alone emulate to MATCH. `mmj01`–`mmj15` match in the chained run.
- **Emulator changes, additive only:** a two-dword load (size 5), and a starting output page for chained jobs (`run(..., out_words=)`).

## Files

- `t1-mechanisms.tsv`: the ranked mechanisms, with evidence and the deciding test.
- `t2-ladder.tsv`: the ladder, with what PASS and FAIL mean.
- `t3-multijob.tsv`: per job, the loads per lane, the output page before, and C[0..3] after.
- `j81_kernel_library.py`: the generator, with `k_ldn`, `k_ldn_r8`, `k_ld8split`, `k_ldw2`, `k_spin` and `k_mmjob`.
- `emu.py`: with U32X2 loads and `out_words`.
- `emu_count.py`.
- `kernels/`: the new tests' words.
- `payloads/`: the new tests' payloads and `.expect` files.
- `SHA256SUMS`.
