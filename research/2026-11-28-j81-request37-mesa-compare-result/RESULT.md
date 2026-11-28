# Research request 37 result: the request 36 kernel library against Orchard's A8 compiler

Offline only; nothing touched the hardware and no fetched code was run.

## Sources

- **Orchard's Mesa fork**, OrchardLinux/mesa `7df85604e5`.
  - This request's context: `g5p/*`, `vulkan/pvr_arch_g5p_compute.c` and the `pvr_g5p_compute*` headers, and `apple-a8.h`. The four files I had fetched in request 36 are byte-identical to the context copies.
  - The same commit's `g9p/g9p_isa.h` and `g9p_compile.c` (public), read in request 36. They matter here because compute on the A8 is compiled by the G9P compiler in its A9 mode: `pvr_arch_g5p_compute.c:93` calls `g9p_a9_compile_compute()`, and `g5p/README.md:18` says so. `pco_g5p_general.c` has no compute path.
- **Upstream Rogue register definitions** (`pvr_rogue_cr_defs.h`) for the fault decode.
- **Our own runs:** run 102's log (lid4) and the battery notes.

## Tags

- **orchard-mesa**: Orchard's Mesa source.
- **capture**: our runs.
- **source**: the upstream Rogue headers.
- **inferred**.

## Method

The comparison is mechanical:
- lid4, ldcopy4, ldk6_4 and ldk32_4 were emitted with Orchard's own C encoders (`g9p_isa.h` in A8 mode, compiled locally with a stub allocator). The emit order is the one Orchard's compute compiler uses (`check/seq.c`).
- The result was diffed word by word against the library.

## Short answer

1. **The loads are identical.** Orchard's A8 load is `2510 05(2d) 01(2p) 0020` (`g9p_isa.h:468-484`, "every load and store of the 25 kernels"), followed immediately by `004d` (`g9p_compile.c:2058-2072`). The result register is then read directly. All four kernels equal Orchard's output through the end word. Mesa only adds `c000` padding after `8000`, which never runs. So there are no corrected words.
   - G5P, the graphics backend, has no A8 load. Its memory forms are the A9's, which store nothing on the A8.
2. **The launch matches Mesa field for field** (t2): K0, the PDS programs and data, KERNEL3–5 and 8, the thread-count block, the end of pass, and no extra records for a plain dispatch. Two differences, both harmless:
   - Our binding places control words in Apple's slot layout (dword 2T + 2k for transfer k of T); Mesa packs them (2T + k). Both work because the DOUT names its control dword.
   - We keep address pairs even. G5P requires that; Mesa's compute allocator doesn't.
3. **Nothing in our launch passed by accident.** One gap matters, though: ldcopy4 is the first test that binds two buffers (three transfers, prologue `8191`, buffer 1 at dwords 2–3), and runs 99–102 used only one. A failure there would not separate the binding from the load. So two discriminator tests are new:
   - **`lid4b2`**: lid4 with two buffers bound and no load. Run it before ldcopy4.
   - **`ldk6_outpg`**: loads the sentinel from the output page, whose stores are proven, and expects `0xdead002b`. Run it only if ldcopy4 fails.
4. **The ALU encodings agree with Mesa** (t3): add (register and literal), the literal shift, multiply, and, the compares, the mask-stack operations and the jumps. Three points:
   - Mesa has **no native A8 64-bit add**. G5P refuses one by name, so the carry build is the only form, and it ran on J81 in run 102.
   - **Mesa's compute compiler still emits the register subtract (`3199 … 00a5`) on the A8.** Its own G5P backend lowers x − y to x + y × −1 because that op returns x on the A8. Keep avoiding it; the library already does.
   - **G5P's jump word 2 carries offset bit 16, where G9P's carries bit 24.** The two are identical below 64 KiB.
