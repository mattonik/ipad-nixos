# Request 90 result: 0x360 = 0 means tile 0 never retired, and the PM counters are only its consequence; the terminate-only tile finishes rasterising and then blocks, so the stall is in the hand-off after the ISP; GARTEN busy is the firmware itself

Offline only. Nothing touched the hardware.

## Sources

- **The context:**
  - the research log "Batch PE result" and the PE check (all 40 g2is values per shot: TA end, stall, end);
  - the PD/PA checks;
  - my request 89 result;
  - module h116 (g2is list, poll probe, core_regs = 0x4000 bytes).
- **Upstream `pvr_rogue_cr_defs.h`:** SIDEKICK_IDLE, SLC_IDLE, SLC_STATUS*, BIF/BIFPM status, CLK_STATUS, ISP_STATUS, the signature/perf blocks.
- **Orchard:**
  - `BRINGUP.md`: PM load words 0x218/0x230/0x398, "pages | top << 22";
  - Linux 9d08503bd9 A8/A9 3D fills.
- **Our 19H394 firmware decodes** (`cm.dis`, `s0.dis`; addresses and offsets only):
  - the context store 0x800090d0 and resume 0x8000905c;
  - the end/abort path 0x80006d98 -> 0x80009008;
  - the skip path 0x80009180;
  - the seg0 3D loader variant at 0x10018090;
  - init 0x1001cab4;
  - the scene-end PM feedback reader 0x80009268;
  - the busy predicate 0x80009244.
- **The kext** (`dfu/agx19.dis`): no host-side access to any of these registers was found.

## Tags

- **code**.
- **fwdis**: some instructions are UNKNOWN and base registers can be misprinted.
- **orchard**.
- **capture**.
- **inferred**.
- **unknown**.

## 1. Decode (t1)

**0x360 is a hardware position register; nobody writes it (fwdis; meaning inferred):**
- The firmware only reads it, in the context-store op.
- It reads 0 in both stalls and 0xffff after a finished render.
- So 0 means the ISP's first tile slot: the position advances only when a tile retires, so tile 0 never retired. 0xffff is an all-ones "past the last tile" marker.
- 0x370 is 0 everywhere, so it carries nothing for one macrotile.
- Whether 0x360 is per raster unit is unknown. PE's control shots do not say which 0x8238 select was current.

**0x388 is firmware-managed** (fwdis; inferred):
- the seg0 3D loader writes it 0 at each 3D start;
- firmware init writes it 1, together with 0x380 = 1, 0x298 = 0 and 0x1c8 = 0;
- the end/abort path writes it 1 (0x80009008, with 0xf10 = 0).
- So 1, 0, 1 across TA end, stall and finished render just means the end path never ran. It is a consequence.

**The PM words count pages held, and are a consequence** (fwdis; capture; orchard; inferred):
- **0x348 / 0x350** are the free-stack top index for the TA side and the 3D side.
  - 0x2a = 42 matches the top field of 0x230 = 0x0a800040.
  - 0x3f = 63 means the full stack after return.
  - So 0x3f − 0x2a = 21 pages are checked out.
- **0x3a0/0x3a8 = 12 and 0x2000/0x2008 = 9** are two page classes still held. 12 + 9 = 21 exactly, and 12 is also the 3D-side load word 0x398.
- The firmware's scene-end reader 0x80009268 copies all three pairs into the usage feedback.
- So yes: 21 pages are checked out and not returned, because pages come back only at macrotile/render end. This is a consequence, consistent with PA/PD.
- Which class is TE and which is VCE is unknown.

