# Request 102 result: the firmware never starts the DC entry; our 3D record puts the retirement block 0x10 too high; TAKEN is not waited for

## Sources

- **The patched driver.** I applied series 0002-0013 (request-101 folder) and the amended 0014 to a copy of the request-92 tree, which already has 0001. The result matches the amended 0014's post-image hash 36dc0450. P:n means line n of the patched `pvr_apple_s8003.c`; other files are named.
- **The request context:**
  - the stage-C3 and C4 notes;
  - the amended 0014 (`t7001_dc_report`, op 0xf);
  - the stage client `a8-gpu-drm.c`;
  - our request-101 result.
- **The private decodes** (`j81-private-decodes`; addresses, offsets and constants only):
  - `fw/s0.dis` and `fw/cm.dis`, plus the raw `fw-regions/80000000.minim.dis` for storage words;
  - `kext/agx.dis` (AGXG4G);
  - the kext's `__TEXT.__const` for two constant pairs.
- **Orchard docs:** BRINGUP §8 and HARD-PROBLEMS F4/P1, already read for request 101.
- **Decoder limit:** `minim.py` (`tools/`) rejects MiniM "multi with extension" GET/SET forms and leaves them UNKNOWN. Two such instructions sit in the 3D retirement (cm 0x80001018 and 0x80001020).

## Tags

code / fwdis / orchard / capture / inferred, as before.

## Short answers

### 1. Where it blocks, and whether the 3D's retirement waits for the host (t1)

**The firmware blocks before it starts the DC entry, not inside the DC handler (fwdis, capture).**
- **How the slot handler works.** The type-3 handler (s0 0x10002194) does three things before it can wait on anything:
  - it masks interrupts (0x10020e88);
  - it makes one register store: RGX 0x1200 + 8·slot gets the root from the table at CONTROL +0x1048 (0x10019344);
  - it copies TAG_HOST[slot] to TAG_SEEN[slot] (the table at INIT +0x458).
- **Where its waits are.** Only after that copy does it flush and invalidate: the SLC flush (0x3818 = 0x10, then a poll of 0x3820), BIF 0x12a0 = 0xc and 0x1348 = 1 (cm 0x80008c34). Each poll goes through the timeout helper 0x80009f74.
- **Our capture.** TAG_SEEN[2] stayed 0 against host tag 0x400000. So the handler never ran for that entry.
- **Why that means no DM0 pass.** The DC ring is the first ring of every DM0 pass (0x1000250c, consumer called at 0x100025a8). So no DM0 pass reached the DC consumer after the entry was published.
- **r2 shows the same thing without any DC.** Its second TA (also DM0) was never taken either (q4).

**What stops the DM0 passes is still open, but narrowed (fwdis, capture).**
- **Already clean:** the `0x1000374c` busy words (TA +0x830, 3D +0x77c, CL +0x75c), which the run-2 `dc_report` shows as 0.
- **Still unread gate inputs:**
  - POLICY +8 (0x1000b40c): ≤ 1 passes; 2 passes with +0xc = 4 and priv +0x244 = 0; ≥ 3 refuses.
  - Lockup object 0x4b word 0 (0x1000cf20): must be 0.
- **The other two possibilities:** a blocked thread 0, or a lost trigger.
- **How RGX 0xb08 separates them.** The idle loop writes 0xb08 = 0 before every sleep that follows an MTS wake, whether the gate passed or not (cm 0x80009be8-0x80009c0c).
  - 0xb08 returns to 0 after a host write of 2 and a kick: thread 0 is alive and the gate refuses.
  - It stays 2: thread 0 is stuck.
  - The C4 note says only "no effect", so this is not yet answered.

**The retirement needs no host write. The "0 1" stamps come from our record layout (fwdis, code, capture).**
- **What op 0x26 does** (interpreter table cm 0x80004924 → 0x80004d18 → 0x80006f7c):
  - it waits on event 0x100 (PM_3D_MEM_FREE);
  - it adds 1 to PM control +0;
  - it writes **only the finish stamp**;
  - it then goes on to the end op 0x17, which writes no stamp (0x8000515c).
- **Who writes the mirror stamp.** The retirement scan of the 3D object (cm 0x80000d2c, run from the DM pass at 0x10002724).
  - It moves the stamp block at **record +0x878** (base computed at cm 0x80000ff4, moved by the MGET/MSET pair).
  - It then writes the PM feedback through s0 0x10005cd8.
- **What Apple writes there.** Apple's 19H394 kext fills the 3D record tail at +0x878, +0x87c (two computed addresses), +0x880..+0x88c and +0x890 (kext 0xfffffff00666c9a8-0xfffffff00666ca04).
- **Apple's 3D microsequence uses offsets 0x10 lower than ours** (kext 0xfffffff006697b00; constants {0x3a0, 0x58} and {0x7e0, 0x7e4} at 0xfffffff0057c2e38/e40):

