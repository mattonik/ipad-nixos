# Research request 73 result: 0x8238 is the rasterisation-unit select, so 0x1040 bit 0 is rasterisation unit 0 (the ISP) never finishing; next, probe unit 1 and tell pipes from stages

Offline only. Nothing touched the hardware.

## Sources

- **Upstream `pvr_rogue_cr_defs.h`:**
  - RASTERISATION_INDIRECT `0x8238`;
  - BLACKPEARL_INDIRECT `0x8388`;
  - PBE_INDIRECT `0x83e0`;
  - the idle registers (none is `0x1040`).
- **Our 19H394 decodes:**
  - the kext 3D wait list `0xfffffff006698978` and its table at `0xfffffff0057c2e58` (request 71 t4);
  - the firmware 3D loader `0x80007ba4` (selects).
- **Batch PP** and request 72.
- **Orchard:** chip info, A8X notes.

## Tags

- **code**.
- **fwdis**.
- **orchard**.
- **capture**.
- **inferred**.

## Short answers

### 1. What 0x1040 bit 0 is (t1)

**`0x8238` is ROGUE_CR_RASTERISATION_INDIRECT** (upstream; 4-bit unit address). So Apple's `{0x8238204, n}` followed by `{0x104000a, 0x1f, 0x1f}` reads `0x1040` of rasterisation (ISP) unit n, for n = 0 and 1.

**`0x1040` itself is not in the upstream header** (name unknown).

**What Apple's list implies** (inferred):
- it waits for bits 0–4 set after PIXELBE_END_RENDER, so "set" means that part of the unit is finished or idle;
- it waits for bit 3 again after ZLS_FINISHED.

**Batch PP:** in unit 0, bits 1–4 are set right after the kick and bit 0 never sets. **Rasterisation unit 0 never finishes**, the same thing CLK_STATUS shows (ISP clocked, nothing downstream).

**Two readings of the bits:**
- **A:** bit n = ISP pipe n idle. Our ISP_CTL enables one pipe (PIPE_ENABLE 0), so only bit 0 could be busy.
- **B:** bit n = a stage of the unit. Bit 3 is ZLS-related, because Apple re-polls it after ZLS.

t3 rank 2 tells them apart.

### 2. Groups and selects

**Valid values are 0 and 1** for both selects: Apple loops over two, and the A8X has two cluster groups (Orchard `{3, 2, 0, 8}`). Values 2–15 are **unknown**; don't probe them.

**`0x8388` is BLACKPEARL_INDIRECT,** a different block (the per-phantom pixel back end).
- **The firmware's own 3D loader** uses it, correctly, for `0xfc0`.
- **Our post-wait list** uses it for the `0x1040` polls. That is the wrong select: those polls read whatever raster unit `0x8238` last held. Fix it to `0x8238` as Apple has it.
- **It doesn't affect the stall,** which comes before those polls.

**Unit 0 is the only one tested.** Whether unit 1 is idle (no work) or stuck too is the next question (t3 rank 1).

### 3. What sets bit 0, and the likely stage (t2)

**The unit sets bit 0 when its work finishes** (inferred). It comes before PIXELBE_END_RENDER, which the pixel back end raises after the last tile. No separate event raises bit 0 as far as the lists show.

**With all PM inputs right and no fault, the leading candidate is the ISP front end of unit 0 before its first output.** That covers its fetches through the PM catalogue, or the background object for an empty tile.

**Second candidate:** a wait on the second rasterisation unit, which our single-pipe ISP_CTL may leave idle. Against it: batch ZK delivered Apple's eight-pipe ISP_CTL and still stalled. **The unit-1 probe settles it.**

**ZLS_FINISHED only in the empty scene** is still unexplained. Bit 3 of unit 0 is already set in g5i.

### 4. Ranked polls (t3)

1. **Unit 1:** `{0x8238204, 1}`, then `0x1040` mask 1, then mask `0x1f`.
2. **Pipes or stages:** Apple's ISP_CTL `0x0003700f` plus unit 0 mask `0x1e`.
   - If bits 1–4 now block, they are pipes.
   - If they still pass, they are stages.
3. **`0x1040` bits 5–31:** `{mask 0xffffffe0, value 0}`, then bisect.
4. **`0x1038`** for the same unit: all-clear test, then bisect, then per-bit.
5. **A sanity poll:** `{mask 1, value 0}` must pass at once. It proves the poll compares the value.

**Writes to fix:** the post-wait list's selects (`0x8238`). Apple's kext issues no `0x8238` write before the render (its microsequence starts with `0x25`), so we skip nothing there.

### 5. A render-start action we don't issue?

**None was found:**
- the kext's 3D microsequence starts with the start op;
- the 3D loader's register writes are the firmware's own, as ours;
- the only `0x8238` writes are after `0x201`.

**One difference in state:** Apple's jobs end with `0x8238` = 1, so a later job runs with unit 1 selected. Our boot has whatever the reset value is (unknown; presumably 0). Whether the 3D loader's ISP register writes are banked by this select is **unknown**. If they were, Apple would configure only unit 1. Rank 1's unit-1 probe would show a difference there too.

## Files

- `t1-bit-group-decode.tsv`.
- `t2-candidate-stages.tsv`.
- `t3-ranked-polls.tsv`.
- `SHA256SUMS`.
