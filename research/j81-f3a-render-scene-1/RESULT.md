# Request 91 result: RGX 0xfd8 is a per-ISP tile-slot count (Apple writes 4 for one RGBA8 target), the target layout is chosen in PBE word 0, and the path to real frames runs through Orchard's A8 driver

Offline only. Nothing touched the hardware. This result was prepared in three parts (questions 1–2, 3 and 4) and merged; each part's sources are listed under its own heading.

## Sources

### Questions 1 and 2

- **Context:**
  - the battery log, sections PE, PF2 and PG, with their check files;
  - module h116 `j81-gpu.c` (target mapping `F3_TGT`, PT0B);
  - `j81_f3a_build.py` (the new defaults);
  - `j81_show_target.py`.
- **Request 62 result** (`j81-f3a-usermode-1/RESULT.md`, `t2-3d-record-vs-kext.tsv`): the AGXG4G 3D record builder, HAL slot `0x1a0`, and its formulas for W+0x3c0/0x3c4/0x3c8.
- **Our 19H394 firmware decodes** (addresses only):
  - core `0x80007cf8` (loader store to `0xfd8`);
  - seg0 `0x100180c0` (a second loader copy);
  - seg0 `0x1001d7a0` (a read-modify-write of `0xfd8`).
- **Orchard Linux `9d08503bd9`:**
  - `s8003_fill_output` / `s8003_fill_3d` (A9);
  - `t7000_fill_3d` (A8);
  - `pvr_apple.h` `r_fd8` and `pvr_apple_t8010.c` (A10).
- **Orchard docs:**
  - `a10/RENDER.md` (0xfd8 = 4 on iOS 10; "full Morton order (y bit first)");
  - `MEMORY.md` (A8 PBE words, linear 32-row rule, padding).
- **OrchardLinux/mesa `7df85604e5`:**
  - `g5p_pbe.h` `g5p_pbe_a8_reg_words`;
  - `pbestate.xml` (MEMLAYOUT, linestride);
  - `cr.xml` (ISP_CTL PIPE_NUM table, USC_PIXEL_OUTPUT_CTRL).
- **Upstream `pvr_rogue_cr_defs.h`:** no `0x0FD8`; SIDEKICK_IDLE bit names.

### Question 3

- **The context:** the research log (PX, PE, PF2, PG); module h116 (record and TA block words, PT0B map, F3_TGT, F3_PMPOOL); `j81_f3a_build.py` (rt_w/rt_h scale words).
- **Our earlier decodes:**
  - requests 76 and 81 (the primitive block and lane compression);
  - request 85 (the PM pages used);
  - the 3D loader map (record W offsets to registers).
- **Request 80** (`out85`): the fragment programs.
- **Orchard Linux `9d08503bd9`:**
  - `s8003_rt_derive` (tiles, macrotiles, region, TPC, scale and tiling words);
  - `s8003_fill_3d` (the ZLS image slots);
  - `s8003_prepare_job` (the pool-size rule).
- **Orchard Mesa `7df85604e5`:**
  - `ipf.xml`, `ppp.xml` (REGION_CLIP, STATE_TERMINATE, VARYING, OUTPUT_SEL, ISPA), `cr.xml` (ISP_ZLSCTL, ISP_ZLS_PIXELS);
  - `pvr_arch_g5p_gfx.c` (the static fragment words and the coefficient program).
- **Orchard docs:**
  - `MEMORY.md`: A8 PBE words, ZLS tile rounding, colour padding, region and TPC sizes;
  - `a10/MESA.md` (ZLS words, 0xfd8 as ISP_ZLS_PIXELS on the A10);
  - `a10/RENDER.md` (ISP_RGN size dependence, the 1536x2048 terminate `00bc003f`).

### Question 4

- **Module h116** (`context/source/j81-gpu.c`, 5096 lines):
  - power and identity: `step_precheck`, `step_pmgr`, `step_activate`, `step_batch`;
  - boot: `step_h` (h3pb, h7f1/h7f2), `f3_load`;
  - jobs and rings: `f3_job`, `f3_j1p`, `f3_drain`, `f3_g1pm`, `f3_g1ta`, `f3_g2fr`, `f3_3dwait`;
  - flushes, display and the step interface: `f3_j2r`, `f3_fb*`, `step_rearm`, `step_store`, `status_show`.
