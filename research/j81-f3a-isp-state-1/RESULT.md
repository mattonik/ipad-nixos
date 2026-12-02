# Request 89 result: the firmware's own 3D context-store op names the registers that hold the ISP's position (0x360/0x370, ready bits in 0x3f8); read them, the signature block and unit 1 at the stall, and re-fly Apple's pixel words under 0x402

Offline only. Nothing touched the hardware.

## Sources

- **Upstream `pvr_rogue_cr_defs.h`:**
  - ISP_STATUS, ISP_RENDER, ISP_CTL, ISP_XTP_RESUME/STORE;
  - the checksum/signature block 0x5000..0x5120;
  - PERF_* 0x6008..0x6220, the *_PERF blocks and *_PERF_INDIRECT selects;
  - BIF/BIFPM status 0x12d0..0x1358, SLC_STATUS*, SLC_IDLE, TLA_STATUS, MARS/SIDEKICK/JONES_IDLE, EVENT_STATUS.
- **Our 19H394 firmware decodes** (`cm.dis` coremem, `s0.dis` seg0; addresses and offsets only):
  - the microsequence op handlers at coremem 0x80000100 / 0x80000108;
  - the context store 0x800090d0 and resume 0x8000905c;
  - the kick 0x8000902c, the abort/store path 0x80006d98 / 0x80009008, and the skip path 0x80009180;
  - the ISP_STATUS helper 0x800086c0, the PM page-count reader 0x80009268, and the DM-stop helper 0x800091b8;
  - a scan of every RGX offset the firmware touches.
- **The kext** (`dfu/agx19.dis`, the same AGXG4G text at base 0xfffffff00666c000): no reads of any ISP, checksum or perf register were found.
- **The context:**
  - the research log (PP2..PD) and the PA/PB1/PB3/PD check files;
  - request 88's result;
  - module h115 (poll probe, host patches, g2x, f3usc, core_regs mapping) and the builder.
- **Our earlier results:** `j81-f3a-3dpm-1` t3 (loader map), `j81-f3a-pixel-programs` (Mesa XML note).
- **Orchard:**
  - Linux 9d08503bd9 `s8003_fill_3d` / `t7000_fill_3d` / `t7000_3d_wait`;
  - `BRINGUP.md` (PM load words);
  - `a10/RENDER.md` (A10 resume op: ISP_XTP_RESUME, 0x298/0x1c8, ISP_RENDER bit 4).

## Tags

- **code**: upstream, Orchard, our module.
- **fwdis**: our firmware decodes. Some instructions are UNKNOWN, and a base register can be misprinted.
- **orchard**.
- **capture**: our batches.
- **inferred**.
- **unknown**.

Every value quoted from our batches is post-0x402 unless marked.

## 1. Which internal state shows progress or what is awaited (t1)

**The best handle is in our own firmware (fwdis; meaning inferred):**
- The A8X's 3D **context-store op** (coremem 0x800090d0, op handler 0x80000108):
  - waits until **RGX 0x3f8 & 0xc2 == 0xc2**;
  - then saves **RGX 0x360 and 0x370** into the context.
- The **resume op** (0x8000905c, handler 0x80000100):
  - writes them back to **0x298 / 0x1c8**;
  - sets **ISP_RENDER bit 4 (RESUME)**.
- These are the same 0x298 / 0x1c8 the 3D loader zeroes for a fresh render, and the A10's resume op (Orchard RENDER.md) writes them too.
- So 0x360/0x370 are the ISP's live position, and 0x3f8 bits 7, 6, 1 say "storable" (inferred).
- None of the three has been read on the J81. All are inside our core_regs mapping.

**The signature block 0x5000..0x5120 is the second handle** (code; presence and behaviour unknown):
- **IFPU_ISP 0x5068:** IPF to ISP.
- **ISP_TPF 0x5040:** tag flush.
- **ISP_PDS 0x5038:** pixel tasks from the ISP.
- **TFPU 0x5048 / 0x5050, PDS_DOUTM 0x5060.**
- **PBE 0x5058:** pixel back end output.
- **TA-side words:** TE, VCE, PPP, UVS.

