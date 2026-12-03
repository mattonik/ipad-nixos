# Request 97 result: the full 1536 x 2048 panel needs about 15 size words, 4 region-header pages, a 32 KiB TPC and a target outside the 8 MiB region. No field overflows, and the PM pool is far less full than the "pages" counters suggested

Offline only. Nothing touched the hardware, nothing was downloaded, and no fetched code was run.

## Sources

- **This request:**
  - `fx1-check.txt` (64/128/160/256) and `bg1-check.txt` (256/384/512), with the g1pb, g1pd, g1rg, g1mt and g2r lines of every shot;
  - module h120 `j81-gpu.c`: the layout defines, the PT0B/PC mapping in `f3_load`, `f3_g1pm`, `f3_g1ta`, `f3_g2fr`, `f3_g1pb`;
  - `j81_f3a_build.py`, `j81_gfx_resize.py`, `j81_batch_big.sh`.
- **Earlier results:**
  - request 91 (`2026-12-02-j81-f3a-render-scene-1-result`: t2, t3);
  - request 96 (`2026-12-03-j81-terminate0-1-result`);
  - `2026-12-03-j81-viewport-ta-hang-1-result` t1 (the viewport word order);
  - request 86 (`2026-12-02-j81-f3a-fb-access-1-result`);
  - the research log, batches FB3–FB5 and PD3;
  - `research/j81-f3a-3dpm-1/t3-3d-loader-map.tsv` (3D record word → register);
  - `research/j81-f3a-graphics-path-1/t8-firmware-ops.tsv` (TA block → 0xc78/0xc88/0xc98/0xc18/0xc08/0xc10/0xc20/0xc28).
- **Orchard Linux `9d08503bd9`, `pvr_apple_s8003.c`** (the same in the newer driver-p1 tree):
  - `s8003_rt_derive`, `s8003_fill_ta`/`s8003_fill_3d`, `s8003_prepare_job` (the A9 pool rule);
  - `t7000_pm_build`, `t7000_rgn_ring`, `t7000_fill_ta`/`t7000_fill_3d`;
  - the A8 PM comments (`T7000_PM_*`, `a8_pm_blocks`).
- **Orchard docs:**
  - `MEMORY.md`: the A8 PBE words, "whole 32-row tiles" for linear colour, the region and TPC sizes;
  - `a10/RENDER.md`: the register masks, ISP_RGN size dependence, the 544x512 hang and the `00bc003f` screen capture, the npot ISP_CTL bit 16.
