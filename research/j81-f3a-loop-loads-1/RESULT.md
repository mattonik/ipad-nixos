# Research request 44 result: matmul16's loop with loads stores nothing from 3 iterations on

Offline only; nothing touched the hardware and no fetched code was run. This includes addendum 1, run 125: matk3 fails too.

## Sources

- The context: the logs (the bisect and the controls), the library, and our notes through run 124.
- Addendum 1: the matk3 log (run 125). The addendum and that log aren't in the request's SHA256SUMS; they were added after it.
- Orchard's A8 compiler: OrchardLinux/mesa `7df85604e5`, `g9p_compile.c` and `g9p_isa.h`, read in request 36 (orchard-mesa).

## Tags

- **capture**: our runs.
- **code**: the library and the emulator.
- **orchard-mesa**.
- **inferred**.

## Short answer

### The bisect still has two explanations

Every kernel that ever passed did **at most 4 loads per lane** (matk2), and every loop with loads that passed took **at most one backward jump**. The failures start at **6 loads** and **2 jumps** (matk3, run 125). So the data fit both of these, and so far each step of the bisect moved both counts together (t1):
- **"too many loads per lane"**, loop or not;
- **"the second backward jump through a body with loads"** (the addendum's reading).

Two payloads separate them:
- **`matu4`**: matk4's exact body four times in a straight line, 8 loads, no jump;
- **`ldloop3`**: a loop with one load per iteration, 3 loads (fewer than matk2's passing 4), with matk3's two backward jumps.

### The kernel is not the problem

- **The emulator matches all 65 tests**, the new ones included.
- **The loop and load words are Orchard's A8 compiler's (t2):**
  - the loop/break/exit structure;
  - the carry address build;
  - the A8 load;
  - a wait right after every load;
  - the stack register after the program's own;
  - last-read only on the final pop.
- **Our only differences are harmless:** the break test sits at the bottom of the body, not the top, and the offsets are stepped instead of recomputed from k (the same instruction forms).

**So no rule from Apple's or Orchard's compiler is broken.**

### The causes, ranked (t3)

1. **A per-lane load limit near 4 per job** (b), with a load or fence counter that wraps or saturates.
   - For: the threshold sits exactly between the most loads that ever passed (4) and the fewest that failed (6).
   - Against: no counter field is known in the load word.
   - Inferred.
2. **Loads plus two or more backward jumps** (a/e): a task that resumes after a load wait and re-enters the loop body.
   - For: matk2 passes and matk3 fails; looplong (the same −168-byte jump, 5 iterations, no loads) passes.
   - Against: every load is waited before any read and before the jump.
   - Inferred.
3. **State in r8–r15 damaged over many load waits** (d/f) with the 16-register allocation.
   - For: the silent no-store signature fits a damaged stack register (r12): every lane inactive, so the store is skipped and the loop exits at once, with no fault.
   - Against: saxst12 (stack in r12) and saxhi (r9/r10) pass, but with only 2 loads.
   - Inferred.

### Ruled out

- **Mask-stack depth growing per iteration (c).** The depth is constant: two levels pushed once, a break sets a lane's count to 2, and nothing pushes per iteration. looplong runs 5 iterations with the same stack operations.
- **Wrong words.** See above.
- **A corrupted store address.** A store to a wrong address would fault for most lanes: run 100 shows stores do fault, and no bank faulted.

### Mesa's sequence for this loop body (task 2)

`for k` loop body, per load:
1. the A8 address build (`119d` carry, `0198` high base, `3199` high add, `1199` low add);
2. the load `2510 05dd 01pp 0020`;
3. `004d`.

Then the multiply-add, the induction step, the compare, `21c8 … 86d7` (break), `0900` (exit when no lane is left), `0101` (back), and after the loop `21c8 … 86d2` (pop 2).

That is word for word `kernels/matk2.txt`'s body, apart from the order of the break test and the induction arithmetic (t2). **Orchard's code says nothing about a load limit or a wait inside loops.** No A8 kernel with more than 4 loads per thread is reported from its captures (unknown, not ruled out).

## The test ladder (t4)

One boot each, in order:

| Step | Payload | Loads/lane | Backward jumps | Decides |
|---|---|---|---|---|
| 0 | **`matmul16u`** | 32 | 0 | **The demo.** matmul16 unrolled, the A/B pointers built once and stepped. PASS: the demo works, and rank 1 is out |
| 1 | **`matu4`** | 8 | 0 | FAIL: rank 1, too many loads per lane. PASS: loops are needed for the bug |
| 2 | **`ldloop3`** | 3 | 2 | FAIL: rank 2, the second jump through a loaded body. PASS with `matu4` FAIL: rank 1 |
| 3 | `ldloop4`, `ldloop8` | 4 / 8 | 3 / 7 | the threshold in loads per loop |
| 4 | `matk4nm` | 8 | 3 | the multiply's part |
| 5 | `matk4lo` | 8 | 3 | the counter in r0: rank 3 |

How `matmul16u` works:
- It builds `A + r6` and `B + r7` once, then each k does: load, wait, load, wait, `imul`, add, `r2 += 4`, `r4 += r11`.
- The low-word steps never carry, because A and B sit inside one page at `0x3_00000800`/`0x3_00000c00`.
- 16 registers, the same launch as matmul16.
- The code ends at `+0x7c2`, inside the kernel slot.
- **If the bug is rank 1, `matmul16u` fails too.** Then `matu4` and `ldloop3` give the rule.

## Corrected kernels (task 4)

**None can be named before step 1.** What follows from the ladder:
- **Rank 2:** unroll loops that contain loads (`matmul16u` is that), or keep them to one backward jump.
- **Rank 1:** at most 4 loads per lane per job. matmul16 would need its 32 loads split across jobs, or wider loads. A size field above U32 exists in Orchard's encoder (`size << 11`), but whether the A8 supports it is **unknown**.
- **Rank 3:** keep loop state in r0–r7.

**mandel32** has no loads, so this bug doesn't apply to it. Its multi-job TEXAS fault is request 41's (stale USC instruction cache between jobs, inferred), and `mandel32k7` exists for that. mandel32 alone is still unrun.

## Generation

- All 58 earlier tests regenerate byte-identical. So do the context's `matk4`/`matk8`/`matk12`.
- The new tests: `matmul16u`, `matu4`, `matk3`, `ldloop3`, `ldloop4`, `ldloop8`, `matk4nm`, `matk4lo`.
- All 66 emulate to MATCH.
- `matk3` is `k_matmul(32, 3)`, the bisect generator's own form.

## Files

- `t1-loads-per-lane.tsv`: per test, loads per lane, backward jumps, stores, and the hardware result.
- `t2-mesa-diff.tsv`: our loop against Orchard's compiler, item by item.
- `t3-causes.tsv`: the candidates, with evidence for and against and the deciding test.
- `t4-ladder.tsv`: the ladder, with what PASS and FAIL mean.
- `j81_kernel_library.py`: the bisect generator plus the new tests (`k_matmul_v`, `k_matmul_unrolled`, `k_matmul16_compact`).
- `emu.py`: unchanged.
- `emu_count.py`: the emulator, counting loads, stores and backward jumps. It produced t1.
- `kernels/`: the new tests' words.
- `payloads/`: the new tests' payloads and `.expect` files.
- `SHA256SUMS`.