Compared between the stalled triangle and the completed empty render (H0), they say how far tile 0 got down the pipe.

**Other registers worth reading:**
- PERF_3D_CYCLE (0x6028), read twice, says whether the hardware still counts the 3D as running.
- These sit outside core_regs, which maps only RGX 0x0000..0x3fff, so they need a temporary mapping like f3usc's.

**Re-read with a control:**
- **ISP_STATUS (0x1038):** after a completed render. PP3's empty-scene ACTIVE dates from 0x202, when the empty render also stalled.
- **0x1040 per unit:** both units, under 0x402.
- **PM words 0x218/0x230/0x398, plus 0x348/0x350, 0x3a0/0x3a8, 0x2000/0x2008:** the firmware's page counters for the usage feedback.
- **0x688:** DM-stop handshake.
- **The BIF/BIFPM/SLC outstanding-read counters.**

**Correction to PB3's "idle deadlock" reading (inferred):**
- JONES_IDLE 0x8328 reads 0 in every tested bit, both at the stall and after a finished render.
- On this core SIDEKICK_IDLE uses 1 = idle.
- JONES is a newer-core group; its fields include TDM, which this core lacks.
- So 0x8328 is most likely not implemented and carries no information.
- BIF_STATUS_MMU 0x1358 = 0 is real only if a busy-state control ever reads it non-zero.

**Also inferred:**
- **ISP_XTP_STORE/RESUME (0x3c00/0x3a00)** would give per-pipe tile and macrotile directly. The A8X firmware never touches them, so they are probably absent.
- **The perf counters** need an enable and event numbers we don't have (unknown).

## 2. What retires a non-empty tile, and the units (t2)

**The steps the empty tile skips, and which ones are ruled out** (capture; inferred):
- An empty tile (0xb0) skips:
  - the control-stream fetch through TE1;
  - the primitive-block fetch through VCE1;
  - rasterisation and tags;
  - probably the ISP to TSP/TPF tag-flush handshake.
- It still runs the background object, ZLS, the end-of-tile task, the PBE emit, END_MACROTILE and END_RENDER. All of those are proven by the clear.
- A terminate-only non-empty tile stalls, and so does one whose TE1 read faults. So the stream fetch and its result are not it.
- ZLS_FINISHED never latches in the stalled cases, so tile 0 never reaches its end-of-tile stage.
- The PM page return (ALIST walk, PM_3D_MEM_FREE) comes after END_MACROTILE. It is a consequence, not the cause (inferred).

**What is left (inferred):**
- something the ISP does because the tile is flagged non-empty, regardless of content, without memory traffic;
- most likely the tag-flush or pixel-task handshake toward the TSP/PDS/USC, which the empty fast path may skip.

**Second raster unit / cluster group 1:**
- Unit 1 reads done (0x1f) in PP2, but that was pre-0x402 (capture).
- The firmware hard-codes two units and polls both (fwdis).
- Nothing shows unit 0 waiting for unit 1.
- What is untested: whether unit 1 finishes non-empty tiles. That is t3 ranks 7 and 8, on the all-16-tiles shot.

**Pipes:**
- A wait on a non-existent ISP pipe is unlikely: ours (PIPE 0, one pipe) and Apple's (PIPE 7) both stall under 0x402 (capture, PY I).
- Mesa's note says even values "should never be used on an 8 USC system". The odd-only 0x0023100f is untested.

**The pixel-output words differ from Apple's and were tested only before 0x402** (code; capture):

| register | ours (Orchard A9) | Apple A8X kext | Orchard A8 |
|---|---|---|---|
| 0x4070 | 0x408 | 0x1fc | 0x1fc |
| 0xfd8 | 8 | 4 | 0 |
| 0xe080 (8 clusters, select 0x8000) | 0x3c3 each | 0 | no partition words |