- **The builder** (`j81_f3a_build.py`): the offline heap image, CONFIG/POLICY constants, J81_3D_DEFAULTS (0x628 = 0x402, 0xfd8 = 4). Also `j81_show_target.py` and `j81_blit_library.py`.
- **The research log:** batches BL, BU, FB3–FB5, PE, PF2 and PG.
- **Orchard Linux 9d08503bd9** (local copy named in the brief):
  - `pvr_apple.c`: fw load, firmware IRQ, debugfs;
  - `pvr_apple_queue.c`: drm_sched queue, timeout;
  - `pvr_apple_layout.c`: the A10 layout builder, a model of a pure layout function;
  - `pvr_apple_s8003.c` t7000_*: `t7000_ldr_mem`, `t7000_init_build`, `t7000_boot`, `t7000_bridges`, `t7000_release`, `t7000_publish`, `t7000_submit_compute`, `t7000_pm_build`, `t7000_rgn_ring`, `t7000_fill_ta`/`t7000_fill_3d`, `t7000_submit_geom`/`t7000_submit_frag`, `t7000_irq_checked`, `t7000_stuck`/`t7000_report_hang`, `T7000_FW_FLAGS`/`T7000_VM_FLAGS`, `S8003_IMAGE_VA` 0xe1c0000000.
- **Our request 64 result** (`research/j81-f3a-linuxpath-1/t4-patch-series.md`): the 14-patch series and the 19H394 layout differences.
- **Orchard docs:** `A8X.md`, `SHADERS.md`, `DISPLAY.md`, `a10/MESA.md` (the simpledrm kmsro path).

## Tags

- **code**.
- **fwdis**.
- **orchard**.
- **capture**.
- **inferred**.

## Short answers

### 1. What RGX 0xfd8 is and why it must be 4

- **No open source names it.** Upstream has no register at `0x0FD8`, and Mesa's XML has no offsets (code). So the name is **unknown**.
- **What it does is fairly clear.**
  - **Apple's A8X kext:** it computes the word together with ISP_CTL's PIPE_NUM field `f`: `0xfd8 = (f + 1 > 3) ? (f + 1) >> 1 : 1` (fwdis, request 62).
    - f = 7, width 2 → **4**;
    - the f = 5 flag → 3;
    - partition mode → 1;
    - never 0.
  - **The match with Rogue:** `(PIPE_NUM + 1) >> 1` is exactly the per-ISP tiles-in-flight column of Rogue's PIPE_NUM table for two cluster groups (7 → 4 + 4, 5 → 3 + 3) (code).
  - **Orchard's A9:** writes the pixel-output partition count `0x4000 / (width << 10)`, which is 8 for width 2. It halves for width 4 or 4× MSAA (orchard).
  - **Reading:** both describe how many tiles the ISP may keep in flight into the pixel output. So **0xfd8 is a per-ISP tile-slot / output-partition count, not a tile size or a mode** (inferred, strong).
- **It need not match ISP_CTL.** Our ISP_CTL runs PIPE 0 (reads back `0x0003000f`) and still renders with 4 (capture, PG H2x).
- **Why 0 and 8 stall only a non-empty tile** (inferred):
  - The ISP position (`0x360`) stays 0 and unit-0 `0x1040` bit 0 never sets, so the ISP never starts rasterising tile 0 (capture, PE).
  - An empty tile with PROCESS_EMPTY_TILES goes background-only: no rasterisation, no tag or tile slot, just the background and end-of-tile tasks. So it renders with any value.
  - With 0 there is no slot.
  - With 8 the count exceeds what the A8X implements. Apple's formula caps it at 4 per ISP, and 8 is the A9's partition count. The ISP then waits on a slot that never frees.
- **SIDEKICK bits 2 and 4 are GARTEN and BIF128** (upstream names), memory-interface units. Nothing ties them to 0xfd8. Their busy state is a symptom of the hung render (inferred).
- **For other targets:**
  - The kext's inputs are PIPE f, a flag byte, partition mode and pixel width (only width 2 is decoded). The render-target size is not one of them (fwdis).
  - **Keep 4** for one RGBA8 target at 1×.
  - For wider pixel output (MRT, width 4/8) or 4× MSAA the A8X value is **unknown**. The A9 halves it, and the firmware helper at seg0 `0x1001d7a0` rewrites the low 5 bits from a width-like field (values 1/3/6; decode unreliable).
  - **Cheapest check:** 0xfd8 = 1, 2, 3 (expect render) and 5 (expect stall) on g5i. W+0x3c8 = blob GFX header `+0x88`.

