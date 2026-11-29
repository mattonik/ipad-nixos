# Research request 63 result: the finish op stops the compute data master; wait for the USC to go idle instead of padding

Offline only. Nothing touched the hardware, and no fetched code was run.

## Sources

- **Our 19H394 firmware decode** (fwdis):
  - the microsequence runner `0x80004738` and its op table `0x80004924`;
  - the finish op `0x33` (`0x80004abc` → `0x80007408`) and its preamble `0x800086f0`;
  - op `0xa` (`0x80005b50`) and op `0xb` (`0x80005c58`);
  - the all-data-master flush at seg0 `0x10019d1c`;
  - the timeout helper `0x80009f74` → seg0 `0x1000cb54`.
- **Request 31's decode of the 19H394 AGXG4G kext's compute emitters:** Apple's microsequence is ours word for word.
- **The context:** the 2026-11-29 notes (batch B, the padding sweep `multi-h`, the real kernels `multi-i`), module h93 `f3_job`, and requests 47–56.
- **Orchard:**
  - the A10 notes `a10/COMPUTE.md` ("FinalizeCompute stops the CDM (`0x688 = 4`)", COMPUTE_FINISHED = end of CDM issue, the end-of-pass tail);
  - the A8 notes `n102`;
  - `t7000_submit_compute`;
  - Mesa `pvr_arch_g5p_compute.c` (the A8 tail, K3 + K4).
- **Upstream `pvr_rogue_cr_defs.h`:** names for `0x0008`, `0x04a0`, `0x04b8`/`0x04c0`, `0x1740`, `0x3818`.

## Tags

- **fwdis**.
- **code**.
- **capture**.
- **orchard**.
- **orchard-mesa**.
- **inferred**.

## Short answer

1. **The finish op is what ends the running tasks: its preamble stops the compute data master.** `0x33` → `0x80007408` → `0x800086f0` does this:
   - (a) RGX `0x4000` = 1 (an Apple register; name unknown);
   - (b) **RGX `0x688` = 4, then a spin until bit 2 clears.** This is a per-data-master stop, bit 2 = compute. The firmware's all-DM flush at seg0 `0x10019d8c` writes 7, and Orchard's A10 notes name it "stops the CDM";
   - (c) MCU_FENCE `0x1740` for DM compute, with `0x1720`;
   - (d) SLC flush `0x3818` = 8 (DM_COMPUTE), then a poll of `0x3820` bit 2;
   - then two untraced seg0 calls, and the wait for `0x4a0` bit 1 (NEED_RESUME) to be clear.

   **No step waits for the USC** (t1). The microsequence reaches the finish as soon as the CDM's completion event arrives. That event (Orchard A10's COMPUTE_FINISHED) **marks the end of CDM issue, not of the work.** The `0x4a0` poll passes at once.
2. **Nothing sets "639 ticks" as a value.** It is the firmware's own path time:
   - from the start op through the event wait, the `0x4a0` poll and the end timestamp;
   - to the finish preamble;
   - plus whatever the debug word adds (job records).

   There is no time-slice, watchdog, max-cycles or timeout word in the record, the start op or the finish op. **The finish has no flag that skips the stop:** 19H394's `0x80007408` never reads its arguments `+16`/`+20`, where Apple's A8 passes 1 and the A10's Finalize has a skip flag. **The completion it reads is not stale:** it is real, but it means "issued", not "done". It is not a context store either: NEED_RESUME never sets.
