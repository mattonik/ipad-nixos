# Research request 78 result: Orchard's GPU lessons against our A8X 3D job. The closest precedents are the A7's EVENT_PIXEL_PDS_INFO lockup and the A10's "END_RENDER never"; ours stalls earlier than the A10's did, inside the ISP

Offline only. Nothing touched the hardware. Public GitHub pages were read, and nothing was downloaded or run.

## Sources

**Local** (read in full or searched by keyword):
- `context/orchard/`: the A8/n102 docs (BRINGUP, MEMORY, OPEN-PROBLEMS, POWER, SHADERS, A8X) and `a8x/*.md`.
- `context/orchard/a9/`: FIRST-TRIANGLE, HARD-PROBLEMS, PORTING-OLDER-GENERATIONS.
- `context/orchard/a10/`: RENDER, MESA, DRIVER, COMPUTE and FENDER, read by section.
- Orchard Linux `9d08503bd9`, `drivers/gpu/drm/imagination/`:
  - `pvr_apple_s8003.c`: `t7000_fill_3d`, `t7000_3d_wait`, `t7000_3d_write`, `t7000_submit_frag`, `t7000_report_bif`, `t7000_event_fault`, `s8003_fill_3d`, `s8003_job_write`, and the PM and hardware-object comments;
  - `pvr_apple_t8010.c`, `pvr_apple.c`.
- Our code: `context/source/j81-gpu.c` (`f3_load`, `f3_g1pm`, `f3_g1ta`, `f3_g2fr`, `f3_3dwait`) and `j81_f3a_build.py`.
- Our notes and results: `context/notes/` (requests 71–73 and the battery log), plus `research/j81-f3a-3dpm-1/t3-3d-loader-map.tsv`, `j81-f3a-graphics-path-1/t1`/`t4` and `j81-f3a-pixeltask-1`.
- Upstream `pvr_rogue_cr_defs.h`: ISP_STATUS, BIF_CAT_BASE_INDEX, SLC_CTRL_BYPASS, ISP_CTL and ISP_RENDER.
- `agx.dis`: searched for constants only (`0x22000`, `0x402`, `0x1200`). None of them is a record word.

**Web.** A sub-agent did the fetching (WebFetch, read-only). These are the URLs it reported reading:
- OrchardLinux/linux:
  - `https://github.com/OrchardLinux/linux/pulls?q=is%3Apr` (pages 1–4);
  - `https://github.com/OrchardLinux/linux/pull/17`, `/pull/19`, `/pull/22`, `/pull/24`, `/pull/24/files`, `/pull/30`, `/pull/38`, `/pull/50`, `/pull/70`, `/pull/1` (the last one partly);
  - `https://github.com/OrchardLinux/linux/commits/` and `https://github.com/OrchardLinux/linux/commits/main/drivers/gpu/drm/imagination` (page 1 of each);
  - `https://github.com/OrchardLinux/linux/commit/84e3ba2.patch`, `/commit/31efc6d`, `/commit/b38f1e7.patch`, `/commit/1ff1884`;
  - `https://github.com/OrchardLinux/linux/blob/main/drivers/gpu/drm/imagination/pvr_apple_s8003.c` (first ~1000 lines only).
- OrchardLinux/mesa:
  - `https://github.com/OrchardLinux/mesa/pulls?q=is%3Apr` (page 1);
  - `https://github.com/OrchardLinux/mesa/pull/23`, `/pull/23/commits`, `/pull/18`, `/pull/25`, `/pull/8`;
  - `https://github.com/OrchardLinux/mesa/commit/fb079c9.patch`, `/commit/af7a89b.patch`.
- OrchardLinux/gpu:
  - `https://github.com/OrchardLinux/gpu/commits` (page 1);
  - commits `eedb43b`, `f041f86`, `fd6c252`, `be09ba6`;
  - `a8x/ORCHARD-NOTES-20261127.md`, `a8x/README.md`, `a8/n102/OPEN-PROBLEMS.md`, `a8/n102/BRINGUP.md`.
- OrchardLinux/orchard: `docs/bring-up/gpu/a7-g3.md`.

**Failed** (each tried once):
- `OrchardLinux/linux/commit/de8f6a0feb0a` and `/commit/711ec3e3fad6` returned 404. The local A10 docs show that both are **OrchardLinux/orchard** commits. They were read there, through RENDER.md and MESA.md.
- `linux/commit/15bc793`: 404.
- The diff bodies of `mesa/pull/23/files` did not load.
- `gpu/.../a8/n102/A8X.md`: 503. The local copy was read instead.
- Older pages of the commit lists did not load.

**Not read:** mattonik/gpu, which carries the same docs as the local copy.

## Tags

- **code**: our source or the Orchard source.
- **fwdis**: our firmware or kext decode.
- **orchard**: an Orchard doc or PR text.
- **capture**: a hardware result.
- **inferred**.

