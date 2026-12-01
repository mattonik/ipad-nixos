# Research request 68 result: the kext's 3D record, start op and wait list are now decoded and agree with ours where it matters; the untested suspect is a pixel-side MMU fault the firmware absorbs

Offline only. Nothing touched the hardware.

## Sources

- **Our 19H394 kernelcache** (UUID `cc26be6a…`), AGXG4G:
  - HAL slot `0x108` at `0xfffffff00666c06c`, the record fill;
  - the 3D start-op emitter at `0xfffffff006697ae8` (op `0x25` at `…7c50`);
  - the 3D wait-list emitter at `0xfffffff006698978`;
  - request 62's slot `0x1a0` pixel words.

  Private; only addresses, offsets and constants are quoted.
- **Our 19H394 firmware decode** (private):
  - the event dispatcher (seg0 `0x100037b0`, source 4);
  - the MMU-fault handler `0x1001a264`;
  - the context switch `0x10018b7c`;
  - the pipe-poll loops `0x10018bd0`.
- **The context:** module h99, the batch UW/UW2 checks, requests 61–67.
- **Orchard Linux `9d08503bd9`:** `t7000_pm_s`, `T7000_PM_SCENE_S`, and the A8 bring-up notes (§7, the fence buffer).

## Tags

- **code**.
- **fwdis**.
- **orchard**.
- **inferred**.

## Short answer

### 1. Apple's record (t1)

**The user-side half needs the userland driver**, from the 19H394 iPad5,3 IPSW's system image:
- `System/Library/Caches/com.apple.dyld/dyld_shared_cache_arm64`, with every split part (`dyld_shared_cache_arm64.1` … `.N`, and `.symbols` if present);
- the image `/System/Library/Extensions/AGXMetalA8X.bundle/AGXMetalA8X`.

That is the values AGXMetalA8X puts in the 3D command struct C.

**The kernel half is decoded here,** from our kernelcache. Slot `0x108` builds the 0x8c0 record (type 1: W+0 = 1) from C. It writes:
- W+`0x14`/`0x18`/`0x1c`: firmware VAs of the dependency object, the PM control block and the S record;
- W+`0x20`…`0x53`: the render-target words;
- W+`0x480`…`0x6c0`: background, end-of-tile and PBE copies;
- the partial-render block, zeroed;
- the tail W+`0x7e8`…`0x8a8`: flags from C, stamp words, the sequence number and timestamp pointers.

Slot `0x1a0` writes request 62's pixel words.

**The kext's own 3D start op is 21 words, like ours.**
- **Its pointer arguments are ours,** except `a4`/`a5`/`a6`/`a15` sit 0x10 lower in the A8X record (W+`0x7e0`/`0x7e4`/`0x868`/`0x6c8`). In both records they point at zero words, so both take the same plain kick path.
- **Its value arguments `a10`–`a18` come from C.** `a10` is ignored by the firmware's context switch. `a13`/`a14`/`a16`–`a18` are not read on the fresh-start path request 65 decoded.

**Its 3D wait list starts with `0x201`**, the wait we park on, and then has the A8 (t7000) shape.

### 2. Against ours (t2)

**No difference touches the path to word 26.**
- **The record's register words** were matched by request 61's loader map and request 62.
- **The branch words point at zeros in both.**
- **The window and head words were null** (batches UW, UW2).

**What remains:**
- the C-derived values we cannot see without AGXMetalA8X;
- the scene record index: Apple and Orchard's working A8 path use S[1]; we use S[0].

### 3. The TA → 3D handoff

**The 3D takes from the TA:**
- the PM control block (W+`0x18`) and S record (W+`0x1c`);
- the bank registers the 3D start's PM load reloads from them (`0x218`, `0x230`, `0x398`; request 61 showed they carry the TA's end state);
- the region headers and macrotile array: W+`0x20` and S record `+0xa8` → RGX `0xf20`.

**Ours leave all of these consistent between empty and triangle scenes.** The aux count `0x28` vs `0x22` is the triangle's extra macrotile-array and list entries: expected, not a fault (inferred).

**The one structural difference is S[0] vs S[1].** Whether the firmware treats S[0] specially is unknown.

### 4. The new hypothesis: a pixel-side MMU fault the firmware absorbs (rank 1)

**The evidence:**
- **Bit 9 (MMU_PAGE_FAULT) is in the firmware's event mask.** Its dispatcher (source 4) clears it and calls the handler `0x1001a264`, which reads RGX `0x1430`/`0x1438` (the TEXAS fault bank, which serves pixel/texture-side requesters) and writes RGX `0x8200`. **A fault there never shows in EVENT_STATUS,** and no 3D batch has read anything but `0x130` (batches P–UW2).
- **It fits every observation:** compute and vertex tasks run; nothing on the pixel side ever does; the job parks with no error.
- **It fits Orchard's A8 first triangle,** which failed the same way: a firmware object mapped only in context 0, "the firmware went silent".

**The test needs no code.** After `g2p`, run the existing read-only fault-census steps `f3x1a`, `f3x1c` and `f3x1b`, once each, as the last steps, on g2-clear32 and g5i (t3).

**Reading the result:**
- **A fault address there** names what to map in the job's VM.
- **All zero** rules the hypothesis out.

**Second (cheap):** move the scene record to S[1].

## Files

- `t1-kext-record-fields.tsv`.
- `t2-diff.tsv`.
- `t3-experiments.tsv`.
- `SHA256SUMS`.