### 2. Render-target layout

- **The layout is chosen only by the PBE words** (code, orchard). The EOT block's format word `0x2` = packmode U8U8U8U8 | UNORM; it is not a layout flag.
  - **REG_WORD0** (W+0x158 → `0x1510`): memlayout bits 32–33 (0 LINEAR, 1 TWIDDLE_2D); linestride bits 34–49 in 2-pixel units, `(stride_px − 1) >> 1`.
  - **REG_WORD1** (W+0x160 → `0x1550`): maxclip; log2 sizes size_x bits 60–63 and size_y 28–31, for twiddled only.
- **Linear 1536×2048 BGRA8** (exact words, Mesa's A8 packer):
  - W+0x158 = `0x02000bfc60a00000` (RGBA byte order: `0x02000bfc68800000`);
  - W+0x160 = `0x000005ff000007ff`;
  - EOT block = `{VA lo, VA hi, 0x2, 0}`;
  - packmode unchanged;
  - stride 6144 bytes;
  - both sides are multiples of 32, so no row padding.
- **Mapping:** 12 MiB (`0xc00000`, 3072 pages) contiguous in GPU VA. Today's 2 MiB PT0B window and 8 MiB region are too small, so it needs its own page-table range (code).
- **Not the display framebuffer yet:** the GPU can read but not write it (capture, FB5). Render into our own buffer, then copy.
- **Twiddled targets:**
  - Morton order runs across the whole surface, not per tile (orchard A10, inferred for the A8X).
  - 1536×2048 would need padding to 2048×2048 (16 MiB, W1 `0xb00005ffb00007ff`). Use linear instead, as Mesa does for non-power-of-two targets.
- **Correction to `j81_show_target.py`:** the bit order is **not established**.
  - The g5i triangle {x ≥ 8, y ≥ 8, x + y ≤ 30} is symmetric under x↔y, so the "x on even bits" decode proves nothing.
  - Orchard's A10 says y bit first.
  - **Test:** an asymmetric triangle, e.g. vertices (8,8) (24,8) (8,16).

### 3. A short roadmap to a real frame (t3-roadmap.tsv)

**Correction to my requests 81–88.** The TA output, the PM set, the region headers and the macrotile array decoded in requests 76–88 were right all along (capture: batch PG).

The non-empty-tile stall was RGX 0xfd8 = 8 instead of 4. These leads of mine were wrong:
- the end-of-macrotile/PM page return (requests 81–85);
- the "fetch returned / tile-retire handshake" (request 87);
- the S+0x70 TE companion (request 88).

The PE observations were symptoms of the ISP never starting tile 0: ISP position 0, 21 pages not returned, the SIDEKICK bits busy.

**(a) Larger targets.** The words follow Orchard's `s8003_rt_derive` (orchard, code):
- tx = ⌈w/32⌉ and ty = ⌈h/32⌉;
- tiles per macrotile side mx = round_up(⌈tx/4⌉, 4), always a 4×4 grid of macrotiles;
- region headers 5·(4mx)·(4my) B;
- ISP_RGN (0xf28) = mx·my·5/4;
- 0xf18 = mx<<16 | my;
- TE_MTILE = m<<18 | m<<10 | 3m;
- 0xc20 = mx·my;
- TPC = next_pow2(4·max(mx, my))²·8 B.

**Per size:**
- **256×256:** the grid is unchanged (0x14, 0x00040004, 1280 B, 2 KiB). Only the screen/clip/viewport/terminate words, the target mapping and the PBE size word change.
- **Above 512 px:** macrotiles become 8×8 tiles, and ISP_RGN must follow (a fixed 0x14 hangs on the A10, orchard).
- **1536×2048:**
  - the words are: mx 12, my 16, ISP_RGN 0xf0, 0xf18 0x000c0010, header 15360 B, TPC 32 KiB;
  - the computed terminate word is `00bc003f`, which equals the A10's iPadOS capture (orchard);
  - it needs memory moves: the TPC overlaps the VDM page, and the 12 MiB target and a ~98-block pool (Orchard rule ⌈(50 + tiles)/32⌉) do not fit the 8 MiB region.

**The PBE size word:** our W+0x160 = 0x5000001f5000001f decodes exactly as Orchard's A8 PBE word 1 (max clip 31, log2 5). Word 0 bit 32 = twiddled, which explains the Morton target.

**What to write:**
- 256×256 twiddled: 0x800000ff800000ff;
- 1536×2048 linear: word 0 0x02000bfc68800000, word 1 0x000005ff000007ff (inferred).

**First risk: 0xfd8 may be size-dependent.** Orchard's A10 notes call 0xfd8 ISP_ZLS_PIXELS, (w−1) | (h−1)<<15. 4 matches no such formula at 32×32, so on the A8X this is unknown. Try 4 first, then the formula.

**(b) Several triangles and colours.**
- **More triangles:** count 3N in the INDEX_LIST, and a 3N-vertex buffer (≤ ~42 triangles in the programs page). The TA packs the primitive blocks itself: up to 128 primitives and 64 vertices per block, about 3 B of index per triangle, lane-compressed XYZ.
- **A colour per draw:** a new PPP uniform block (UNIFORMDATABASE + 16-byte DMA data + colour) before each draw's INDEX_LIST. The proven programs stay.
- **A real varying** (per-vertex colour), as Mesa's A8 path does it:
  - OUTPUT_SEL vtxsize 8;
  - PPP VARYING0 = 4;
  - a coefficient PDS program (DOUTI per item, data padded to 16 B, code at VARYINGBASE + 16·pds_varyingsize);
  - SIZEINFO1 pds_varyingsize / usc_varyingsize = 1;
  - a fragment USC that reads the iterated colour.
- **First risk:** the DOUTI and iterate encodings have never run on the J81 (inferred).

**(c) Depth.**
- **Single pass:** no ZLS is needed. Change ISPA to 0x00320f00 (LESS, depth write on); the background object initialises depth to 1.0 (code).
- **Load/store:** ZLSCTL (W+0x80 and its copy W+0x618) with zstoreen | storetwiddled | loadtwiddled | forcezstore (the A10 iOS D32F store word 0x000a2004). The A8 extents are in tiles − 1, **rounded up to a power of two** when twiddled; Orchard's lesson is that the plain count breaks non-power-of-two sizes.
- **The plane:** D32F, each side 32-aligned and padded to a power of two, Morton order, at W+0x88/+0x90 (0xf50/0xf58).
- **Risks:** A10 needed ISP_AA mode 1 for stores (orchard); 0xfd8 may also be the ZLS size here (unknown).

**(d) A textured quad.**
- **What it needs:**
  - a twiddled power-of-two RGBA8 texture;
  - image and sampler state (`texstate.xml`) DMA'd into the common store by the TEXUNICODEBASE program, with SIZEINFO1 sizes to match;
  - UVs as the (b) varying;
  - the G5P sample instruction.
- **Border colour table:** config +0x1b8 is zero today. It should not matter with clamp-to-edge (inferred).
- **First risk:** the sample encoding and the state DMA have never run on the J81.

**Order.**
1. 256×256 clear, then one big triangle;
2. two triangles in two colours;
3. depth LESS;
4. 544×512 (the 8×8 macrotile jump);
5. the varying;
6. 1536×2048 linear;
7. ZLS;
8. texture.

### 4. Linux driver path

**No new driver: put the A8X on Orchard's t7000 path** (code, orchard).
- Every hack in our module maps onto an existing Orchard hook (request 64).
- The only new code paths are:
  - the 19H394 layout table, keyed on the LDR hash;
  - META core memory in the A8 loader;
  - the 64-bit SLC word;
  - the A9-form records with the A8X pixel words;
  - the useqwait cut-off quirk.
- Everything else is A8 logic Orchard already runs on the iPod touch 6. The order is in t4.

**The hacks that must become driver logic:**

| Order | Hack today | Becomes |
|---|---|---|
| 1 | The offline blob (builder + LDR tool + `f3_img`) | `request_firmware` + in-kernel LDR parsing + `t7000_init_build` from a table entry |
| 2 | The sysfs power, bridge and boot steps (`pmgr`, `batch`, `h3pb`, `h7f2`) | `t7000_boot` / `t7000_bridges` / `t7000_release` |
| 3 | Ring slots fixed at %16, at most 4 jobs, event ring drained only inside polls | `t7000_publish` + a poll work that acknowledges every ring |
| 4 | One hand-built page catalogue in one 8 MiB region | GEM + gpuvm, with an MMU_ROOT slot per VM (our 0x9 PTE flags = Orchard's `T7000_VM_FLAGS`) |
| 5 | Compute | `t7000_submit_compute` with A9 record offsets, plus useqwait + pad 50 as a T7001 quirk |
| 6 | TA/3D: one fixed PM set, fixed region, TPC and target | `t7000_pm_build` / `t7000_rgn_ring` / `t7000_fill_*` in A9 form |
| 7 | 15 msleep(1) polling loops | the firmware IRQ, keeping polling as fallback |
| 8 | Watchdog reset | lockup detection (CONFIG +0x254 = 1, type-4 record) + drm_sched timeout + power-cycle reset |
| 9 | Host SLC flushes and host patches | dropped |

- **Host SLC flushes:** the finish ops already flush the SLC (fwdis), and user memory is SLC-bypass mapped.
- **Host patches:** they were experiments only. The triangle renders without them (capture: batch PG).

**What can be borrowed as-is** (orchard):
- the loader and fw load;
- boot stream, Fender, PS_GFX and revision check;
- rings, doorbells, publish and wait;
- VM, GEM and MMU flags;
- the drm_sched queue and timeouts;
- fault and hang reports;
- IRQ plumbing;
- the PM set and region-ring structure;
- the debugfs job view.

**What is A8X-specific** (capture / code / KC):

| Area | A8X detail |
|---|---|
| Firmware image | core memory, 0xc590 bytes |
| 19H394 offsets | INIT −0x24; PLATFORM +0x2f0/+0x2f8/+0x300; CONTROL +0x1044/+0x1048; POLICY 0x938 |
| Bridges | 66 stores, re-applied after every power-on |
| Power | dwi kept on; PLL4/MCC stores (never ablated) |
| Identity | revision 0x00070500 |
| SLC word | 0x00035500_00300001 |
| Perf states | 4 + 4 |
| Records | A9 forms (compute 0x290, TA 0x560) with 8-cluster arrays |
| 3D record words | W+0x3bc = 0x628 = 0x402 (shared size counted at twice the unit; PDS_BGRND3 undoubled); W+0x3c8 = 0xfd8 = 4 (Orchard's A8 code writes eot/ISP_CTL at the A8 offsets) |
| 3D wait list | Apple's A8X list over raster units 0 and 1 (0x8238); ours uses 0x8388 and still completes, inferred |
| Render target | Morton-twiddled by default |
| Firmware IRQ | the PLATFORM IRQ word is unknown, so start polled |

**Smallest usable first milestone, M1: renderD128 with compute only, polled** (inferred).
- It is Orchard's driver with ranks 1–8. Fragment jobs stay refused (request 64 patch 12).
- **Userspace:** Orchard Mesa's Vulkan compute (the G9P compiler in A9 mode, apple_g4p) with one T7001 device-info entry: BVNC 7.5.8.3, 8 clusters, residency rules, the A8 end-of-pass tail. Then compute tools and our fill, copy and blend kernels run as SPIR-V.
- **What it gives NixOS:** GPU 2D into buffers in normal RAM, then a CPU damage copy to simpledrm (the request 86 W1 design).
- **Why not write the screen directly:** the GPU can read the iBoot framebuffer but cannot write it (batch FB5, capture).

**Second milestone, M2: geometry and fragment** (rank 11).
- **Display:** the simpledrm GBM kmsro path that Orchard's A10 uses (89–98 fps):
  - scanout buffers are simpledrm dumb buffers in normal RAM, which the GPU can write (FB5 T2);
  - simpledrm CPU-copies the damage to the iBoot framebuffer.
- **Userspace:** Mesa needs the A8X EOT info rule (0x402) where the A8 emits 0x202, and the twiddled/linear target choice. Then Zink + GLES gives a Wayland compositor.
- **Later:** direct scanout through adbe/dart-disp0, which removes the copy.

**Effort:** about 450 changed or new lines in Orchard's files for M1, plus about 300 for M2, against roughly 5000 experiment lines in h116. Most of those 5000 are dumps and the step machine, which are deleted (inferred, from request 64's split).

## Reviewer notes (merge, 2026-12-02)

- **Two readings of 0xfd8, one test.**
  - **Part A (question 1):** reads it from the 19H394 kext's formula, (PIPE_NUM + 1) >> 1 with the ISP_CTL `f`, giving 4 for width 2, as a per-ISP tile-slot / output-partition count.
  - **Part B (question 3):** notes that Orchard's A10 notes call the register ISP_ZLS_PIXELS, and that 4 fits no such size formula at 32×32.
  - **Resolving them:** both put the risk in the same place, other target sizes and output widths. Fly 0xfd8 = 4 at 256×256 first (part B), then the ladder 1, 2, 3, 5 (part A).
- **Corrections to earlier results:**
  - **Requests 81–88** chased the PM page return and the non-empty-tile path. The TA output, PM set, region headers and macrotile array were right all along; the non-empty-tile stall was 0xfd8 = 8 (part B says so in its answer).
  - **Request 86** concluded that the GPU reads zeros from the boot framebuffer. Batches FB3–FB5 (run after it) show the GPU can READ it: FB2's zeros were the CPU's write-combining writes not yet visible. GPU WRITES into it still never appear, so render into our own RAM and copy changed areas to simpledrm, as part C plans.
- **The twiddle bit order** (x on even bits, in `j81_show_target.py`) is not yet proven. The g5i triangle is symmetric under x↔y; an asymmetric triangle settles it (part A).

## Not verified / unknown

### Questions 1 and 2

- The name of RGX 0xfd8.
- Its A8X value for pixel width 4/8 and for 4× MSAA.
- Whether values 1–3 render and 5–7 stall (not yet flown).
- Who calls seg0 `0x1001d7a0`, and its real branch table.
- Why Orchard's A8 leaves the slot at 0.
- The twiddle bit order (x-first or y-first) on the A8X.
- A linear target on the A8X: never rendered. The words are Mesa's A8 packer, unflown on J81.
- TILED memlayout (3): untested on any Apple part.

### Question 3

- **What 0xfd8 is on the A8X** and whether it must change with the target size (Q1's owner). A10's ISP_ZLS_PIXELS reading does not fit 4 at 32×32.
- **Whether the end-of-tile data block** ({0x240000, 0, 2, 0}) or other record words also carry a target size or layout on this core.
- **The PBE word values** for 256×256 and for linear 1536×2048 are derived from Orchard's A8 bit layout, never run.
- **The vertex DMA size limit**, and the exact TA block-splitting rules for N primitives.
- **Whether the TA starts a new primitive block on every PPP PDS-state change.**
- **The ZLS_FORMAT_TYPE value for F32 on this core, and whether ISP_AA must change for ZLS stores.**
- **The G5P USC iterate and sample encodings, and the coefficient program's DOUTI form on the J81.**
- **The PM page cost per primitive at scale.** Our only data point is 33 frames for one triangle (VCE 16 pre-reserved). Orchard's per-tile rule is for the A9.

### Question 4

- The PLATFORM IRQ word for 19H394. The firmware interrupt on J81 is never used, so M1 starts polled.
- Whether the PLL4/MCC PMGR stores and the extra GFX power cycle are really needed (never ablated).
- Whether Orchard's A8 boot stream and init build work unchanged with only the 19H394 table entry. The GUESS values in our builder were never ablated.
- Whether the useqwait + pad 50 delay holds for every user workload. BU passed 8192 × 256 lanes; there is no real drain yet.
- PM sizing for real frames: one 32×32 triangle is the only proven render. Macrotiles, partial renders, several triangles, the 0xfd8 rule for other target sizes and Apple's two-raster-unit wait list are untested.
- Recovery after a real hang on J81, through a power cycle and re-init in the same boot (f3rearm works between clean shots only).
- How Mesa's A8 compute and graphics paths behave on the A8X: the iPod is tested, J81 is not.
- Chip info {3,2,0,8} on J81 (KC only).

## Files

- `t1-0xfd8-decode.tsv`: question 1.
- `t2-target-layout.tsv`: question 2.
- `t3-roadmap.tsv`: question 3.
- `t4-driver-plan.tsv`: question 4.
- `SHA256SUMS`.
