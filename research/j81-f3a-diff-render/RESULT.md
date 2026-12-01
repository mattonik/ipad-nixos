# Research request 74 result: our 3D job is the A9's job at the 19H394 offsets; every loaded register word is matched or flown, and what is left unvalidated is mostly our own pixel programs

Offline only. Nothing touched the hardware. I read two public GitHub pages (OrchardLinux/linux PR 24, OrchardLinux/mesa PR 23). I downloaded nothing and ran nothing.

## Sources

- **Our module and builder:** `context/source/j81-gpu.c` (`f3_g2fr`, `f3_3dwait`, `f3_g1pm`, `f3_g1ta`, `f3_load`) and `j81_f3a_build.py`. The payload is `research/j81-f3a-3dpm-1/payloads/g5isd.gfx` (programs page decoded from it).
- **Orchard Linux `9d08503bd9`:** `pvr_apple_s8003.c`.
  - A8: `t7000_fill_3d`, `t7000_3d_wait`, `t7000_3d_write`, `t7000_render_channel_init`, `t7000_pm_build`, `t7000_publish`, `t7000_init_build`, `t7000_submit_frag`.
  - A9: `s8003_fill_3d`, `s8003_3d_wait`, `s8003_job_write`, `s8003_channel_init`, `s8003_pm_build`, `s8003_publish`.
- **Orchard docs:**
  - A9: `a9/FIRST-TRIANGLE.md`, `HARD-PROBLEMS.md`, `PORTING-OLDER-GENERATIONS.md`.
  - A10: `a10/RENDER.md`, `DRIVER.md`.
  - A8: `a8/n102/BRINGUP.md` (the local copy from an earlier request).
- **Public GitHub, read 2026-12-01:** OrchardLinux/linux PR 24 and OrchardLinux/mesa PR 23 (the A7 render work).
- **Our 19H394 decodes** (private; addresses and offsets only):
  - the firmware 3D loader `0x80007ba4` (`ld3d.txt`);
  - the loader map `research/j81-f3a-3dpm-1/t3-3d-loader-map.tsv`;
  - the kext record fill and start op (requests 62 and 68).
- **Upstream `pvr_rogue_cr_defs.h`:** ISP_CTL, ISP_STATUS, ISP_RENDER, JONES_IDLE, SIDEKICK_IDLE, the INDIRECT registers.
- **Context notes:** the battery log to batch PP, and requests 71 to 73.

## Tags

- **code**: our source or Orchard's source.
- **fwdis**: our firmware or kext disassembly.
- **orchard**: Orchard's notes or PRs.
- **capture**: our hardware logs.
- **inferred**: my reading, not proven.

## Short answers

### 1. Field-by-field diff (t1, 92 rows)

**Our 3D job is Orchard's A9 job, word for word, moved to the 19H394 loader's offsets** (code, fwdis). That covers:
- `s8003_fill_3d` and `s8003_job_write`;
- the channel head (`s8003_channel_init`);
- the command and the pointer ring;
- the lane entry;
- the PM set (`s8003_pm_build`, S[0]);
- the 21-word start op, the timestamps, the 34-word wait list and the 18-word finish.

