# Research request 47 result: making the end of a compute job wait for the USC

Offline only; nothing touched the hardware and no fetched code was run.

## Sources

- **The context:** runs 128 and 129, module h77, the library, and Orchard's A8/A10 notes.
- **Orchard's Mesa compute path** (OrchardLinux/mesa `7df85604e5`, read in request 36): `pvr_arch_g5p_compute.c` and `g5p_end_barrier.h`; also the context's `g5p_usc.c` and `g5p_cdm.h`.
- **Our 19H394 firmware decode**, core memory (fwdis).

## Tags

- **code**.
- **fwdis**.
- **orchard**.
- **orchard-mesa**.
- **capture**.
- **inferred**.

## What the end of a compute job is

### The firmware waits for one hardware bit, and nothing else (t2, fwdis)

The compute finish op `0x33` (function `0x80007408`), the last op of our 39-word microsequence:
1. calls `0x800086f0`, which writes RGX `0x3818` = 8 (an SLC flush request; our `f3j2r` writes 1 there) and tests `0x3820` bit 2;
2. tests **RGX `0x4a0` bit 1**; while it is set, the op returns and the dispatcher retries it;
3. once it clears, clears three words of the channel object and writes the stamp (seq to channel `+0x944`).

**Nothing in this path waits for the USC or fences memory.** So the job ends when the CDM's own status bit clears. Anything that should hold the end back has to be in the stream's tail, which the CDM runs before it finishes. The name of `0x4a0` is unknown.

### Our tail against Apple's (t1)

Our stream ends with K3, an empty USC task on all clusters, then K4, a fenced PDS DOUTC task. **These are exactly AGXMetalA8's last two records** (Orchard's iPod touch 6 capture). Apple's A8 has **a third record before them, K2:** "a DMA of 12 dwords from a driver buffer at `0x1_00000000` and a USC program". Orchard's A8 path leaves it out, and we did too.

On the A9 and A10 this record is **the compute flush program**, which iOS runs after every dispatch:
- **The task:** all clusters, K0 `usc_common_size` 1, `pds_data_size` 1; K1 `sd_type` USC, shared (`0xa`).
- **Its PDS:** DOUTD of a 16-byte source `{0x40, 0x10, 0, 0}` into common dwords 0–3, then a DOUTU.
- **Its USC program:**
  1. `r1 = s1`, `r0 = s0`;
  2. device fence `c310 0100 0100 1000`, then `004d`;
  3. the fence again;
  4. a zero-word emit with code 0xb (`011c b800`), then `004d`;
  5. a branch to +64, padding, END.

Orchard found that **without it, the A9 lost the last workgroups' stores: they never reached memory.** A10's iOS flush kernel (shader 37) has the same fence and emit words.