## 1. Lessons table (t1)

There are 46 lessons in `t1-lessons.tsv`. Most are **done or don't apply**:
- the barrier, PM pool, free-list stack, PM id, hardware objects in every VM and type-4 decode;
- ISP_RGN sizing, PROCESS_EMPTY_TILES and the region ring;
- addresses below 2^38, the A8 plain PDS DOUT layout, SLC-bypass PTEs and the event-ring drain.

The ones that **apply and differ from ours**:

- **EVENT_PIXEL_PDS_INFO** (RGX `0x628`, W+`0x3bc`). It caused the A7's identical lockup: type 4, "locked 3D", submitted 1 done 0, no fault.
  - We use `0x202`, the A8 word.
  - The A9 and A10 use `0x402`, and the 19H394 firmware is the A9-layout one.
  - `0x402` has never flown. (orchard, code)
- **The background and end-of-tile PDS shape.**
  - The A7's working clear is a DOUTU-only kick with BGRND3 sizes 0. Its commit says DOUTD into the common store "has wedged the A7's firmware once".
  - Both of our pixel PDS programs start with a DOUTD into the common store, and our BGRND3 is the A10's `0x0080000000800000`. (orchard, code)
- **TE_PSG.** The A8 uses `0x22000` and the A9/A7 `0x20000`. Our TA record W+`0x3c0` carries `0x20000`. The TA works, but this word shapes the region headers that the ISP reads. (code, orchard)
- **The A8X-only `0x8238` builder** (Orchard A8X note: "writes 0x8238 (0, then 1)"). Apple's jobs leave `0x8238` = 1, and ours never set it. Raster unit 1 was never probed. (orchard, fwdis)
- **The catalogue index the pixel requesters use** (BIF_CAT_BASE_INDEX `0x1240`, PIXEL bits 10:8) has never been read. Two lessons bear on it:
  - Orchard's A8 rule: "every address the firmware hands to hardware must translate in the running job's context";
  - on the A9, slots 1–6 are PM requesters and users start at slot 7.

  Ours runs in slot 1 (the A8 scheme), and the TA and compute work there. (code, inferred)
