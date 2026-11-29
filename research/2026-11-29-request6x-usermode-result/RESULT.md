# Research request 62 result: the A8X pixel words are built in the AGXG4G kext, not only in user space; Apple's set has `0xfd8` = 4, a value we never tried

Offline only. Nothing touched the hardware, nothing was downloaded, and no fetched code was run.

## Sources

- **Our 19H394 kernelcache** (the one already in hand): the prelink plist of `com.apple.AGXG4G`, and the kext's `__PLK_TEXT_EXEC` text read with `llvm-objdump`. Private; only addresses, offsets, register names and small constants are quoted here.
- **Our 19H394 3D loader decode** (fwdis, core memory `0x80007ba4`): which record words reach which RGX registers.
- **The context:** module h93 `j81-gpu.c` (`g1ta`, `g2fr`), the request 49–61 results, Orchard's A8 notes (`M0-STATIC-RE.md`, `M2-IOS-CAPTURE.md`, `GPU-PLAN.md`) and A10 `RENDER.md` (the iOS 10/17 kext model, the Ghidra method).
- **Orchard Linux `9d08503bd9`:** `s8003_fill_3d`, `s8003_fill_output`, `s8003_fill_ta`.

## Tags

- **code**.
- **fwdis**.
- **orchard**.
- **inferred**.

## Short answer

1. **The files (question 1, t1).**
   - **Kernel side, already in hand:** the 19H394 kernelcache's `com.apple.AGXG4G`. Its personality `AGXG4G_A0` has IOClass `AGXAcceleratorG4G_A0`, IONameMatch `gpu,t7001`, **MetalPluginName `AGXMetalA8X`** and IOGLESBundleName `AGXGLDriver`. It sits next to `AGXFirmwareKextG4G` and `IOAcceleratorFamily2`, and comes from Apple's `AppleEmbeddedGPUDriversGX2G4` tree (`agxk_*.cpp`, `HAL/G4/agxk_hal_g4g_a0_accelerator.c`).
   - **User side, needed from the archive:** the dyld shared cache of the same 19H394 iPad5,3 IPSW. It holds the `AGXMetalA8X` image (path inferred `/System/Library/Extensions/AGXMetalA8X.bundle/AGXMetalA8X`) and, optionally, `AGXGLDriver` and `IOAccelerator.framework`.
   - **Whether any archived cache keeps local symbols is unknown;** check the oldest (iOS 8.1) one.
