# Research request 38 result: why the firmware sometimes doesn't take the job, and several tests per boot

Offline only; nothing touched the hardware.

## Sources

- The 11 run logs and plans, and our module `j81-gpu.c`.
- My private decode of the 19H394 LDR seg0. It holds no Apple listing; only addresses and offsets appear here.
- Our earlier results: the idle-loop, trigger and root-layout results, and the Orchard A8 comparison.
- Orchard's Linux driver: `pvr_apple_s8003.c` from request 39's context, OrchardLinux/linux `9d08503bd9`.

## Tags

- **fwdis**: the firmware decode.
- **capture**: our logs.
- **code**: our module and Apple's kext.
- **orchard**.
- **inferred**.

## Problem 1: the job not consumed

**The cause is the firmware's trace ring.** The trace ring is INIT `+0x38` → TRACE_CTL, 256 entries of 36 bytes, buffer at INIT `+0x3c`. Our host never consumes it, so it fills. Once it is full, the firmware's trace post waits forever for the host and no doorbell is serviced. A run fails when the ring fills before the firmware has taken our CL entry (rank 1 in t3; fwdis + capture + orchard).

### The evidence

1. **The firmware is sampled in the same loop at the end of every run without a fault, failed or completed.** The PCs `0x1000e684`/`0x1000e6a0` are the full-ring wait of the routine at `0x1000e61c` (t2):
   - it takes `[root + 0x38]` as the ring control;
   - it compares the host consumer at `+0` with (producer at `+0x10` + 1) & 0xff;
   - it re-reads the consumer until the host moves it.

   It has 9 call sites. Our module drains only the event ring (`f3j1p`). Log, stats and trace are never given back.
2. **The final heap change count is fixed per kind of run**, as for a ring that fills to a fixed point and then stops the firmware:
   - six of the seven completed runs end at exactly **664** changed words (store1 ends at 807);
   - both failures that measured it end at exactly **637**;
   - 664 − 637 = 27, which is about one job's own writes.
3. **The pre-job count, how far the fill had got at `f3sum`, is higher in the failures**: 416, 424 and 483, against 372–429 in the good runs. It is the only pre-doorbell field that comes close to separating the groups (t1). Every other field before the doorbell is identical in all 11 runs, apart from bring-up timing that overlaps.
4. **TXTIMER** (thread 0 CT.4, `0x04800020`, the `f3pc` word `mP[5]`) is never re-armed in the failures and in the stalled fault run (`0x8b0000`–`0x8ec9cf`). In the completed runs it is small (`0x5d000`–`0xa1000`). So the failing thread never got back to its idle loop, where that re-arm lives.
5. **Apple's kext drains the ring, and so does Orchard.** Apple's interrupt handler drains event, log and trace. Orchard gives back the four log lanes, the stats ring and the trace ring unread (consumer = producer) every 1 ms until alive, and periodically afterwards. Their code says **"A full ring stalls the firmware"** (`pvr_apple_s8003.c:1185-1260`). The firmware also notifies the host when 63 or fewer entries are free (`0x1001f4ec`).

### The other candidates

Ranked in t3. None explains the same data:
- **A lost MTS wake.** Possible in the code, but the failing PC isn't in the idle loop.
- **Fender state.** `f3j1` refuses to run unless the state is 1.
- **Pins.** Identical in all runs.
- **Record and dependency fields.** Deterministic, so they can't vary between boots.

### The one experiment (t4)

Read the three ring-index pairs, then give them back, before the doorbell and in every poll. The prediction: a failing boot shows trace consumer == producer + 1 (mod 256) at the doorbell. With the drain, every boot consumes.

The new steps:
- **`f3trc`** (read only). The ring offsets: off = (u32 at INIT `+0x28`/`+0x30`/`+0x38`) − `0xc0000000`; consumer at `+0`, producer at `+0x10`. The log lane stride is (INIT `+0x30` − INIT `+0x28`) / 4: `0x20` if the A9 layout holds, `0x30` if J81 used the A8's.
- **`f3drn`** (host write): consumer = producer for each ring, refusing if either index is 256 or more.

Also add the existing read-only `f3n2` and `f3n1` after `f3j1`. Both already exist and are allow-listed.

### Retry without a new boot (task 3)

`f3drn`, then the existing `f3dcK` (`0xb00 = 0x10` with Fender `+0x14 = 7` before it) after 1 s. A CL variant (`0x12`) is a one-line step if a DM0 pass doesn't look at the CL ring.