3. **Apple's own A8X kext emits the same 39 words** (request 31: start, timestamp, `{0x101, 0x004a000a, 1, 1}`, timestamp, finish, plus an optional 4-word op `0x20` that is not a wait). So on iOS the only thing that can keep long Metal kernels alive is **the stream tail from the user-mode driver** (inferred). Our tail is Apple's last two A8 records (K3, K4). **Apple's third record, K2, which comes before them, has never been run:** f1 replaced K3 rather than adding K2.
4. **A wait we can add today (W1, rank 1 to test):** the runner has a register-poll op.
   - **Op `0xa`:** word = `reg << 12 | 0xa`, then mask, then value. It spins until `(RGX[reg] & mask) == value`. Op `0xb` is the 64-bit form.
   - **The register:** **CLK_STATUS `0x0008`**, bit 10 USC_RUNNING. J81 already read it as `0x00600000` at idle (only SIDEKICK and BIF_SIDEKICK running). So the USC clock is auto-gated, and **bit 10 should be 1 exactly while USC tasks are resident** (inferred).
   - **The words** `{0x0000800a, 0x00000400, 0}`, inserted after the `0x4a0` poll, make the finish (and its stop) wait for the last task. That gives:
     - no per-kernel N;
     - no fixed cost (start→finish = kernel time + ~640 ticks);
     - kernels of any length (spin4096 included).
   - **Risk:** the spin has no timeout (the only way out is the firmware's global abort state). Hence batch Z samples CLK_STATUS read-only first (Z1, Z2) and gates the W1 shots on it.
5. **For a driver (rank 1, production):** the stream-level tail, as iOS does it. W1 blocks the firmware thread while it spins, so other data masters wait too.
   - **Rank 2:** a fenced USC drain task in the tail. It works only if the A8X CDM holds its event for a fenced USC task, which is untested; the A10 does, and Orchard's A8 warns that a fence bit on a *kernel* record locks the GPU up.
   - **Padding stays** as the fallback.

## Rounds: padding against the fix (t3)

| Kernel | Padding N = 0 | N = 300 | N = 400 (max) | W1 (predicted) |
|---|---|---|---|---|
| spin256prog | 14–15 FAIL | 256 PASS | PASS | PASS |
| spin4096 (4095 rounds) | FAIL | FAIL | FAIL (~700–900, extrapolated) | PASS |
| matmul16 family, mandel32 | FAIL | PASS | PASS | PASS |
| saxpy256, spin32 | PASS | PASS | PASS | PASS |

**The model:**
- ~44 ticks per spin256 round, from 14.5 rounds in 639 ticks;
- each pad op costs ~50–65 ticks, from the sweep;
- so padding costs every job ~15,000–20,000 extra ticks at N = 300, short ones included.

**The tick unit is unknown.** At 24 MHz, 639 ticks ≈ 27 µs.

## Batch Z (six shots, one boot, module h94, compute-only blobs, STATE+0 = 1; t4)

| # | Shot | Change | Expected |
|---|---|---|---|
| Z1 | `spin256prog` | g3clk (read-only CLK_STATUS samples) | FAIL 14–15; bit 10 clears at about the cut-off |
| Z2 | `spin256prog_pad300` | g3clk + padding | PASS; bit 10 stays set until the kernel ends: confirms the mask |
| Z3 | `spin256prog` | **W1**, mask `0x400`, no padding | **PASS 520/520** |
| Z4 | `spin4096` | W1 | PASS (beyond any padding) |
| Z5 | `matmul16` | W1 | PASS 264/264 (loads in loops) |
| Z6 | `saxpy256` | W1 + g3clk | PASS, start→finish ~640 ticks (no added latency) |

**Gate:** skip Z3–Z6 if Z2 shows no sample with bit 10.

**Order:** Z1/Z2 cannot hang. Z3 is the first spinning poll: if the mask bit never clears there, Z4–Z6 are lost (one DFU cycle). Never put a bit in the mask that is still set in Z2's last sample (bit 23 CDM_RUNNING may stay up until the finish's stop: **unknown**).

## Module changes (t5)

- **`useqwait`:** blob flag bit 3, mask at header `+0x3f8` (builder env `J81_WAITMASK`, 0 = `0x400`). It inserts 3 words after the `0x4a0` poll and sets the finish's back-offset to `-(4 * (27 + 5N + 3))`. The relocation test becomes `nw > 64`. About 15 lines.
- **`g3clk`:** blob flag bit 4. It takes 1024 CLK_STATUS samples (2 µs apart) after the `0x12` kick, plus TIMER before and after, into a read-only `g3clkr` step. About 25 lines.

## Not resolved

- The names of RGX `0x4000` and `0x688`. Their roles: written before every DM stop; the per-DM stop request.
- Whether the A8X CDM holds its completion event for a fenced USC task.
- What the two seg0 calls in the finish (`0x1001da4c`, `0x1001d5c8`) do.
- The tick unit.
- Apple's K2 record contents.

## Next file, if needed

For the production fix, the **A8X Metal user-mode driver from the 19H394 dyld shared cache** (`AGXMetalA8X`, or whatever name the 19H394 cache uses for the A8X/G4G driver). Specifically, the compute encoder's end of pass, the A10 analogues being:
- `AGX::ComputeContext<…>::endComputePass` / `encodeBarrier`;
- `AGX::DevicePDSStateLoader<…>::setup`;
- `EncodeShaderConstantsPDSProgram`.

This yields K2's 12-dword source, its USC program token and the K1 flags of all three tail records. It overlaps request 62.

## Files

- `t1-finish-path.tsv`: the firmware path from the event wait to the stamp, with addresses, registers and roles.
- `t2-fix-options.tsv`: ranked fixes and the rejected ones.
- `t3-rounds.tsv`: measured and predicted rounds per kernel and method, and the timing model.
- `t4-batch-z.tsv`: the six shots, builder env, expectations and the gate.
- `t5-module-changes.md`: `useqwait`, `g3clk`/`g3clkr`, the builder line and the runner gate.
- `SHA256SUMS`.

**No new `.gfx` or payloads:** batch Z uses existing library kernels (`spin256prog`, `spin4096`, `matmul16`, `saxpy256`) with new builder flags.
