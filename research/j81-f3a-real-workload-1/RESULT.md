# Research request 40 result: from the passing library to a real workload on J81

Offline only; nothing touched the hardware and no fetched code was run.

## Sources

- The context: our library, runs 101–111 and the module (h75).
- Orchard's A8 compiler: OrchardLinux/mesa `7df85604e5` `g9p_isa.h`/`g9p_compile.c`, public, read in request 36.
- OrchardLinux/linux `9d08503bd9`, from request 39: the device tree, for the display question.

## Tags

- **capture**: our runs.
- **orchard-mesa**.
- **code**.
- **inferred**.

## How it was checked

- **Encodings.** The 13 new encodings match Orchard's C encoders compiled locally (`check/`).
- **Regression.** All 38 earlier payloads regenerate byte-identical.
- **References.** `reference.py` is independent plain-integer math. It reproduces every demo's `.expect`: 256, 256, 1024 and 224 words.

## What to run, in order (t1)

| Boot | Test | What it settles |
|---|---|---|
| 1 | **`forms32`** | Seven forms in one dispatch, one 32-word region each (t2). Regions 0, 1, 2, 4 and 5 are what the demos need. |
| 2 | **`lim48r16`** | 48 lanes in one group (two tasks, lanes 48–63 masked) and a 16-register allocation through r11. Matmul16 and mandel32 need it. |
| 3 | **`saxpy256`** | z = 47·x + y, 256 elements; 8 registers. |
| 4 | **`matmul16`** | 16 × 16 integer matrix multiply; 16 registers. |
| 5 | **`mandel32`** | 32 × 32 Mandelbrot tile, 1024 words; 16 registers. Draw it (t6). |
| 6 | `lid128`, then `lid512` | Limits only; the demos don't need them. |

- **Stop rule:** stop at the first failure, except `forms32` regions 3 and 6, which are informational.
- **With the multi-job module (t6):** boots 3–5 become one boot, and boot 6 one more.

**Expected Mandelbrot tile** (`mandel32-expected.txt`; `@` = 32 iterations, inside):

```
                      ...
                   ....:....
                  ......-:...
                .......:-:....
               .......:-@--....
              ........:@@@:.....
             ......:::-@@@::..:.
           .......*@-@@@@@@@:--.
          ........-@@@@@@@@@@@+.
        .........*=@@@@@@@@@@@-.
     .....:.....:=@@@@@@@@@@@@@:
   ......:=--*-::@@@@@@@@@@@@@@=
  ........-@@@@=-@@@@@@@@@@@@@@-
 .......::@@@@@@+@@@@@@@@@@@@@@:
 ......:@*@@@@@@@@@@@@@@@@@@@@@.
 @@@@@@@@@@@@@@@@@@@@@@@@@@@@*:.
 ......:@*@@@@@@@@@@@@@@@@@@@@@.
   (bottom half mirrors the top)
```

## Task 1: the demos (t4, t3)

### a. SAXPY

- **`saxpy256`** runs in today's module: 8 groups × 32 lanes, the proven three-buffer binding, x and y filling the heap's two input slots.
- **1024 elements don't fit.** x and y need 4 KiB each, and the heap image is one 4 KiB page. That takes two more data pages mapped by the module (t6, about 15 lines).

### b. Mandelbrot (`mandel32`)

32 × 32 pixels, one lane per pixel: px is the local index, py the workgroup ID, 32 groups. The arithmetic is Q12 (1.0 = 4096):
- c = (−2.0 + 0.078125·px, −1.25 + 0.078125·py);
- escape when floor(zr²) + floor(zi²) ≥ 4.0;
- at most 32 iterations;
- out = the iteration count.

It needs no multiply-high, no signed shift and no subtract:
- **squares:** imul plus the literal logical shift (squares are ≥ 0);
- **2·zr·zi:** the bias trick, lsr(x + 2³¹, 11) − 2²⁰, which equals floor(x / 2¹¹) for every signed 32-bit x;
- **subtraction:** −zi² by imul with −1;
- **the loop exit:** one break per iteration, folding "escaped" and "count done" into one value, (s >> 14) + ((count − 1) >> 31), with the proven `EQ` compare and break, as in `loopdiv32`.

Bounds: |zr|, |zi| stay below 6 before each square, so the products stay below 2³¹. The backward jump is −210 bytes, inside the proven encoding range (|offset| < 256).

**A 64 × 64 image** is four tiles: four runs, or four jobs with t6, each with its own offsets for cr and ci.

### c. Matrix multiply (`matmul16`)