- **Zero-filled BorderColorTable** (Orchard ships Apple's 0x800 bytes). It is unlikely to matter for an untextured clear. (code)

**A contrast that narrows the stall** (capture, orchard). The A10's "fragment job never signals PIXELBE_END_RENDER":
- it latched ISP_END_MACROTILE, PM_3D_MEM_FREE and ZLS_FINISHED (`0x4110`);
- it had a BIF write fault at VA 0 from the end-of-tile store;
- a zeroed page at VA 0 fixed it.

Ours differs on each point:
- we never latch ISP_END_MACROTILE (bit 4);
- the fault banks are 0;
- VA 0 is mapped (recipe ZPAGE = 1; inferred for the graphics blobs).

**So our ISP never finishes a single macrotile.** The stall sits before the A10's, and before any PBE or end-of-tile store.

## 2. Untested lessons, ranked (t2)

1. **Busy or idle ISP: one poll, no module change.**
   - Header `+0x3e0` = 0, `+0x3e4` = `0x1038`.
   - `0x1038` is upstream ROGUE_CR_ISP_STATUS: bit 0 EOR, bit 1 ACTIVE.
   - Shot a: mask `0x2`, value 0. Shot b: mask `0x1`, value `0x1`.
   - How to read it:
     - **a parks** (ACTIVE stays set): the A7 family, a pixel task that can't be allocated, so ranks 2, 5 and 6 come next;
     - **a passes, b parks**: an idle ISP that is waiting for input, so rank 3 and the addresses;
     - **both pass**: downstream (the A10 family).
   - Apple's list polls `0x1038` after `0x1040`. The field meanings on Apple's core are taken from upstream (inferred).
2. **W+`0x3bc` (`0x628`) = `0x402`**: one payload line. This is the A7 cause, with the A9/A10 value.
3. **Poll `0x1240`** with no select: mask `0x700`, value `0x100` (PIXEL catalogue index = slot 1), plus a TA sanity shot (mask `0x7`, value `0x1`).
4. **Raster unit 1:** `0x8238` = 1, then `0x1040` mask `0x1` value `0x1`, then mask `0x1f` value `0x1f`. This is request 73's rank 1, and it also exercises the `0x8238` builder.
5. **The A7-form background** (empty scene only):
   - BGRND0 (W+`0xb0`) points at a DOUTU-only kick and a HALT;
   - BGRND2 (W+`0xc0`) holds the HALT data;
   - BGRND3 (W+`0xc8`) = 0;
   - the USC program writes a constant colour.
6. **Size ladder:** BGRND3 = `0x0100000001000000` (field positions inferred), and separately `0x628` = `0x204`.
7. **TE_PSG:** TA W+`0x3c0` = `0x22000`.
8. **Page-table dump at the stall:**
   - PC[0], PD0[0..1], PT0[0] (the VA 0 sink);
   - PT0B `0x10`/`0x30`/`0x31`/`0x40..0x43`;
   - PC[12] and PT4[1] (the programs page);
   - MMU_ROOT[0..3].
9. **A programs-page dump** (`F3_PROG` `+0x000..0x0ff`) compared with the payload. A truncated program was the A9's longest stall.
10. **Apple's border table.** Very low likelihood.

**Ranks 1, 3, 4, 8 and 9 are read-only and fit one boot,** ahead of the field changes. Rank 1 decides whether ranks 2, 5 and 6 or rank 3 come next.

## 3. The keywords (t3)

- **"END_RENDER never":** only the A10 case above. The string does not occur in the Linux or Mesa PRs that were read. The A8 driver waits on it only inside `t7000_3d_wait`.
- **ISP hang:**
  - **A10:** a fixed ISP_RGN `0x14` hung every render above 512 px. Ours is consistent at 4×4 tiles.
  - **A9:** no ISP hang; its ISP lessons are about pass types and PROCESS_EMPTY_TILES cost.
  - **New:** `0x1038` is ISP_STATUS (upstream).
- **ZLS:**
  - the A10's failing job also latched ZLS_FINISHED;
  - ZLS images are written twice in the record;
  - the twiddled extent must be a power-of-two tile count;
  - ZLS is zero for colour-only renders.

  The meaning of our empty scene's lone ZLS_FINISHED is still **unknown**.
- **Fragment lockup:**
  - **A7:** the EVENT_PIXEL_PDS_INFO cause, with PBE offset and ISP_CTL bit 12 ruled out;
  - **A7, LOAD render:** BGRND1 misplaced;
  - **A8:** a 3D lockup with bytes `81 05 81 81`, the same 3D byte as ours (cause not recorded);
  - **A7, under memory pressure:** a rare "locked 3D" that is still open.
- **Type-4:** the decode agrees with ours. It is lockup recovery (+8 arm, +0x24 per-group bytes, object 0x4b), and **it cannot name the stage**.
- **Partial render:** not implemented on any Orchard chip.
  - The TA names its 3D ring entry (`pr_index`).
  - PBE set B at W+`0x540` is probably for it (A8).
  - Scheduler `+0x76c..+0x778` holds the requests.
  - Our 19H394 loader writes ISP_RENDER `0xf08` = 0 itself (no RESUME bit).

  None of this applies to an 18-page scene.
- **Context switch:** PM ids (a load is skipped when the id is current), the A9's "3d-silent" after a switch, and the A10's free-list registration. **Not applicable** to one VM's first job.
- **TA complete:** the A9's W+`0x88` program offset and the A10's four TA causes. The A8's 3D waits on the TA stamp through a firmware barrier. **All done for us.**
- **ISP_CTL pipes:**
  - A8 `0x0003700f` (PIPE_ENABLE 7 = 8 pipes);
  - A9 `0x0023000f`;
  - A10 `0x21000f`;
  - on the A8 the kernel owns ISP_CTL.

  Apple's value was already flown with no change. Pipes versus stages of `0x1040` is still open.
- **BIF/SLC bypass on fragment:** nothing fragment-specific anywhere.
  - The A8 maps everything with bit 3 and writes only SLC_CTRL_MISC `0x3800`/`0x3808`.
  - SLC_CTRL_BYPASS (`0x3828`) is never written.
  - Ours matches.

## What could not be verified

- **The two A10 commits on linux** (404). They were read from the local orchard docs instead.
- **The Mesa PR 23 diff bodies.** Their summary text was read.
- **Whether the graphics blobs were built with ZPAGE = 1.** The recipe is quoted for compute blobs only; rank 8 settles it.
- **The PDS_BGRND3 and EVENT_PIXEL_PDS_INFO field layouts.** Mesa's `cr.xml` is not in the context.
- **The A8 record's `+0x3d4` = `0x1200` target register.**

## Files

- `RESULT.md`.
- `t1-lessons.tsv`: 46 lessons.
- `t2-ranked-untested.tsv`: 10 experiments.
- `t3-keyword-findings.tsv`: 19 findings.

## Reviewer note (cross-reference, 2026-12-01)

Request 75 (`2026-12-01-j81-f3a-pixel-programs-result`) found both field layouts documented in Mesa's `cr.xml`. EVENT_PIXEL_PDS_INFO: const_size bits 0–4 (128-bit words), temp_stride bits 5–8, usc_sr_size bits 9–14 (16-dword units). PDS_BGRND3 is listed field by field in its t2. Computed from our programs' real sizes (8 dwords of EOT data, no temps, 4 common-store dwords), `0x202` is the exact value and `0x402` (the A9 rule) is an over-allocation. Rank 2 here stays a cheap test, but a weaker one than this table suggests.