**Ranking.** Our failures are stores that are dropped, not delayed (run 129: nothing two seconds later), from long kernels only. That fits a tail that doesn't hold the job's end until the USC work and its stores are done:
1. **The missing flush task (K2)**: the leading cause;
2. a fence inside the kernel;
3. the `c401` USC fence (A10's word; unknown on the A8).

## The test ladder (t3)

One boot each; stop at the first PASS.

| Step | Payload | Adds to spin256 |
|---|---|---|
| 0 | `spin256early` | **diagnostic:** a marker stored before the loop at C[256+g], the sum after it. The marker alone landing means running tasks are cut off; neither landing means stores are lost on the way to memory |
| 1 | **`spin256f1`** | K3 kicks **the compute flush program** (DMA + two fences + emit 0xb) on all clusters, in place of the empty program |
| 2 | `spin256f2` | a device fence `c330 0900 0900 1000` + wait after the kernel's own store (Apple's kernel form, operand = the store's address pair: inferred) |
| 3 | `spin256f3` | K3's empty program becomes `c401` (A10's word) |
| 4 | `spin256f4` | the fenced K4 kicks `c401` through a DOUTU (iPadOS's A10 tail) instead of DOUTC |

**If step 1 passes,** run `matu4f1`, `matmul16uf1`, `matmul16f1` and `spin4096f1`: the same kernels with the flush tail. Then re-check one short test (saxpy256) before making the tail the default.

**If all four fail,** the next candidates are Apple's own K2 (its 12-dword source and program words: not in the files) and K2 as a separate fifth record (module change below).

### The words, as they replace ours (spin256f1)

The stream's K3 record (words 14–16) becomes `00040004 0000009a 000000b0`; everything else is unchanged.

| Image offset | Contents |
|---|---|
| `+0x090` | PDS data `000000c0 00000003 90000004 00000000 000002a0 00000010 00000000 00000000` (source VA, DOUTD control, DOUTU of `+0x2a0` with 8 registers) |
| `+0x0b0` | PDS code `f0020000 f4000202 d3000000`, our tested DOUT encoder |
| `+0x0c0` | the source `{0x40, 0x10, 0, 0}` |
| `+0x2a0` | the USC program (33 words): `0198 0302 0185 4100 0154 0038` (r1 = s1, our tested move form), `0198 0300 0181 4100 0154 0038` (r0 = s0), `c310 0100 0100 1000 004d c310 0100 0100 1000 011c b800 004d`, `0100 0110 0000` (to +64), `c000` ×5, `8000` |

- These offsets sit in image slots no payload uses (`0x090`–`0x0ff`, `0x290`–`0x2ff`).
- **The stream stays 29 words** (`0x74` bytes, inside the module's `0x80` cap). So steps 0–4 need **no module change**.
- **Status per word:**
  - the PDS and move forms: tested;
  - the fence and emit words: iOS captures on the A9 and A10 (Orchard), new on the A8;
  - the source `{0x40, 0x10}`: iOS's A9 value. Apple's A8 K2 source is not known.

## Module side (task 6)

**Steps 0–4 need nothing new from h77.** The tail is all inside the payload: stream words, heap image, PDS in the image.

**Only if a separate K2 record is needed** (five records, 36 words = `0x90` bytes):
- `f3_job` refuses a stream longer than `0x80` (the J2 block keeps the stream at `+0x40`, PDS at `+0xc0`, image at `+0x100`).
- **Proposed:** a `J2P2` magic that moves the stream to `+0x100` with up to `0x100` bytes. That area is unused whenever the image comes from its own page (`usc_len > 0x300`, as in every library payload).
- About 10 lines in `f3_job`, with no change to the record, the microsequence or the kick.

## Impact (t4)

The winning tail should fix every long kernel: matk3/4/8, matmul16, matu4, matmul16u, spin256/4096, and mandel32 when it runs alone. **Keep:**
- request 46's 16-job matmul as the fallback;
- `mandel32k7` for multi-job runs (the TEXAS fault there is request 41's).

## Generation

- **The earlier tests regenerate byte-identical:** all 92 from request 46, and the context's payloads.
- **101 tests in all**, every one emulating to MATCH; `mmj01`–`mmj15` match in a chain.
- **New:** `spin256early`, `spin256f1`–`f4`, `matu4f1`, `matmul16uf1`, `matmul16f1`, `spin4096f1`.
- **How the tail variants are built:** a test's `tail` key (`flush`, `c401k3`, `c401k4`) calls `tail_variant()` after the standard image and stream are built. Other tests don't pass through it.
- **The emulator change is additive:** it steps over the fence word, and only the kernel runs in it.

## Files

- `t1-end-protocol.tsv`: our tail against Apple's A8 and iOS's A9/A10, record by record.
- `t2-firmware-completion.tsv`: the compute start/finish ops and what ends a job.
- `t3-ladder.tsv`: the ladder, with what PASS and FAIL mean.
- `t4-impact.tsv`: per kernel, whether the tail should fix it, and what to keep.
- `j81_kernel_library.py`: with `flush_program()`, `c401_program()`, `tail_variant()`, `k_spin_fence()` and `k_spin_early()`.
- `emu.py`, `emu_count.py`.
- `kernels/`: the kernel words; the tails are in the payload images.
- `payloads/`: the new payloads and `.expect` files.
- `SHA256SUMS`.