What can go wrong:
- **Double consumption can't happen.** The entry is taken through the consumer index once, and a kick with nothing new is an empty pass; Orchard reaches the same conclusion.
- **The watermark stays valid.** It is the job's own and unchanged.
- **The real risk is writing a ring index at a wrong offset.** So `f3trc` first, and `f3drn` refuses values of 256 or more.

### Governor pins (task 4)

Nothing in the logs ties the pins to this variance: they are identical in all 11 runs. Bisect them only after the drain makes consumption deterministic. Then go one group per boot:
1. CONTROL `+0x1028`–`+0x1040`;
2. POLICY `+0x688`/`+0x68c`/`+0x6f0`/`+0x6f4`;
3. POLICY `+0x0c` last, because it is the "keep the firmware in its power-up state" word.

## Problem 2: several tests per boot

### Several jobs in one run (task 5, t5)

This is possible with the A8/A9 rules Orchard uses: one record and microsequence, reused per job. **The drain is required.** Every completed run ends with the firmware parked on a full trace ring, so job 2 would stall without it.

| | Job 1 (today) | Job k (k = 2–4) |
|---|---|---|
| Channel page | memset, then built | keep: don't memset; it holds the firmware's watermark and stamps |
| Before writing | — | wait for stamps `+0x940`/`+0x944` = k − 1, then `f3drn` |
| Microsequence words 6, 7 | 0, 0 | 0, 0 (our microsequence is Orchard's A9 one, which keeps them 0 for every job) |
| Microsequence seq words 12, 17, 26, 34, 36 | 1 | k |
| W `+0x260`, `+0x270` | 1 | k (nothing at `+0x274`, as the A9) |
| `ring[(k − 1) % 16]` | W | W |
| Host watermark `+0x140` | 1 | k % 16 |
| CL entry | `{2, channel, 1}` | `{2, channel, k % 16}` at producer k − 1 |
| Doorbell | Fender `+0x14 = 7`, `0xb00 = 0x12` | the same |

**Done when** consumer = producer = k, both stamps = k, and `+0x100` = k % 16.

Each job's kernel should go at its own heap offset rather than overwriting code in place.

### Combining tests in one dispatch (task 6, t6)

This is safer today, because it needs no module change beyond the drain. Tests can share a dispatch when they have the same thread count, registers ≤ 8, the same binding and no branches, with each result in its own output region. Three combined kernels are added to the library:
- **`ldcombo4`**: lid4b2 + ldcopy4 + ldk6_4 + ldk32_4.
- **`vaddgid4x64`**: vadd4x64 plus the global index, which is stored first.
- **`cfcombo32`**: condodd32 + loop5. The if result is stored before the loop.

Region offsets come from a move-immediate plus the register add, never from the add-immediate under test. No jump is 256 bytes or more; that encoding is A10-only.

These can't be combined:
- different thread counts (the lid series, lid48);
- the gid×4 packing tests;
- the register-limit tests;
- `carry1`, which needs its own argument table;
- `loopdiv32`, which stays alone and last.

### Battery in at most 4 boots (task 7, t7)

1. `ldcombo4`, plus the t4 steps.
2. `vaddgid4x64`.
3. `cfcombo32`.
4. `loopdiv32`. With the multi-job module, boot 4 can carry loopdiv32, lid48, lid512 and gid16x4 as jobs 1–4.

Stop at the first failure. The region that went wrong names the part.

## Not resolved

- **The trace indices themselves were never read.** `f3trc` settles it.
- **Whether a DM0 kick makes the firmware look at the CL ring.** Use `f3clK` if not.
- **The log-lane stride on J81:** 0x20 or 0x30.
- **What fwaddr `0x04000180` is.** It is read as the host notify.

## Files

- `t1-log-diff.tsv`: every field that varies, all 11 runs.
- `t2-firmware.tsv`: firmware addresses.
- `t3-candidates.tsv`: the ranked candidates.
- `t4-retry.tsv`: the new and existing steps, and the recommended one-boot step list.
- `t5-multijob.tsv`: per-job fields.
- `t6-combine.tsv`: what can share a dispatch.
- `t7-battery.tsv`: the 4-boot plan.
- `j81_kernel_library.py`: the library with the three combined kernels added. The 35 earlier tests regenerate byte-identical.
- `kernels/`: the combined kernels' words.
- `payloads/`: their payloads and `.expect` files.
- `SHA256SUMS`.