- **OrchardLinux/mesa `7df85604e5`:**
  - read on GitHub: `csbgen/rogue/ppp.xml`, `cr.xml`, `pbestate.xml`;
  - local copy (request 75's context): `vulkan/pvr_arch_job_render.c` (`pvr_rt_a8_rgn_ring_init`, `pvr_rt_get_mlist_size`) and `g5p/g5p_pbe.h`.
- **Computed here:** `work101/gen.py` (the builder's own float formulas, Orchard's integer rules) and a tile-coverage model checked against the dumps.

## Tags

- **code:** our module, builder or tool, or Orchard/Mesa source;
- **fwdis:** our 19H394 firmware or kext decodes (earlier results);
- **orchard:** Orchard's documents;
- **capture:** our hardware runs (fx1, bg1, FB3–FB5, PD3);
- **inferred:** reasoning, not tested.

## Short answers

### 1. The grid beyond 512 (t1-grid-by-size.tsv)

**The rule** is Orchard's `s8003_rt_derive`, which Orchard's A8 path (`t7000_fill_ta`/`t7000_fill_3d`) uses unchanged (code). Its inputs are W, H and samples = 1:
- tx = ⌈W/32⌉, ty = ⌈H/32⌉;
- **tiles per macrotile** mx = round_up(⌈tx/4⌉, 4), my likewise;
- **the macrotile count is always 4 × 4 = 16.** The padded grid is px × py = 4mx × 4my tiles.

| Word | Formula | 1536 × 2048 |
|---|---|---|
| 0xf18 ISP_MTILE_SIZE (W+0x3a0, W+0x34) | mx << 16 \| my | `0x000c0010` |
| 0xf28 ISP_RGN (3D W+0xa8) | mx·my·5/4 | `0xf0` |
| 3D W+0x38 (region bytes per macrotile) | mx·my·5 | 960 |
| TA W+0x3ac → 0xc98 PPP_SCREEN | (H−1) << 16 \| (W−1) | `0x07ff05ff` |
| TA W+0x3b0 → 0xc18 TE_SCREEN | (ty−1) << 12 \| (tx−1) | `0x0003f02f` |
| TA W+0x3b4 → 0xc08 TE_MTILE1 | mx << 18 \| 2mx << 9 \| 3mx | `0x00303024` |
| TA W+0x3b8 → 0xc10 TE_MTILE2 | the same for my | `0x00404030` |
| TA W+0x3bc → 0xc20 | mx·my | `0xc0` |
| Region header array | 5·px·py B | 15360 B (4 pages) |
| TPC (TA W+0x44c) | 8·next_pow2(max(px, py))² | 32768 B |

The TA word → register mapping is fwdis (the TA block order); the formulas are code.

- **The ISP_RGN value is the one Orchard's A10 needed.** Above 16 tiles a side, a fixed 0x14 hung every render on the A10 (orchard, tested there).
- **The terminate word at 1536 × 2048 is `0x00bc003f`, Apple's own iPadOS capture** (orchard).
- **The ladder sizes** (all values in t1):

| Size | 0xf18 | ISP_RGN | Region headers | TPC |
|---|---|---|---|---|
| 544 × 512 | `0x00080004` | `0x28` | 2560 B | 8 KiB |
| 768 × 768 | `0x00080008` | `0x50` | 5120 B | 8 KiB |
| 1024 × 1024 | `0x00080008` | `0x50` | 5120 B | 8 KiB |
| 512 × 1024 | `0x00040008` | `0x28` | 2560 B | 8 KiB |

- **The macrotile array, MList and VHEAP do not grow with the screen:**
  - the array is always 16 entries × 8 B (0x80). The dumps show the same 16 entries at 64..512, with region offsets stepping 0x50 = 16 × 5 B. Above 512 the step must become 5·mx·my (capture, inferred);
  - the MList follows the pool size, not the target (Mesa `pvr_rt_get_mlist_size`, code). Our 0x10000 is ample;
  - the VHEAP is fixed.

**Correction: the "pool pages 0x3f / 0x66 / 0x99" are not pages.** g1pb's fourth word counts **non-zero words** in the first 64 KiB of the pool (`f3_g1pb`, code).
- **The words fit one rule:** 18 + 3·N exactly at every size, where N is the number of non-empty tiles counted from the region flags. N is 4, 6, 8, 15, 28 and 45 for 64..512, giving 30, 36, 42, 63, 102 and 153 words (capture).
- **Each non-empty tile costs one 128-byte control-stream block**, holding `2c070000 00000009 c0000000`. 32 blocks fit in a page. At 512 the 45 blocks fill page 0xc (32) and spill into page 0xb (13) (capture).
- **The frames actually used are the same 33 at every size 64..512**, as the PM's own page tables in the pool show (capture). They are pool frames 0x00–0x1f and 0x3f:
  - 9 table pages;
  - 4 ALIST (0x02–0x05);
  - 4 TE (0x09–0x0c, which hold the control streams);
  - 16 VCE.
- **So the 2-slice pool (64 frames) was already enough at 512.** Bit 28 was not needed for this scene (inferred).

**The pool model** (inferred): frames ≈ 33 + max(0, ⌈N/32⌉ − 4), with one primitive block per tile.
- **The g5i triangle scaled to the panel:** legs W/2 and H/2, N ≈ 417, so about **43 frames**. Two slices hold it.
- **Every tile non-empty** (a full-screen quad, N = 3072): about **125 frames**. Four slices (128) hold it with 3 to spare; **offer 8 slices (256 frames)** for the panel.
- **The first scene that needs a TE page beyond the 4 pre-allocated ones is 1024 × 1024** (N = 153). That is the first test of the PM's on-demand page allocation.
- **More draws per tile, more vertices** (VCE) and depth all add frames on top of this.

### 2. Non-square (t2-per-axis-words.tsv)

**The words that take W and H separately** (code):
- rt_w/rt_h and the target word count;
- TA W+0x3ac (PPP_SCREEN), W+0x3b0 (TE_SCREEN), W+0x3b4/W+0x3b8 (TE_MTILE1/2: x from mx, y from my);
- 0xf18 (mx in the high half, my in the low half);
- the 3D scale pairs W+0x3c/0x40, W+0x44/0x48, W+0x4c/0x50 (W+0x3d0..0x3e4 copy the x halves). The builder already computes these per axis;
- PBE W+0x158 (linestride from the buffer's row pitch) and W+0x160 (maxclip y low, x high);
- TERMINATE0 (+0x804: right = tx−1, bottom = ty−1);
- REGION_CLIP0/1 (+0x174 right = tx−1, +0x178 bottom = ty−1);
- the viewport: +0x17c/+0x180 = W/2, +0x184/+0x188 = H/2.

**The words that depend only on mx·my:** 0xc20, ISP_RGN, W+0x38 and the region/TPC sizes. The TPC uses the larger side.

**Nothing overflows at 48 × 64 tiles** (code; field widths from ppp.xml, cr.xml and pbestate.xml):
- the 9-bit tile fields (TERMINATE0, REGION_CLIP, TE_SCREEN, TE_MTILE x1..x3/y1..y3) hold 47, 63, 36 and 48 against a limit of 511;
- ISP_MTILE_SIZE has 10-bit fields;
- PPP_SCREEN has 15-bit fields (2047);
- the PBE maxclip fields are 14-bit (2047) and the linestride is 16-bit (767);
- 0xc20 is 19-bit (192);
- ISP_RGN is 24-bit (0xf0);
- 0xfd8 = 4 is not size-dependent. The kext's formula has no size input (fwdis), and 4 held at every size 32..512 (capture);
- the scale words are f32 (16·W = 24576.0, 16·H = 32768.0).

**What the resize tool must change** (code):
1. Take W and H, and drop the 512 assert.
2. Write W+0x3ac and W+0x3b0 per axis.
3. **New:** W+0x3b4/0x3b8/0x3bc (TE_MTILE1/2, mx·my).
4. **New:** the td_block32 word 0 (0xf18; the module copies it to W+0x34) and the td_block64 word 10 (W+0xa8 = ISP_RGN).
5. TERMINATE0, REGION_CLIP and the viewport per axis.
6. Pass the region bytes, TPC bytes, header bytes and target bytes to the module in new GFX-header fields.

**Module changes** (code):
- the module hard-codes W+0x38 = 80, W+0x44c = 0x800 and the TPC base 0x230000;
- it sizes the target sentinel and g2r from flag bits.

**ISP_CTL bit 16:** Apple's A10 npot capture adds it only when a side is not a multiple of 32. Every ladder size here is a multiple of 32 (orchard, inferred).

### 3. Memory (t3-memory-layout.tsv)

**Today** (DMA region offset → GPU VA, code):

| Object | DMA offset | GPU VA | Notes |
|---|---|---|---|
| Pool slices 0–1 | 0x400000 | not mapped | slices 2–3 at 0x500000 |
| Region headers | 0x440000 | 0x210000 | one page; 64 KiB backing |
| TPC | 0x450000 | 0x230000 | one page |
| VDM | 0x451000 | 0x231000 | right after the TPC |
| Target | 0x600000..0x6fffff | 0x240000..0x33ffff | PT0B[0x40..0x13f] |

- **PT0B ends at 0x3fffff, and 0x380000/0x390000 hold scratch.** So no target above 1 MiB can stay there.
- **544 × 512 (1114112 B) already does not fit.** **544 × 480 (1044480 B) does**, and it has the same macrotile jump (mx 8). That makes it the cheap first test.

**Proposed for 1536 × 2048** (code, inferred):
- **Region headers:** 4 pages at 0x440000 → VA 0x210000..0x213fff, a plain mapping (the h103 ring's 4 KiB slices are too small). Zero them before each TA.
- **TPC:** 32 KiB at 0x708000 (or 0x468000, after the six framebuffer PT pages), VA 0x220000..0x227fff. Set TA W+0x30 and W+0x444 = 0x220000, W+0x44c = 0x8000.
  - The first 2 KiB of the TPC stayed zero at every size 64..512 (tpc nz 0, capture). So the 8 KiB TPC overlapping the VDM page is probably harmless at 544, but do not rely on it.
- **VDM, programs page, PM aux:** unchanged.
- **PM pool:** slices 4–7 at 0x600000 once the target has left the region (8 slices, 256 frames).
- **Target:**
  - 12 MiB outside the region: one `dma_alloc_coherent`, or 3 × 4 MiB / 12 × 1 MiB chunks if CMA refuses. The GPU MMU gives contiguity, so the pages need not be physically contiguous;
  - map it at **GPU VA 0x4000_0000 through the h109 PC[1] tables** (F3_FBPD 0x460000, six PTs at 0x461000..0x466fff), with a flag choosing the backing: our buffer or the framebuffer. The blob words are then identical for host and direct rendering;
  - the EOT block address word follows the target VA (0x40000000).

**The PBE words for stride 6144** (code: pbestate.xml, Mesa's A8 packer):
- **REG_WORD0 (W+0x158):** `0x02000bfc60a00000` for the display's B, G, R, X byte order (swizzle 0o3012), or `0x02000bfc68800000` with the `--rgb` clear-colour swap. Fields: linestride 767 at bits 34–49 (2-pixel units, "0 == 2"), memlayout 0, tilerelative bit 57.
- **REG_WORD1 (W+0x160):** `0x000005ff000007ff`.
- **For a sub-rectangle of the 1536-wide buffer:**
  - the linestride must be the buffer's (767), not (w − 1) >> 1. The builder's `J81_RT_LINEAR` uses rt_w, so it needs a separate stride input;
  - the EOT address is base + y0·6144 + 4·x0.

**Alignment** (code, orchard, inferred):
- the architecture only asks for 4-byte addresses (pbestate STATE_WORD "FB address in 32-bit units") and an even pixel stride;
- linear colour needs whole 32-row tiles (Orchard A8), and 2048 rows is 64 tiles;
- a page-aligned base with stride 6144 (= 3 × 2048 B, a multiple of the 128-B tile row) meets any plausible stronger rule;
- keep x0 and y0 multiples of 32.

**Rendering straight into the display framebuffer: not as things stand** (capture). The GPU reads the iBoot carve-out (FB3/FB4) but its writes never land, with no fault (FB5). Also, /dev/fb0 is simpledrm's fbdev shadow: CPU writes to the physical buffer are overdrawn by the console (PD3).

**So: render into the 12 MiB host buffer, then copy 6144-byte rows through /dev/fb0** (gpu_show path). Request 86 estimated about 12–40 ms for a full frame from non-cacheable memory, or 3–6 ms from a cacheable buffer with dma_sync (estimates, not measured).

**What direct rendering would need**, either of these, each outside today's rules without Martin's go:
- moving the display pipe's scanout to a GPU-writable buffer (disp0/ADBE + dart-disp0, Orchard's A8 display path);
- lifting whatever memory-side block guards the carve-out. Pongo TZ/MCC registers are not recommended (request 86 W3).

**A possible half-way step** (inferred): map simpledrm's fbdev shadow pages (ordinary RAM, which the GPU can write: FB5 wrote a normal kernel page) instead of the carve-out. The GPU writes do not trigger fbdev's damage tracking, so a CPU touch or flush would still be needed. Untested.

### 4. Risks and a ranked ladder (t4-ranked-ladder.tsv)

**The ladder, cheapest decisive first:**
- **0.** A tool regression on the desk: v2 must reproduce today's 512 blob byte for byte.
- **1.** 512 × 512 on a module that reads TPC bytes, region bytes and target size from the blob, with the TPC moved: the plumbing.
- **2.** 512 × 256 and 256 × 512: per-axis words inside the 4 × 4 grid.
- **3.** 544 × 480: the macrotile jump in the 1 MiB window, with an ISP_RGN = 0x14 control expected to stall.
- **4.** Every 1536 × 2048 grid word, writing only a 512 × 512 clip window into today's 1 MiB target. This tests the firmware and the hardware at 48 × 64 tiles before any big memory work. The risk is that the PBE does not drop clipped tiles; that shows as a fault above VA 0x33ffff.
- **5.** 512 × 1024, then 1024 × 1024 in a host target at VA 0x4000_0000. 1024 × 1024 is the first dynamic TE page.
- **6.** The full panel plus the CPU copy.
- **7.** A full-coverage quad with 4 vs 8 slices.
- **8.** Direct framebuffer, for information only.

**What each failure means:**
- **g2fr-ta-not-done:**
  - a TA-side word, i.e. TE/PPP screen, TE_MTILE, 0xc20, terminate or clip, or a VDM-page corruption like request 96's;
  - or PM out of memory: RGX 0x130 bit 7. Dump PM list +0x40..+0x5f (DMA 0x14c040), Orchard's A8 feedback words (high-water, margin, request).
- **A frozen firmware context:**
  - a fault on an unmapped region-header, TPC or target address: read the fault banks 0x12b0..0x12d0;
  - or the firmware waiting on PM pages, since our side has no grow and no partial render.
- **3D not finishing:** ISP_RGN, 0xf18 or W+0x38 inconsistent with the TA's grid (the A10's exact failure), or a target mapping too small.
- **A wrong image:**
  - rows wrapped: linestride;
  - only the top-left 16 × 16 tiles drawn: grid words not delivered;
  - blocks missing at macrotile boundaries: TE_MTILE vs 0xf18;
  - stretched: viewport or scale words;
  - colours swapped: swizzle.

**Slice counts** (inferred):
- **The g5i triangle needs no new slice count at any ladder size:** 33–43 frames ≤ 64.
- **A full-coverage scene needs ≥ 2 slices up to 1024 × 1024** (61 frames), **4 at the panel** (125 frames, borderline) and **8 recommended**.
- Orchard's A9 rule ⌈(50 + tiles)/32⌉ (98 blocks at the panel) is a heavy-scene sizing, not what one triangle needs.

## Not verified / unknown

- **Every size above 512 on the A8X.** The formulas are Orchard's, tested on the A10 up to 1536 × 2048 and on the A8 at 640 × 1136 (MEMORY.md). None has run on J81.
- **Whether the PM rewrites the macrotile array's region stride by itself above 512, and from which register** (0xc20 and ISP_RGN are the candidates).
- **The PM frame model.** It fits six sizes of one triangle; more primitive blocks per tile, the VCE growth with vertex count and the dynamic TE page path (needed from N > 128) are untested.
- **The meaning of the 16-bit masks at pool +0x5000** (`0x33`, `0x777`, `0xeee0`): unknown.
- **Whether the TE ever writes the TPC in memory** (context store or partial render): unknown. It stayed zero at 64..512.
- **Whether the PBE drops tiles outside maxclip** (rank 4): unknown.
- **The registers behind the 3D scale words on the A8X** (not in the 3D loader map; line rasterisation on the A10).
- **Whether `dma_alloc_coherent` of 12 MiB succeeds on the J81 kernel** (CMA size unknown), and whether 0x700000..0x7fffff and 0x467000..0x47ffff are free in every module configuration.
- **The cause of the framebuffer write block**, and copy timings (estimates only).

## Files

- `RESULT.md`
- `t1-grid-by-size.tsv`: 8 sizes × every size word, sizes, PM frames and slices.
- `t2-per-axis-words.tsv`: every W/H word, its offset, formula, panel value, field width and overflow check.
- `t3-memory-layout.tsv`: current and proposed DMA offsets and GPU VAs.
- `t4-ranked-ladder.tsv`: ranks 0–8 with the failure meaning per mode.