C = A·B, 16 × 16 int32:
- A[i][k] = (5i + 3k) mod 13 − 6;
- B[k][j] = (7k + 11j) mod 17 − 8;
- one lane per C[i][j], 8 groups × 32;
- a uniform loop of 16 with two loads and a multiply-add per iteration;
- A and B fill the two input slots, C is 256 words.

### Failure meanings

Each demo's failure meaning is in t4. A demo fails cleanly only after `forms32` and `lim48r16` have passed.

## Task 2: missing forms (t2)

| Form | Words | Evidence | Status |
|---|---|---|---|
| **imul (low 32)** | `3199 … 00a2` | Orchard's compute compiler; A10 hardware; A8 fragment programs | new on J81 |
| **multiply-high** | none | Mesa lowers it (`lower_mul_high`) | **unknown**, not needed |
| **logical shift right, literal** | `519e … 14f4` | Apple's A8 form | new on J81 |
| **arithmetic shift right** | bias trick (composed), or Mesa's register `3199 … 00fc` | Apple's A8 kernels never shift by a register | register form **unknown** |
| **register compare** | `3181 srcs a0cc` | Orchard's compute compiler | new on J81 |
| **select** | move, compare, push, move, pop | Mesa's form (`emit_select`): signed compare, min and max are this with SLT/ULT; every piece but the compare is proven | new through the compare |
| **`sel`/`movf` pair** | `399e`/`21f8` | A10 form; Orchard doesn't use it for A8/A9 compute | **unknown** on the A8 |
| **subtract** | — | returns x on the A8 | avoided |

`forms32` tests every one of these except subtract, in its own region.

## Task 3: limits (t5)

- **Already proven:** `lid64` (vaddgid4x64 ran 64-lane groups) and `reg7a8` (every 8-register kernel uses r7).
- **`lim48r16`** combines the 48-lane mask with the 16-register allocation (K0 `0x4106`, temps `0x20`). Run it before the 16-register demos.
- **Then `lid128` and `lid512`.** If lid512 fails, lid256 splits the range.
- **`reg11a8`** is expected to fail, so it is optional.
- **Clusters:** nothing in the dispatch needs the cluster count. The compute record's mask (`W+0x18 = 0xff`) and its 8-entry per-cluster array already cover 8 clusters (runs 91–111).

## Task 4: several jobs in one run (t6)

- **`f3jn`**, a new step of about 60 lines sharing a helper with `f3j1`:
  - it refuses unless the previous job is done (consumer == producer, stamp == k − 1);
  - it drains the rings;
  - it copies job k's payload into the same pages;
  - it keeps the channel page, with no memset;
  - it rewrites the microsequence seq words and W (seq = k), `ring[(k − 1) % 16]` and `+0x140` = k % 16, then queues `{2, channel, k % 16}` and kicks.
- **`f3j1p`** tests stamp == k (one line).
- **The blob** grows by `0x2000` per extra job.
- **First multi-job test:** run `saxpy256` twice, the same kernel on new data, because the USC instruction cache between jobs is unknown on the A8X.

## Task 5: display (t6, last)

- **The device tree has a framebuffer.** The J81 tree has a loader-filled `chosen/framebuffer0`, a `simple-framebuffer` on the always-on `disp0`/`dp` domains.
- **The module already writes into it** for its breadcrumbs.
- **The shortest path is an `f3draw` step** that copies the 1024 readback words as a 256 × 256 scaled tile into that mapping.
- **Run it in its own step after all GPU steps.** Run 6 hung with framebuffer writes in the same call as a Fender request.
- **Don't touch** the display controller, its DART, or the `disp0`/`dp` domains.
- **Unknown:** whether the observer kernel's own `simplefb` binds it. If `/dev/fb0` exists, a user-space copy needs no module change.

## Not resolved

- **multiply-high:** no form.
- **the register ishr** and **`sel`/`movf`** on the A8.
- **The A8X's group-size limit above 64.**
- **The USC instruction cache between jobs.**
- **`simplefb` on the observer kernel.**

## Files

- `t1-run-order.tsv`, `t2-forms.tsv`, `t3-launch.tsv` (every launch word of the new tests), `t4-demos.tsv`, `t5-limits.tsv`.
- `t6-module-patch.md`: multi-job, extra data pages, the draw step.
- `j81_kernel_library.py`: extended with `forms32`, `lim48r16`, `saxpy256`, `matmul16` and `mandel32`.
- `reference.py`:
  - `check DIR` compares it with the `.expect` files;
  - `mandel OUT.pgm` writes the expected tile;
  - `show WORDS` prints a read-back tile.
- `kernels/`: the new tests' words.
- `payloads/`: the new tests' payloads and `.expect` files.
- `mandel32-expected.txt` and `mandel32.pgm`: the expected tile.
- `check/`: `grid40.c` and its output.
- `SHA256SUMS`.
