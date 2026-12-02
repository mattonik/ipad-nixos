# Request 82 result: module h108, the framebuffer in the GPU's page tables

Offline only. Nothing touched the hardware, nothing was downloaded, and no fetched code was run.

## Sources

- **This request's context:**
  - `source/j81-gpu.c`: `f3_alloc`, `f3_load`, `f3_job`, `f3_j2r`, `f3_dc_slot`, the blob flag uses;
  - `source/fb_breadcrumb.h`;
  - `source/j81_blit_library.py` and `source/j81_kernel_library.py`: `binding()`, `stream()`, `build()`, `mov_imm`, `mov_cs`;
  - `notes/`: the research log, the batch BL check, and the request 79 result.
- **Our repository's Pongo hand-off patch** (`boot/pongo-t7001.patch`, `boot/test_t7001_reserved_memory.py`): how the framebuffer node and its reservation are built.
- **Orchard:** `DISPLAY.md`, `a10/RENDER.md` and `a10/MESA.md` (the simpledrm geometry on an A10 iPad).
- **Our firmware decode** (`cm.dis`, `s0.dis`): addresses and register numbers only.
- **The upstream register header:** `BIF_CTRL_INVAL` `0x12a0`, bits 0 PT, 1 PD, 2 PC, 3 TLB1.

## Tags

- **code**: our source or the Pongo patch.
- **capture**: our hardware runs.
- **fwdis**: our firmware decode.
- **orchard**: Orchard's documents.
- **inferred**: reasoning, not tested.

## Short answers

### 1. Framebuffer facts (t1)

- **The module can only learn the base address, stride and alignment at run time.** No copy of the booted DT is in our records.
- **How it is described:**
  - the node is `simple-framebuffer`;
  - `reg` = iBoot's `Video.v_baseAddr` and `v_height * v_rowBytes` (code, Pongo patch);
  - it is one contiguous range in DRAM, which starts at `0x8_0000_0000`;
  - Pongo reserves it as no-map. For the m1n1 hand-off the reservation is **unknown**: read `/sys/firmware/devicetree/base/reserved-memory` once.
- **Geometry:**
  - 1536 × 2048, portrait (capture);
  - stride unknown: 6144 if unpadded, which would make the size 12 MiB (inferred);
  - format `x8r8g8b8` as the node reports it (fb_breadcrumb.h, code), so the colour word is `0xAARRGGBB`.
- **How the module reads it:** fb_crumb_init already parses the node. Keep `res.start` and `resource_size()` in `fb_crumb_dev` (3 lines), and use the `stride`/`width`/`height` it already stores.
- **The GPU can map it** (code):
  - `f3_alloc`'s check that dma == phys means no IOMMU sits between the GPU and RAM, so CPU physical addresses go straight into PTEs;
  - J81 DRAM lies below 2³⁶, so the base fits the PTE page field (bits 12–39).
- **Unknown:** whether a SoC protection region covers iBoot's display memory for GPU masters. A fault would show in TEXAS `0x1430`/`0x1438`.

### 2. Page tables at GPU VA `0x4000_0000` (t2)

- **PC index 1 is free.** f3_load writes only PC 0, 3, 4, 12, 32 and `0x387`, and the f3 region is free from `0x458000`.
- **The entries:**
  - **PC[1]**, at region `0x108004`: `((dma + 0x460000) >> 12) << 4 | 1`;
  - **PD1[i]**, at `0x460000 + 8i`: `(dma + 0x461000 + 0x1000·i) | 1`;
  - **PTE j:** `(fbpage + 0x1000·j) | 0x9`.
- **Size:** 12 MiB at 4 KiB pages is 3072 PTEs, which is 6 PT pages (7 if the base is not page aligned) plus 1 PD page. Reserve `0x461000`–`0x468fff` and refuse a framebuffer larger than 16 MiB.
- **Flag word: `0x9`** (valid + SLC bypass, bit 3). This is our `wfl` for every job page and Orchard's `T7000_VM_FLAGS`. No bit 62, no read-only bit.
- **Page size:** keep 4 KiB. Larger pages use a PDE field nobody has exercised on the A8 (inferred).
- **After the job** (fwdis, code):
  - the finish op already flushes the SLC (`0x3818 = 8`);
  - f3j2r adds a full flush.
- **No CPU cache maintenance is needed** (code):
  - the CPU mapping is `ioremap_wc`;
  - the no-map carve-out leaves no cacheable alias.
- **Pixel address:** `0x4000_0000 + off + y·stride + 4x`.
- **Enable it with a new blob flag, bit 14 (`0x4000`).** Bits 0–13 are already taken.

### 3. Before boot or at run time

- **Build it in `f3_load`.** That step runs before the ConfigRAM replay starts META, so the GPU MMU has never walked or cached those tables. After `f3rearm` the domain powers off and `f3load` rebuilds it. This is the simple, safe path.
- **Only one page catalogue exists:**
  - BIF_CAT_BASE0 (`0x1200`/`0x1204`) is patched into the ConfigRAM list as F3_PC's physical address;
  - MMU_ROOT (heap `0x31000`, 8 × u64) slot 1 gets the same F3_PC from `f3dcS` (DeviceSetGARTPhysical, slot 1); slot 0 too with policy word 2 (code).
  - So one PC[1] entry serves every context.
