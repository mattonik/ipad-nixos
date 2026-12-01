# Research request 72 result: the type-4 record says "3D context waiting on event mask 0x8" and nothing more; the watchdog can't see the hardware stage, but the firmware's poll op can

Offline only. Nothing touched the hardware.

## Sources

- **Our 19H394 firmware decode** (private; addresses and offsets only):
  - the lockup checker `0x1000cb9c`;
  - the record builder `0x1000ce64` and the post path `0x10020134`;
  - the per-context byte builder `0x10012ec4`;
  - the engine helpers `0x100015c4`, `0x100016e8`, `0x1000374c` and `0x10001958`;
  - the flag-clear `0x1000cf9c`.
- **Orchard Linux `9d08503bd9`:** the type-4 comment (A8 firmware `1000f538`, `100290a4`, `10017c54`).
- **Orchard Mesa PR 23** (A7 lockup).
- **The context:** batches LD and LD2, the builder's ROOT block list, g2ctx.

## Tags

- **code**.
- **fwdis**.
- **orchard**.
- **capture**.
- **inferred**.

## Short answers

### 1. The record (t1)

**`0x1000ce64` builds it:**
- `+0` = 4.
- `+0x08` = 1: written by an instruction the disassembler could not decode, right after it loads the first locked engine from the lockup block. Either the engine index (1 = 3D) or Orchard's "watchdog arm"; both readings say the same thing here.
- `+0x0c`/`+0x18`: a field of the 3D engine's current job, found through `0x10001958`; both 0. Their meaning is **unknown**.
- `+0x1c`: the checker's argument (0).
- `+0x20`/`+0x24`: from `0x10012ec4`.

**`+0x24` holds one byte per DM runner context** (scheduler object E = `[GbP+260]`, contexts `0x2e8` bytes apart from E + `0x30`):
- bit 0 = ctx `+0` & 1;
- bit 1 = ctx `+4` & 1;
- bit 2 = ctx `+0xc` ≠ 0;
- bits 7:3 = ctx `+0x10`.

**Byte order:**
- byte 0 = context 1 (E + `0x318`);
- byte 1 = context 0 (E + `0x30`);
- byte 2 = context 2;
- byte 3 = context 3.

**Byte 1 (`0x05`) is the 3D runner context that g2ctx already dumps** (heap `0x177c8`):
- `+0xc` = 8 is the awaited event mask (flag `0x8` = PIXELBE_END_RENDER, g2ctx word 3: 0 → 8);
- `+0x10` went from `0x10` to 0 (word 4).

**`0x81`:** an enabled, idle context with `+0x10` = 16.

**So bit 2 means "waiting on an event mask".** It is the `0x201` wait itself, not an earlier stage.

**`+0x20` = 8** encodes E `+4` = 4 and E `+0` bit 0 = 0. Its meaning is **unknown**.

### 2. What the watchdog measures (t2)

**Only firmware state, never the hardware:**
- **Per engine** (the TA/3D/CL blocks root `+0x64`/`+0x68`/`+0x6c` point to, which are our heap blocks BLK990, BLK8E0 and BLK8C0): a busy word (3D `+0x734` ∈ {1, 2, 3}) and a lockup flag (3D `+0x77c`).
- **The lockup block** (BLK28): `+0` state, per-engine counts, the first locked engine.
- **How it fires:** when a busy engine keeps its flag across checks, the state goes to 2 and `0x10020134` builds the record, flushes (a 32-line zeroing loop at META `0x04400040`, inferred to be the cache), posts it and raises the host interrupt.
- **Unknown:** what sets `+0x77c` (no direct store by offset was found).

**It waits only for the completion event:** for the 3D, flag `0x8` from PIXELBE_END_RENDER. No ISP, PDS or PBE status is read.

### 3. What `0x05` can single out

**Nothing beyond "the 3D job is parked at its event wait".**
- **The A7's EVENT_PIXEL_PDS_INFO hang reported the same class:** type 4, the TA/3D watchdog, locked 3D, no MMU fault (Mesa PR 23). Its bytes are not published.
- **So the record cannot tell an ISP, PDS-allocation or PBE stall apart.** It only rules out an MMU-fault lockup and a TA problem.
- **For the stage, the hardware must be asked** (t3 rank 1).

### 4. Next experiments (t3)

1. **Poll-as-probe.**
   - **How:** put poll ops in front of the `0x201` wait, e.g. `{0x8238204, 0}` (select group 0, the A8X way) then `{0x104000a, bit, bit}`.
   - **How to read it:** the parked PC (g2ctx word 26: base + 4·index) shows the first condition that never holds.
   - **Why it works:** the firmware reads registers the host cannot. `0x1040` is the register Apple polls per group after END_RENDER, and its host read hung. It then does `0x1038` too, one bit per shot.
   - **Risk:** a poll without a timeout only parks where the job already parks.
2. **Read the watchdog's state in host RAM.** At the stall, and after the record in an L shot:
   - BLK28;
   - the 3D engine block `+0x700`–`0x7ff` (the busy-state value 1/2/3 and the flag);
   - all four DM contexts (g2ctx covers only context 0).

   None of the record's other words carry more.
3. **The pixel-task size words** (`0x628`, PDS_BGRND3) from our programs' real sizes. This is the A7's cause, and their lockup looked like ours.

**Does the firmware leave a capture area on a lockup?** Nothing beyond this record, the trace post (code 7) and the blocks above. The META cache flush before the post makes those blocks current in RAM (inferred), so read them after the record.

### 5. Recovery and a second lockup

**The firmware does not reset the GPU itself.** It records, flushes and posts, then continues with the post path. Recovery (Fender reset, reload) is the host's job: Apple's kext on iOS, `pvr_apple_firmware_fault` in Orchard. Our module does none.

**The lockup block keeps state 2,** so a later check can count and post again (**unknown**). Orchard's freeze came after a host-side reset of the GPU, which we don't do. So for us the risk is the unknown firmware state after state 2, not a SoC hang from a reset.

**Keep the L shot last in its boot,** as now. Nothing in the record says the ZLS or PBE state changed.

## Files

- `t1-record-decode.tsv`.
- `t2-watchdog-inputs.tsv`.
- `t3-experiments.tsv`.
- `SHA256SUMS`.