5. **TEXAS `0x143c = 0xe07` decodes fully** (t4). Read as REQ_STATUS high: ADDRESS[39:32] = 7, TAG_ID 14, TAG_SB 0, RNW 0. That is a **write to `0x7_00000000`**. `0x1430 = 0x1001` adds FAULT in page catalogue (context) 1, with a 4 KiB page, not read-only. USC data faults latch in the TEXAS BIF, not BIF bank 0, so request 36's t6 needs that correction. Tag 14's requester name is not public.
6. **A8X:** `apple-a8.h` is BVNC 3.10.4.5 with 4 clusters. Our IDs give 7.5.8.3 by the same rule, which means 8 clusters, as the third party says.
   - Mesa's compute code reads no cluster count.
   - Its residency budgets are the A8's own.
   - The other limit values are marked "A9 placeholders".

   So the per-workgroup limits are **unknown for J81** (t5). The "record size" difference is the firmware job ABI: the iPod's compute record is 0x298, J81's firmware uses the A9's 0x290, and the CDM, PDS and USC are unaffected.

## Q1: loads (t1)

The diff, word by word, is in t1. Two further points:
- **The order is the same.** Orchard waits right after each compute load and keeps the address pair reserved until the wait. We do the same, then reuse r2:r3 for the next address.
- **The wait word is the same.** G5P's `g5p_usc_wait` is `{0x4d, control}`, and the A8 uses counter 0 only.

ldcopy4's other new pieces are each covered by a step that runs before or with it:
- prologue `8191`: lid4b2;
- buffer 1's dwords s2/s3: lid4b2;
- three binding transfers: lid4b2;
- the heap's page flags for USC reads: ldk6_outpg.

## Q2: compute launch (t2)

Everything matches except:
- the control-word placement, where both forms are proven;
- the `0900` store skip. Mesa's compute compiler does not emit it; Apple's A10 compiler does, and runs 99–102 passed with it.

KERNEL8's shared-memory term uses 4 × (4 + shared dwords) = 16 bytes in Mesa too, so it never limits these tests. Mesa adds no records for a plain A8 dispatch: no barrier task, no spill, no device fence.

## Q3: ALU forms (t3)

Every form the later tests use matches Mesa. Of those not yet run on J81, add-immediate, and, the compares and the stack/loop operations stay "test first", as in request 36.

## Q4: 0xe07 (t4)

Fully decoded above, using the Rogue REQ_STATUS layout (ADDRESS is bits 39:4). If run 100 stored to the fixed-address payload's `0x700000000`, the decode matches it exactly.

## Q5: A8X (t5)

**Unknown** everywhere Mesa only describes the A8. Nothing in the compute launch depends on the cluster count, and the cluster mask `0xff` in our compute record already fits 8 clusters.

## Changes to the library (t6, in order)

1. **No kernel words change.**
2. **Add lid4b2 and run it before ldcopy4.**
3. **Add ldk6_outpg** as the follow-up if ldcopy4 fails.
4. **Read the TEXAS BIF for USC data faults.**
5. **Never use `a5` as a subtract.**
6. **Keep pairs even.**
7. **Optionally pad after `8000` with `c000`.**
8. **Treat t7's limits as unknown on the A8X.**

The new battery order is: lid16, lid32, **lid4b2**, ldcopy4 (then ldk6_outpg only if ldcopy4 fails), ldk6_4, ldk32_4, then as before.

## Files

- `t1-load-compare.tsv`: ldcopy4 and the add steps, against Mesa's emitters and lines.
- `t2-launch-compare.tsv`: the launch, item by item.
- `t3-alu-compare.tsv`: the ALU, shift, address and control-flow forms.
- `t4-texas-decode.tsv`: run 100's fault registers.
- `t5-a8x.tsv`: A8 against A8X.
- `t6-library-changes.tsv`: the changes, in order.
- `evidence.tsv`: file:line pointers with short extracts.
- `j81_kernel_library.py`: request 36's generator plus `lid4b2` and `ldk6_outpg`. All 33 earlier payloads regenerate byte-identical.
- `kernels/lid4b2.txt`, `kernels/ldk6_outpg.txt`: the new tests' words.
- `payloads/`: the new tests' payloads and `.expect` files.
- `check/`:
  - `seq.c` emits the four kernels with Orchard's encoders;
  - `seq-orchard-c.txt` is its output;
  - build it with Orchard's `g9p_isa.h` and `ralloc-stub.h` as `util/ralloc.h`.
- `SHA256SUMS`.