- **The firmware can invalidate MMU caches** (fwdis):
  - the core-memory routine at `0x80008c34` flushes the SLC (`0x3818 = 0x10`), writes `BIF_CTRL_INVAL` `0x12a0` = `0xc`/`0xa`/`0x9`/`0x8` (PC, PD, PT or TLB, each with TLB1, chosen by an argument), polls it, then writes RGX `0x1348` = 1 and polls bit 0;
  - seg0 `0x10019d1c` (the all-DM flush) does `0x12a0 = 0xc` and `0x1348 = 1`.
- **Unknown:** which host command reaches `0x80008c34`. It has no direct caller in our disassembly.
- **So do not edit the tables at run time.** Do not write `0x12a0` from the host while the firmware runs (untested).

### 4. Patch points (t3)

**The least invasive variant:** `blfillcs`, which is `blfill` with the stride and colour taken from the common store.
- `mov_cs(2, 3)` reads the stride and `mov_cs(3, 2)` reads the colour, instead of the two `mov_imm` immediates.
- It uses the two-buffer binding (prologue `0x0191`) that `blcopy2x64k2` proved.

**Per call, patch only the blob copies:**

| Blob offset | Value |
|---|---|
| `0x101240` | dst u64 |
| `0x101248` | colour |
| `0x10124c` | stride |
| `0x101280` | `N\|N<<16`: active lanes, at most the built lane count n |
| `0x100868` | stream word 10, KERNEL3 = rows − 1 |

- **Patch the blob, then call `f3_job`.** f3_job copies the blob into the job pages and kicks in the same call, so patching the job pages is either too late or overwritten.
- **Leave alone:** record W, the microsequence, KERNEL8 and the pixel step, which are fixed per image.
- **Do not patch `mov_imm` immediates.** Their bits are scattered across four words.
- **Rows cannot come from the argument table:** the grid size is KERNEL3.
- **For more than one call per shot:** f3_job needs a `hdr = F3_HDR` mode without its k ≤ 4 limit (about 6 lines).

### 5. Safety and ordering

**What can go wrong on the display:**
- The only new writes are GPU stores of pixels. Registers, the display DART and disp0/dp are never touched (code, request 40 rule).
- The mapping covers exactly the framebuffer's pages, so a bad rectangle faults instead of corrupting RAM (inferred).
- f3fb must still check x0 + N·k ≤ width and y0 + rows ≤ height.

**Ordering rules:**
- **Do not touch the framebuffer from the CPU inside `f3fb`.** f3_job rings Fender (`+0x14 = 7`, MTS `0x12`), and run 6 hung when framebuffer writes shared a call with a Fender request. So no crumbs and no CPU reads there.
- **Read back in a separate step:** `f3fbr` (CPU reads through `ioremap_wc`) runs after `f3j1p` and `f3j2r`.
- **Stop tablet-dashboard and park the console** (clear the screen, hide the cursor) before the shot. Otherwise simpledrm or fbcon repaints over the pixels.
- **Guards:**
  - fbmap built and its walk verified;
  - format `x8r8g8b8` or `a8r8g8b8`;
  - the previous stamp done, GPC state 1;
  - a row limit until the store budget is measured.

**Risk:** a GPU fault on display memory stalls the job, and the watchdog resets the iPad (DFU-recoverable).

### 6. Ranked h108 plan (t4)

About 120 lines in all:

| Rank | Step | Module lines |
|---|---|---|
| 1 | `blfillcs` on the output page | 0 |
| 2 | The mapping in `f3_load` behind flag `0x4000`, plus the walk bit | about 38, with fb_breadcrumb.h |
| 3 | `f3fbr` | about 20 |
| 4 | `f3fb` | about 50 |
| 7 | The f3_job multi-call mode | about 6 |

**First test on the panel:** a 256×256 square at (64, 64).
- Arguments: dst = `0x4000_0000 + off + 64·stride + 256`, colour `0xff3366cc`, rows 255 (KERNEL3), count `256|256<<16`.
- Recipe: flags `0x9 | 0x4000`, pad 50.
- Check with f3fbr:
  - the four corners should read `0xff3366cc`;
  - (320, 64) and (64, 320) should be unchanged;
- then take a photo.

**Then measure the store budget:**
- bands of 16, 64 and 256 rows at 256 wide;
- then full-width bands (n 256, k 6) of 64, 256, 1024 and 2048 rows.

## Not verified / unknown

- The framebuffer's base, stride and alignment on our boots: run time only.
- The m1n1-path reservation.
- SoC protection of display memory for GPU masters.
- The host trigger of the firmware's MMU invalidate.
- `mov_cs` u = 2: same encoding as the proven u = 0, 1 and 3, but not run.
- The store budget per job for jobs larger than 1024 stores.

## Files

- `RESULT.md`
- `t1-framebuffer-facts.tsv`
- `t2-page-table-entries.tsv`
- `t3-patch-points.tsv`
- `t4-ranked-steps.tsv`