| Word | Apple 19H394 | Ours (A9 form) |
|---|---|---|
| start/finish branch pair | W+0x7e0 / 0x7e4 | W+0x7f0 / 0x7f4 |
| start [7], finish [8] | W+0x868 | W+0x878 |
| start/finish branch word | W+0x6c8 | W+0x6d8 |
| timestamp result | W+0x89c | W+0x8ac |
| timestamp pointers | W+0x8a4 / 0x8a8 | W+0x8b4 / 0x8b8 |
| retirement stamp block | +0x878..+0x890 | +0x888..+0x8a0 |

- **What our record holds.** The A9-form record (`s8003_job_write`, P:2576-2584) has the block at +0x888..+0x8a0 and zeros at +0x878..+0x884 (memset at P:2417). So the firmware's mirror store gets a zero address and value: hence fragment "0 1".
- **The TA and CU retirements match our layout:** TA at +0x52c (cm 0x800035c8), CU at +0x258 (cm 0x80001d44). Hence "geometry 1 1".
- **The retirement did run.** "taken 0" proves it. TAKEN is 1 from the build, and its only clearer, 0x10005cd8, is called only from this retirement (cm 0x80001038).
- **Unknown:** where the zero-address MSET landed, and whether that store is what stops the DM0 passes.

### 2. TAKEN (list +0x60) (t2)

**The firmware reads TAKEN in one place and never waits on it (fwdis, capture).**
- **The reader.** The scene-end feedback writer s0 0x10005cd8(S, PM control), called from the 3D retirement. It uses F = [S +0xb8] = list +0x40.
- **If TAKEN != 0:** it zeroes F +0, +4, +8, +0xc and TAKEN, so a new report starts.
- **Then, in every case:**
  - S +0xbc = S +0xbc + S +8 + 4·S +0. That gives 0x11 = 9 + 8 for the triangle, as captured.
  - F +0 = max(F +0, S +0xbc).
  - F +4 = max(F +4, control +0x20 - control +0x24 - 1).