- Batch ZK ran Apple's full set while every render stalled, so it said nothing.
- If these words map tile work to partitions or pipes the A8X does not have, the non-empty path can wait forever with no traffic while the background/end-of-tile path still works (inferred).
- Every other ISP word the 3D loader writes is listed in t2. For most of them Apple's A8X value is unknown, because no iPadOS 3D record was captured.

## 3. Ranked experiments (t3)

**Read-only first, in one boot:**
1. **g2is** (5 x 8 host reads inside core_regs): 0x1038, 0x3f8, 0x360, 0x370, the PM words, 0x688, 0xf00/0xf08/0xf10, CLK_STATUS, and the BIF/SLC read counters.
   - Read at the TA end, at the stall twice, and after the H0 render.
   - Also on the terminate-only shot.
2. **f3usc at the stall.**
3. **g2sig:** signature and perf words through temporary mappings, last in the boot.
4. **g2xtp.**

**Firmware polls** (flag 0x2000; header +0x3e0 select, +0x3e4 register, +0x3e8 mask, +0x3ec value):

| rank | select | register | mask | value | shot |
|---|---|---|---|---|---|
| 5 | 1 | 0x1038 | 2 | 0 | g5iF |
| 6 | 0xffffffff | 0x1038 | 2 | 0 | H0 |
| 7 | 1 | 0x1040 | 1 | 1 | all-16-tiles |
| 8 | 1 | 0x1040 | 0x1e | 0x1e | all-16-tiles |
| 9 | 0xffffffff | 0x3f8 | 0xc2 | 0xc2 | g5iF |
| 10 | 0 | 0x1040 | 1 | 1 | H0 |

**Then record fields** (blob GFX header +0x80 = W+0x3c0, +0x84 = W+0x3c4, +0x88 = W+0x3c8, +0x158..+0x197 = W+0x118..0x150):
- **Rank 11, Apple's full set:** 0x0003700f / 0x1fc / 4 / 0xe080 = 0, on the triangle, the terminate-only stream and the clear.
- **Rank 12:** Orchard's A8 set.
- **Rank 13:** 0xe080 = 0 alone.
- **Rank 14:** odd PIPE 0x0023100f.

**Then select-only host writes:**
- **Rank 15:** 0x8238 = 1 with g2is call A, to see whether 0x360/0x370 are banked per unit.
- **Rank 16:** 0x8000 = 0..7, to verify the per-cluster words.

What every outcome means is in t3.

## Not verified / unknown

- **The names and exact meaning of 0x3f8, 0x360, 0x370, 0x298, 0x1c8, 0x388, 0x380, 0xf10, 0x688, 0x348/0x350, 0x3a0/0x3a8, 0x2000/0x2008 and 0x1040.** The roles come from the firmware's use of them (inferred).
- **Whether the signature block 0x5000..0x5120 and PERF_* 0x6008..0x6220 exist on this core,** whether they need an enable, and whether a render clears them.
- **Whether host reads above 0x3fff are safe.** core_regs maps only 0x4000 bytes.
- **A likely bug in module h115:** g2x's third call reads 0x8238, 0x8388 and 0x4070 through core_regs, past the end of its 0x4000-byte mapping. Check that call before trusting its values.
- **Whether JONES_IDLE exists, and whether BIF_STATUS_MMU ever reads non-zero.** That is, whether "no outstanding request" holds at all.
- **Whether ISP_XTP_STORE/RESUME exist** on the A8X.
- **Whether 0x360/0x370 and ISP_STATUS are banked by 0x8238.**
- **Apple's A8X values for most loader words.** No iPadOS 3D record has been captured. The kext pixel set (request 62) is the only A8X reference.
- **Whether an empty tile skips the TSP tag-flush handshake.** That is the Rogue design as inferred; there is no public document for this core.
- **The perf counters' event numbers.**

## Files

- `t1-state-registers.tsv`
- `t2-tile-retire-and-units.tsv`
- `t3-ranked-experiments.tsv`