**SIDEKICK_IDLE bit 2 is GARTEN and bit 4 is BIF128** (upstream layout; 1 = idle on this core):
- **GARTEN** (META's wrapper and memory port) is busy at the TA end too, before any 3D. It is idle only after a finished render.
  - So it tracks the firmware having outstanding work, not a stuck ISP request (inferred).
- **BIF128** (the 128-bit memory interface) is busy only at stalls, and only in some samples. SLC_IDLE bits 2..4 behave the same way.
  - So something is issuing transfers while the 3D waits.
  - With MMU requests at 0 and no fault, the most likely source is META polling memory through GARTEN (inferred). The requester is not identified.

**Also from PE (capture):**
- **ISP_STATUS reads 3 even after a finished render.** ACTIVE carries no information, so the blocked unit-1 ACTIVE poll proves nothing.
- **ISP_CTL reads back 0x0003000f.** Bit 21 does not stick on this core.

## 2. What holds tile 0 (t2)

**The two stalls stop at different points:**
- **The terminate-only tile finishes rasterising** (unit 0 0x1040 = 0x1f, ISP clock gated), yet 0x360 stays 0.
- **The triangle tile is still in the ISP** (bit 0 clear, ISP clocked).

**One blocker explains both: the hand-off of a non-empty tile out of the ISP** (inferred):
- the path is tag flush to the TSP/TPF, then the PDS pixel task, then the USC, then end of tile;
- an empty tile skips it, because the background and end-of-tile path needs no tag flush;
- the triangle's ISP is back-pressured because it has a primitive to hand on.
- No stall sample has ever shown TSP, PDS, USC or PBE clocked.

**No two-unit rendezvous is evidenced:**
- the unit-1 ACTIVE poll is void (ACTIVE stays set after a good render);
- unit 1 read done before 0x402 (PP2).
- Open: whether the host reads were of unit 0, and whether unit 1 retires non-empty tiles (t3 ranks 3 and 4).

**What would make the hand-off arrive:** the words that route pixel work to pipes, clusters and output partitions: ISP_CTL PIPE, 0x4070, 0xfd8 and the 8 per-cluster 0xe080 words. This is exactly batch PF2.

**What each PF2 outcome would mean:**
- **The triangle renders:** those words gate the hand-off. Bisect with PF2's own shots.
- **Terminate-only renders but the triangle stalls:** the tile-end hand-off is fixed, and the per-primitive raster has a second blocker. t3 rank 10 tests the scissor/depth-bias tables.
- **0xe080 = 0 alone renders:** the A9 partition words (0x3c3) were the blocker.
- **The odd PIPE value alone renders:** the even pipe value Mesa warns about for 8-USC cores was the blocker.
- **The Apple-set clear breaks:** the clear's path uses those words too. Keep ours for the clear.
- **Nothing changes:** go to the signature block (t3 rank 5), the USC slots (rank 6) and the META-halt test (rank 9).
- **In every PF2 shot,** 0x360 leaving 0 means progress, even if the render stalls later.

## 3. Ranked experiments (t3)

**Read-only first:**
1. **A 256-sample sampler of 0x3c8, 0x3898 and CLK_STATUS** at the TA end, both stalls, and after H0.
2. **Firmware polls on 0x3c8:**

| poll | select (+0x3e0) | register (+0x3e4) | mask (+0x3e8) | value (+0x3ec) | shot |
|---|---|---|---|---|---|
| BIF128 idle | 0xffffffff | 0x3c8 | 0x10 | 0x10 | stall |
| GARTEN idle | 0xffffffff | 0x3c8 | 0x04 | 0x04 | stall |
| control | 0xffffffff | 0x3c8 | 0x10 | 0x10 | H0 |

   If the BIF128 poll passes, META's own traffic was the "busy".
3. **Host select writes of 0x8238 = 0/1** (temporary 0x8000 mapping), each followed by reads of 0x360, 0x370, 0x1038, 0x1040, 0x3f8 and CLK_STATUS. This tells whether the position is per unit, and which unit holds tile 0.
4. **Unit-1 0x1040 polls on the all-16-tiles shot.**
5. **The signature/perf block 0x5000..0x5120 and 0x6008..0x6220** through temporary mappings. ISP_TPF and ISP_PDS show whether anything left the ISP.
6. **f3usc at the stall.**
7. **SLC/BIF/BIFPM outstanding-read counters,** plus 0x2b0, the firmware's own busy predicate.
8. **Correct reads of 0x4070, 0xfd8, 0x8238 and 0x8388,** plus the per-cluster 0xe020/0xe080 through the 0x8000 select.

**Then:**
9. **Halt META and resample 0x3c8** (destructive, last). It decides whether any GPU unit holds a transaction.
10. **Real zeroed scissor/depth-bias tables,** only after PF2.
11. **ISP_RENDER/XTP nudges are not recommended.**

## Not verified / unknown

- **The names of 0x360, 0x370, 0x388, 0x380, 0x348/0x350, 0x3a0/0x3a8 and 0x2000/0x2008,** and the field layout of 0x360 (16-bit index, or X/Y bytes). The decode comes from firmware use and the PE values (inferred).
- **Which page class is 12 and which is 9.**
- **Whether 0x360, 0x1038 and 0x1040 are banked by 0x8238,** and which unit PE's host reads saw.
- **The requester behind BIF128 / SLC_IDLE busy.** META polling is inferred, not shown.
- **SLC_IDLE bits 2..4 on this core.** The upstream names belong to newer cores.
- **Whether an empty tile really skips the tag flush.** That is the Rogue design as inferred.
- **Whether the signature/perf blocks exist here,** and whether host access above 0x3fff is safe. 0x8238 itself is above core_regs, so the select write needs a temporary mapping.

## Files

- `t1-register-decode.tsv`
- `t2-busy-units-and-rendezvous.tsv`
- `t3-ranked-experiments.tsv`