**What is A8X-specific is the 64-bit block's tail,** which the 19H394 loader reads and the A9 record does not have:
- eight `0xe020` and eight `0xe080` entries (index register `0x8000` = 0..7);
- eight PBE register-word pairs at W+`0x158`+16k → `0x1510`/`0x1550`+8k (the A8's form);
- `0xfd0` at W+`0x1d8`.

**Aligned by the register each field reaches** (the A8 record is +8 from W+`0x20` and from W+`0x3a4`), our values against the three working renderers:

- **Same everywhere:**
  - `0xf18` = `0x00040004`;
  - `0xf80` = 1.0f, `0xf88` = `0x300`;
  - `0x6d0` = `0x1f`;
  - `0xfa8` = `0x88`;
  - `0xf28` = `0x14`;
  - `0x6b8` = `0x0080000000800000` (same as A10's captured value);
  - ZLS = 0, `0xf30` = 0, `0xe020` = 0;
  - the first wait op `0x201`.
- **Different, but already flown with the working value, no change:**
  - ISP_CTL (Apple's `0x0003700f`);
  - `0x4070` = `0x1fc` and `0xfd8` = 4 (Apple's set);
  - `0xe080` zeroed;
  - the scissor and depth-bias bases;
  - S[1];
  - the skip word;
  - aux pages without the protect bit;
  - Apple's head words, though only on both channels, where they stopped the TA.
- **Different and never flown:** listed in question 3.
- **Different only because the firmware differs** (A8 and A10 run other firmware, and the J81 firmware demonstrably takes the A9 form):
  - the A8's 23-argument start op, 0x144-entry ring, page stack and PM control layout;
  - the A10's ops 7/8 and 18-word 32-bit block.

**The A10 32-bit block shows a different slot order** (`0x3e00` = `0x408`, `0xfd8` = 4, `0x4070` = `0xf9`; orchard). It does not apply to our loader, which writes W+`0x3c4` to `0x4070` and W+`0x3c8` to `0xfd8` (fwdis, re-read in `ld3d.txt`).

### 2. The A9 "before the first triangle" list (t2, 29 items)

**Done:** 18 items, including:
- Fender first; the reset FIFO; RAM loading;
- the VA 0 sink;
- compute first;
- W+`0x88` as a program offset, with its bytes present;
- the TPC page;
- W+`0x464` = 0;
- the 3D barrier on the TA stamp;
- a doorbell for every publication;
- PROCESS_EMPTY_TILES.
- Also the A10 and A7 lessons: a zero page for the EOT write, EVENT_PIXEL_PDS_INFO = `0x202`, the TA end program.

**Not applicable:** 6 items:
- the policy gate;
- slot 7+ (J81 has 8 slots, users from 1);
- warm-boot VDM state;
- the A8 page stack;
- the A7 phantom count;
- the ISP pass type (a clear has none; unknown for g5i).

**Differs or partly done:** 5 items, of which the four below matter (the fifth is the border-table content):
- **The fixture byte check (item 8).** The programs and VDM pages are copied from the blob at `f3load` and never read back from host RAM. Both long A9 stalls were of exactly this class, and so was our own blob-flag offset bug.
- **The record census (item 14).** It was done against the kext's fill code, but no live A8X 3D record was ever captured.
- **"The 3D record matched Apple's" (item 16).** True for the A9 record, not shown for an A8X one: the C-derived user words are unknown.
- **The PBE word form (item 21).** The A9's layout doesn't apply. The A8X takes A8-style register words, and ours come from our own packer.

### 3. What remains after the eliminated list (t3, ranked)

**The field diff turns up no new register word in the 3D start path that differs from a working renderer and hasn't been flown** (code, fwdis). What remains, ranked:

1. **A localising probe first, at no risk** (the `0x1040` poll is proven safe).
   - **Setup:** poll RGX `0x1038` (upstream ROGUE_CR_ISP_STATUS: bit 0 EOR, bit 1 ACTIVE) on unit 0 and unit 1, and JONES_IDLE `0x8328` bit 3 (PM).
   - **Reading:**
     - ISP ACTIVE means it waits on a downstream pixel task;
     - idle without EOR means it starves on input.
   - **New here:** request 73 didn't have `0x1038` named. Upstream does.
2. **Our background pixel programs.** They are hand-packed G4G PDS/USC code (the programs page decodes, inferred, as):
   - **The programs:**
     - background PDS: DOUTU to USC `+0x200`;
     - uniform PDS: DOUTD of the clear colour;
     - EOT: DOUTD of `{0x240000, 0, 2, 0}`, then DOUTU `+0x280`.
   - **Why they are the first suspect:** no working renderer offers a reference for them on the A8X. With PROCESS_EMPTY_TILES the ISP emits a background task for every tile before anything else. The EOT-skip variant `g2d` (`0x628` = 0) hung the same way. So the background task is the first pixel-side piece nobody has seen complete (inferred).
   - **Test:** background PDS = HALT only (programs page `+0x20` = `0xd3000000`), and separately BGRND2 → the device HALT at `+0x490`. Run each with the unit-0 poll.
3. **Unused PBE targets 1–7 are non-zero** (word 0 `0x40`, word 1 `0x0000400000000000`). Orchard's A8 writes Mesa's per-target words, zero for unused targets (inferred). Zero them in the payload.
4. **Host-RAM read-back of the programs page** (region `0x457000`) and the VDM page (`0x451000`) at the stall, plus the PT4/PT0B entries. This is the A9's truncation rule.
5. **The 3D channel head words alone.** Their `+0x0c` value is 2 on the A8, 3 in Apple's capture and 4 in ours.
6. **PM control `+0x34` = `0x1000`.** The A8X has the A8's 4 KiB GPU pages; ours carries the A9's `0x4000`.
7. **EVENT_PIXEL_PDS_INFO `0x402`** (the A10's value).
8. **Lane entry word 3 = 1** (the A8 form).
9. **W+`0x14`** = the TA channel's dependency object (the A8 form).
10. **The post-wait list in Apple's form:** `0x8238` selects, `{0xf, obj+0x724}`, `0x14`. It is not the stall, but it will be the next one.

**What the A7 PRs add** (orchard):
- The A7 hang was only EVENT_PIXEL_PDS_INFO.
- Two smaller A7-specific fixes came with it: the PBE words at W+`0xd8`, and a cluster count of 4 (one phantom).
- The A7's 8-bit UNORM clear needed F16 output pairs. That fix concerned the colour written, not completion.
- Its background program is `movi32` + `mov o0` + end, and its EOT is upstream's `pvr_usc_eot` with immediate emit words. Neither is a word we can copy to the A8X; both are shapes to compare ours against (rank 2).

## Not verified / unknown

- **The meaning of 0x1040.** It is not upstream. Whether `0x1038` exists per raster unit on the A8X is unknown, but it is cheap to poll.
- **Apple's A8X values for the user-side (C-derived) record words.** These are the PBE words, the background and EOT programs, the lane entry's fourth word and the TE word `0xc28` (A8 `0x22000`, A9/A7/A10 `0x20000`).
- **The programs-page decode.** DOUTU/DOUTD roles are read from the word shapes, inferred. The USC ISA was not decoded.
- **Whether Mesa leaves unused PBE targets zero** on Orchard's A8 path (inferred).

## Files

- `RESULT.md`.
- `t1-job-field-diff.tsv`.
- `t2-a9-first-triangle-checklist.tsv`.
- `t3-ranked-differences.tsv`.

## Reviewer note (cross-reference, 2026-12-01)

Request 75 (`2026-12-01-j81-f3a-pixel-programs-result`) found the programs page byte for byte equal to Mesa's A8 (`apple_g4p`) single-target RGBA8 clear, which renders on the A8 iPod, and the size words `0x628` = `0x202` and PDS_BGRND3 = `0x0080000000800000` equal to what the programs' real sizes give. So read rank 2 here as "A8 forms, unproven on the A8X", not "hand-packed". Requests 74–78 all rank the same first probe: a firmware poll of ISP_STATUS `0x1038` (EOR bit 0, ACTIVE bit 1) per raster unit, plus unit 1 of `0x1040`.
