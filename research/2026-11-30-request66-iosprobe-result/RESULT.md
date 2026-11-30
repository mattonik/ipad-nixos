# Research request 66 result: the stage 1 iPadOS probe is written and host-tested; stage 2 is a second planned panic carrying the record as hex

Offline only. Nothing touched the hardware. I ran only my own host tests.

## Sources

- **Our 19H394 kernelcache**, UUID `cc26be6a…b090`, the same as the earlier probes:
  - the AGXG4G 3D doorbell, `0xfffffff006690f78`–`…1094`;
  - the ring-entry writer, `0xfffffff00668a6f8`;
  - the lane vtable, `0xfffffff006f2de28`;
  - the kernelcache strings.
- **The context:**
  - `probes/j81-agx-postpower-panic` and `probes/j81-page5writer` (KPF component, cave, host test and contract-test patterns);
  - the proposal, request 65, and module h96.
- **Orchard:** the J96 `M2-IOS-CAPTURE.md` (from request 65's context) and Linux `s8003` channel constants (from request 61's context).
- **The upstream `pvr_rogue_cr_defs.h`** (request 15's context).

## Tags

- **code**.
- **fwdis**.
- **capture**.
- **inferred**.

## Short answer

### 1. The stage 1 probe (`research/probes/j81-agx-3dkick/`)

**The probe files:**

| File | What |
|---|---|
| `j81_agx3dkick_shell.S` | the 30-word cave |
| `j81_agx3dkick_capture.c` | the KPF component |
| host test and wrapper | native arm64 test |
| `test_cave_contract.py` | static contracts |
| `decode_panic.py` | the panic-report decoder |
| `README.md` | site, layout, checks and run steps |

**The patch site.**
- **One word changes:** `mov w9, #0x11` (`52800229`) at unslid `0xfffffff006690ff8` becomes `b cave`. That is the instruction before the 3D MTS store `str w9, [x8, #0xb00]`.
- **The signature** `34000160 f940d668 f9468908 52800229 b90b0109 a9457bfd` occurs once in the whole kernelcache. The TA and compute doorbells differ only in the `mov` immediate.
- **No relocation is needed:** the displaced instruction is not PC-relative, and the cave never returns, so the doorbell is never rung.
- **All paths to the doorbell** pass the patched word.

**The cave makes no store, no call and no system-register write.** It reads, in this order:
1. R0 + `0x0`, `0x4`, `0x8`, `0xc`, `0x3c8` and `0x130` (R0 = `x8`, already `[[x19+0x1a8]+0xd10]`);
2. the ring entry the kext just wrote;
3. `[x23+0x120]` (the channel block) and five words of it, only if non-zero;
4. then it faults on `0x3d00`, with `brk #0x3d00` as a fallback.

**The register layout is in t1.** `decode_panic.py` turns the report into:
- unit clock modes, flagging ISP/TSP/PBE/IPP OFF;
- running units, MMU idle and events;
- the ring entry and block words.

**The KPF component:**
- **Gates:** the UUID, Darwin 21.6 / XNU 8020.241.42~8, exactly one match in AGXG4G `__TEXT_EXEC,__text`, a re-check of the matched words at finish, the branch range, and the device flag `J81_AGX3DKICK_DEVICE_BUILD`.
- **Receipts:** it prints `J81_AGX3DKICK_EMIT` and `J81_AGX3DKICK_PATCH` lines, like the earlier probes.

**Offline checks, all passing:**
- **The host test** checks the full layout, ring-index wrap, the null-block path, and that `x19`–`x23` arrive unchanged. Four deliberate mutations each make it fail.
- **The static contract test** checks: loads only, register reads before any pointer read, bounded block reads, the planned fault, and the exact single-site patch.
- **The decoder self-test.**

**A wrong guess means the patch doesn't apply** (`applied=0`, stock boot) **or a kernel panic**, then a hard reset to normal iPadOS, as with the post-power probe.

**Still to do before a run:**
- build in the Pongo environment;
- the native KPF harness (accept 19H394; refuse altered UUID, missing site, duplicated site and 19H422);
- an independent review.

### 2. Stage 2 (t2)

**The read-out is a second planned panic, not a logger hook.** The cave formats the captured bytes as hex into a static buffer and calls `panic("%s", …)`, so the data lands in the report's `panicString`.
- This avoids logging at the doorbell, where a lock may be held and IRQs may be off.
- It avoids a second hook site and any sysctl.
- It stays inside the accepted planned-panic risk class.

**What it copies:**

| Item | Size |
|---|---|
| the 3D record | `0x8c0` |
| the microsequence | `0x180` |
| the command ahead of the record | `0x40` |
| the PM control block and S record | `0x200` |

That is about 2.9 KiB, or about 5.8 KiB of hex, with the record first. The `panicString` truncation length is unknown.

**Address translation:** firmware VA → kernel VA = `x6 − x7 + fwva`. That is valid only if stage 1 shows the record pointer (block `+0x204` in Orchard's model) lies near `x7`. **Stage 2 depends on stage 1's words.**

**Region headers are left out at first:** they are GPU VAs with no kernel mapping known.

**Still to locate:** the `panic()` entry, via the panic format string's caller in our kernelcache.

**Risk:** a wrong translation reads unmapped memory. That is a kernel data abort, so the same panic, with `far` saying where.

### 3. The call chain (question 3)

**Decoded:**
- **The 3D doorbell is vtable slot `0x148`** of the lane class (vtable `0xfffffff006f2de28`); TA is `0x140`, compute `0x150`. Function `0xfffffff006690f78`: `x0` is the lane, which holds the ring control at `+0x2d8`, the entries at `+0x2e0`, the Fender object at `+0x160` and the RGX object at `+0x1a8`.
- **`x1` is the channel object.** It holds:
  - its firmware block at `+0x120`;
  - a pending-completion ring at `+0x168`/`+0x170`/`+0x174`;
  - the last stamp at `+0x118`;
  - the owner at `+0x18`, whose `+0xdd8` firmware object's vtable slot `+0x1a8` turns a kernel buffer into its firmware VA.
- **`x2` is the job's stamp value**, written to entry word 2 and to the channel's `+0x118`.
- **The ring writer** waits while the 8-bit ring is full, writes `{1, FW VA(block), x2}`, then publishes the producer.

**Unknown:**
- the meaning of `x3`/`x4` (the writer ignores them);
- the callers of slot `0x148` (dozens of `[x8,#0x148]` call sites belong to other classes; telling them apart needs class tracing);
- whether iPadOS's first 3D job comes from backboardd's first composition or from SpringBoard. Stage 1 fires on whichever comes first, which is fine for its purpose.

### 4. The replay plan (t3)

1. **A stage 2 capture becomes a `.gfx`** with Apple's record words in the payload blocks (`td_block32` / `td_block64` and new tail blocks).
2. **Relocations:**
   - firmware VAs (`0xc0xxxxxx`) → our META addresses;
   - GPU VAs → our programs, tables and target;
   - physical PM page numbers → our pool.
3. **Per-boot values** (slot, pm_id, seq, stamps, timestamps, channel object) are replaced with ours.
4. **Bisect in six groups:**
   - G1: the `W+0x3a0` loader block;
   - G2: the `W+0x58` loader block;
   - G3: the start-op and branch words;
   - G4: the record tails;
   - G5: the PM control block and S record;
   - G6: boot-time state such as CLK_CTRL.

   One six-shot boot gives the first split.
5. **Missing piece:** programs and streams need stage 3 (user side) or our own, because the firmware record only points at them.

### 5. Stage 3 (t4)

**Feasible, lower risk, but it never sees the firmware record.**
- **J96 did it** on iPadOS 15.8.3 with palera1n beta3 rootless, after listing the AGX user clients in the app's entitlements (AGXCommandQueue, IOAccelCommandQueue2, AGXSharedUserClient for AGXG4P).
- **19H394 is 15.8.5, the same family.** The AGXG4G client names are presumably the same, but unconfirmed.
- **It ranks third:** best for Apple's VDM stream, PPP state and programs, plus proof that the render worked (target bytes). It is no substitute for stage 2.

### 6. Cheaper routes (t4)

**None exists in 19H394.** All 50 `gpu_`/`agx_` boot-args in the kernelcache are tuning, timeout, panic-on-hang/recovery or synchronous-mode switches; none dumps commands or records. `AGXEventMachine::dumpAllStampDebugInfo` dumps stamps only, and `panic_on_gpu_hang` fires only on a hang.

## Ranked next steps

1. **Batch CK on Linux** (module h96).
2. **Stage 1:** Pongo build, KPF harness and review, then one iPadOS boot. Decode with `decode_panic.py`.
3. **If CLK_CTRL matches ours:** stage 2, after locating `panic()` and confirming the record translation from stage 1's `x13`–`x16`.
4. **Stage 3 in parallel** if streams and programs are wanted.

## Files

- `t1-stage1-registers.tsv`.
- `t2-stage2-plan.tsv`.
- `t3-replay-bisect.tsv`.
- `t4-alternatives.tsv`.
- `probe/`: a copy of `research/probes/j81-agx-3dkick/`.
- `SHA256SUMS`.