- **The other two words** (F +8 and F +0xc) are event counters (0x10005dbc, 0x10005e14).
- **What TAKEN = 0 after a 3D means.** "Usage 3" with TAKEN 0 is a normal pending report. The next scene end accumulates maxima instead of restarting.
- **TAKEN = 1 is not required** after a render with `a8_pm_grow` off. Setting it by hand should change nothing.
- **Orchard's 0x10008150 is the A8's address.** In 19H394 that address is in a different function, which reads x +0x70c and zeroes x +0x5ec..+0x600.
- **A second host word is read at the retirement:** list +0 is compared with control +0 (the firmware's scene count) at cm 0x80001040.
  - When they are equal, the firmware releases the PM ids (0x80001220 → s0 0x10005b70, current ids set to 0x7f).
  - Ours stays 0, so the PM is never released at a scene end (inferred).

### 3. Park VM, destroy commands, Apple's DC use (t3)

**The park VM's missing PM stack/aux mappings are not this wedge (capture, code, fwdis).**
- In the C4 triangle run the failing DC was run 2's **attach** {3, 2}. Run 1's VM was still alive, so no park had been sent.
- The retirement's PM writes go to META addresses in root and shared memory (S +0xb8, control), not through a VM slot.
- A park VM without the stack/aux would show only as an MMU fault on a deferred write-back.

**No render-context or HWRT destroy is needed for the DC ring to be served.** Nothing in the gate or the DC consumer depends on one (fwdis).

**The firmware takes DC types 3-10** (table s0 0x10001d80; 3 → 0x10002194, …, 10 → 0x10001dc0):
- **3:** slot load.
- **8:** none.
- **4-7:** configuration and power words.
- **9:** acts on the current PM object (0x10005c70 / 0x10005648).
- **10:** decrements +0x40 of the object at entry +8 and acts at zero.
- So 9 and 10 are the likely Apple "PM" and "release" commands (inferred).

**Apple's DC writer is kext 0xfffffff0066914dc.**
- It waits while the ring is full, copies the 20 bytes, advances the producer, and writes MTS 0x10 only when its flags & 3.
- It is called only virtually (vtable slot +0x160, vtable data at 0xfffffff006f2de28). Which types Apple sends at scene end or context destroy is **unknown**.

### 4. The 5.7 s second batch (t4)

**It is the 5 s drm-scheduler timeout plus a GPU reset, not the 3 s DC timeout (code, inferred).**
- **The reset path:** `APPLE_QUEUE_TIMEOUT_MS` 5000 (`pvr_apple_queue.c:25`), then `pvr_apple_reset` (`pvr_apple.c:2267-2303`, `gate_off_ms` 40 at P:7811) and the firmware restart.
- **No DC is sent inside one VM.** `s8003_vm_attach` returns at once for an attached VM (P:1900).
- **What r2 really shows.** The second TA was published and never taken. So the DM0 pass was already dead after pair 1's 3D: the same wedge, with no DC and no new VM involved.
- **The second "PASS" is false.**
  - `RPL_BARRIER` (`a8-gpu-drm.c:765`) does not refill the target with the sentinel.
  - `submit_batch` (line 551) ignores fence errors.
  - So the second check reads pair 1's pixels.
- **To confirm:** check the r2 dmesg for "hang: geometry" followed by "resetting the GPU".

### 5. Ranked separators, one per firmware restart (t5)

1. **Rank 0, no restart needed: extend `t7001_dc_report`.** Add POLICY +8/+0xc/+0x34, object 0x4b words 0..9, CONTROL +0x1c and the 3D record +0x868..+0x8bc. Then write RGX 0xb08 = 2, kick DM0, and read 0xb08 and 0xb10.
2. **The 19H394 3D tail (the best experiment).**
   - **Change, A8X frag only:**
     - work +0x878 = stamp;
     - +0x87c = stamp + 4;
     - +0x880 = seq;
     - start [7] and finish [8] point at W+0x868 instead of W+0x878;
     - +0x868 = 0 (drop the A9 fixed word 0x08002358 for the A8X).
   - **Why the extra step.** Op 0x26 branches on the word its arg +0x1c points at (cm 0x80007090), so that word must stay 0.
   - **Outcomes:**
     - "1 1" and run 2 renders: the misdirected retirement store was the wedge.
     - "1 1" but -110 again: the record is fixed, but the stop is elsewhere (use rank 0's words).
     - Still "0 1": the block's other words matter too; also copy +0x884..+0x890 as Apple's.
3. **DC NONE before the attach.** Predicted not taken. If taken, only type 3 is refused, which the decode argues against.
4. **PLATFORM +0x254 = 1.** A type-4 record would name an engine counted busy without progress. The captured busy words predict none.
5. **Skip park.** Predicted no change: the attach already fails without a park.
6. **TAKEN = 1.** Predicted no change (see q2).
7. **Reset 0x8388.** Predicted no change.
8. **`.touch`.** Predicted no change.

Also fix the r2 runner: refill the sentinel at the barrier and check fence errors.

## Not verified / unknown

- **The exact registers of the MGET/MSET pair** at cm 0x80001018/0x80001020 (and the TA pair at 0x8000360c-0x80003624). `minim.py` does not expand them. "The stamp block is read at record +0x878" comes from the base computed at 0x80000ff4, the kext's record writer and the "0 1" capture together, not from the instruction decode.
- **Where the zero-address store landed,** and whether it causes the stop.
- **Who sets POLICY +8 or object 0x4b word 0.** No direct store was found by offset.
- **Whether RGX 0xb08 returned to 0** in the C4 poke.
- **Which DC types Apple's kext sends at scene end or context destroy.** Its DC writer is only called virtually.
- **Apple's value at record +0x868.**
- **What list +0 means.** "Release after scene N" is an inference from the compare at cm 0x80001040.
- **The r2 dmesg itself.** The 5 s + reset reading is inferred from the code and the 5.7 s timing.

## Files

- RESULT.md
- t1-where-it-blocks.tsv
- t2-taken-and-pm-feedback.tsv
- t3-scene-end-commands.tsv
- t4-second-batch-delay.tsv
- t5-ranked-separators.tsv

## Reviewer check (2026-12-03)

**Two independent cross-checks support the record-offset finding.**
- **The firmware side.** The rebuilt core-memory decode shows the routine starting at 0x80000d2c forming the record address with `ADD …, #0x878` at 0x80000ff4. So the firmware's retirement reads its stamp block at record +0x878. Orchard's A8 `t7000_3d_write` writes its stamp words at work +0x870/+0x874/+0x878, the same place.
- **The kext side.** Request 68 already found that Apple's 19H394 kext puts its 3D start-op pointer arguments 0x10 lower than our A9-form record: W+0x7e0/0x7e4/0x868/0x6c8 against our 0x7f0/0x7f4/0x878/0x6d8.
  - At the time this was called harmless, because both sides pointed at zero words.
  - The 3D record's whole tail block is A8X-specific (0x10 lower than the A9 form). That fits this result's rank-2 fix: move the stamp block to +0x878 and repoint the op words.