2. **Request 55's "the kext has none of the record's constants" was a byte search; the A8X pixel words are computed, not stored as literals.** The builder is the HAL vtable `0xfffffff006f2f070`, slot `0x1a0`, at `0xfffffff0066980d4` (its assert names `agxkHalGetNumberOfPartitionsG4`, inlined from `HAL/G4/agxk_hal_g4.h`). It writes our 3D record W at the same offsets our module uses: `+0x58`…`+0x1d8` and `+0x3a0`…`+0x3c8` (t2), from a 3D command struct C (t3). For one sample and pixel width 2 (Orchard's default), it gives:
   - **W+`0x3c4` → RGX `0x4070` = `0x1fc`.** The formula is `((1 << s) − 1) << 3 | 4 | t`, with s = 6 and t = 0 for width 2. This is Orchard's A8 value, not the A9 `0x408` we run with.
   - **W+`0x3c0` ISP_CTL = C+`0x3e0` | f << 12 | flag bytes << 17/18/20 | `0x10000`,** with f = 7. That gives `0x0003700f`, **the A8 value,** when the low bits are `0xf` and the bit-17 byte is 1.
   - **W+`0x3c8` → RGX `0xfd8` = `(f + 1) >> 1` = 4** (3 when a flag byte selects f = 5; 1 in "partition mode"). **The kext never writes 0** (its minimum is 1). Batches P and Q tried only 8, 4-with-A9-words, and 0.
   - **W+`0x118`…`0x150` → `0xe080` (USC_PARTITION_CONFIG, the kext's own register name): Apple writes it only in partition mode** (C+`0x348` ≠ 0), as `(base + i·stride) | 3`, one distinct value per entry. Otherwise it leaves it alone. **Our eight equal `0x3c3` words are a value the A8X kext never produces.**
   - **W+`0xd8`…`0x110` → `0xe020` (USC_INST_BASE_FRAG) is per-cluster instance (scratch) memory:** `(base + i·stride) | 1 | size << 1`, or 0 when C+`0x34c` = 0. **Our zeros are a legal Apple value** (inferred), like compute's W+`0x78` array. The TA's `0xe030` array at W+`0xa0` is the vertex twin (USC_INST_BASE_VERT), so **the open "per-cluster `0xe030` TA words" question from requests 58–59 is closed:** 0 means no instance memory.
3. **Ranked differences (question 2):** the three pixel words together are rank 1: Apple's consistent set is `0x0003700f` / `0x1fc` / **4**, with the `0xe080` array left untouched.
   - **Batch Q's `g2c` had the first two but `0xfd8` = 0.**
   - **`g2a`** had `0x1fc` with the A9 ISP_CTL and 0.
   - **`g2q4`** had 4 with the A9 `0x408` and `0x3c3` ×8.

   **No shot so far had Apple's combination.** Rank 2 is the `0xe080` array (zero against untouched). Rank 3 is the scissor and depth-bias table bases (W+`0x60`/`0x68`), which we leave 0 and Metal may always bind (unknown).

   **Still unread:** the record tail (W+`0x20`…`0x50`, `0x5b8`…, `0x6b0`, `0x868` = `0x08002358`). Slot `0x1a0` doesn't write it; slot `0x108` (`0xfffffff00666c06c`) fills a kernel command object from the same C, and the tail's writer is the next decompile target (`tools/kernel-targets.txt`).
4. **Where the render target, tiles, regions and the end-of-render wait come from (question 3):**
   - **Render target, tile and region words are kernel-side, not user-mode:** C+`0x3f0` region headers, C+`0x408` sample positions, C+`0x410` region (W+`0xa8` = it >> 2), C+`0x420` macrotiles (→ W+`0x34`, W+`0x3a0`), C+`0x438` scale. They are filled from `AGXRenderTargetMemoryG4G_A0` (`agxk_render_target.cpp`, "Failed to prepare render target memory / tail pointers[%d]").
   - **The user-mode driver supplies the pixel-side inputs:** pixel width (C+`0x9c`), sample mode (C+`0x418`), partition base and stride (C+`0x338`/`0x348`), ISP bits (C+`0x3e0`…`0x3ef`), PBE words (C+`0xd8`…), background (C+`0x1d8`/`0x1e8`/`0x210`), and end-of-tile PDS (C+`0x308`/`0x310`).
   - **No driver writes a "PIXELBE_END_RENDER" flag** (inferred). Mask `0x8` at runner word 26 is the firmware's own event flag, raised when the pixel back end reports the end of the render. Since no pixel task launches, the inputs that matter are the pixel-output words above and the EOT program, not a flag.
5. **The recipe (question 4):** `t5-recipe.md`. It covers `ipsw extract --dyld`/`--kernel`, `ipsw dyld split`, and `llvm-objdump`, then our `tools/cfind.py`, which finds the functions that store C's field set under an unknown base delta. It self-tests on the kext: it ranks the slot `0x1a0` builder with 11 of 16 at delta 0. Then Ghidra headless with our `tools/DumpFunctions.java`, decompiling only the listed functions.
   - **Bring back values only** (t5 §5): what AGXMetalA8X puts in C+`0x9c`, `0x418`, `0x338`/`0x348`, `0x3e0`/`0x3ea` for a plain clear and for a one-triangle draw.
   - **Also bring back** whether the kernel zeroes W before slot `0x1a0` runs, and the writer and values of W+`0x6b0` and W+`0x868`.

## Ranked experiments: batch Z (six shots, one boot, module h93 unchanged, kind `h`, STATE+0 = 1)

| # | Shot | W+`0x3c0` / `0x3c4` / `0x3c8` / `0xe080` ×8 | Expected / meaning |
|---|---|---|---|
| Z1 | `g2k` | `0003700f` / `1fc` / **4** / 0 | **Target red or the 3D stamp: the pixel words were the blocker.** Differs from batch Q's `g2c` only in `0xfd8`. |
| Z2 | `g5ik` | `g5i` + Z1's words | green triangle on red = first rendered triangle |
| Z3 | `g2k3` | `0003500f` / `1fc` / 3 / 0 | the other self-consistent Apple set (the f = 5 branch); read against Z1 |
| Z4 | `g2kq` | Z1 with `0x3c3` ×8 kept | if Z1 passes, whether zeroing the partition array matters |
| Z5 | `g2k9` | `0023000f` / `1fc` / 4 / 0 | separates `0xfd8` + `0x4070` from ISP_CTL. Differs from `g2a` only in `0xfd8`. |
| Z6 | `g2-clear32` | control, last | as batches P and Q |

**If all of Z fail:** run the t5 recipe. The next unknowns are the record tail and the C values for a real clear. No module change is needed for Z: `kset.py` rewrites only the `.gfx` blocks (`td_block32[8..10]`, `td_block64[24..31]`).

## Not resolved

- What AGXMetalA8X writes into C for a clear: pixel width, the f = 5 flag byte, and whether partition mode is ever used.
- Whether W is zeroed before slot `0x1a0`; whether "untouched" means 0.
- The writer and values of the record tail: W+`0x5b8`…, `0x600`…, `0x680`…, `0x6b0`, `0x868`.
- The second layout written by slot `0x1a8` (`0xfffffff006698524`) from the same C (unknown job type).
- Whether any archived dyld cache has local symbols.

## Next file, if needed

The 19H394 iPad5,3 dyld shared cache (all subcache parts), or just the `AGXMetalA8X` image split from it (`ipsw dyld split`), per t5 step 3. The decompile output stays private; bring back the values in t5 §5.

## Files

- `t1-files.tsv`: files and images, where they are, and why.
- `t2-3d-record-vs-kext.tsv`: field by field: our value, the kext's formula and source, Apple's value for our clear, what was tested, and the rank.
- `t3-command-fields.tsv`: the C fields the kext reads, and what to find in AGXMetalA8X.
- `t4-batch-z.tsv`.
- `t5-recipe.md`: the ipsw + Ghidra recipe.
- `kset.py`: applies the kext-derived words to a `.gfx`.
- `payloads/`: `g2k`, `g2k3`, `g2kq`, `g2k9`, `g5ik` (`.gfx` and `.expect`).
- `tools/`: `cfind.py`, `DumpFunctions.java`, `kernel-targets.txt`.
- `SHA256SUMS`.
