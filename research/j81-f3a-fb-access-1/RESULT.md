# Request 86 result: the GPU reads zeros from the display framebuffer and its writes there vanish

Offline only. Nothing touched the hardware, nothing was downloaded, and no fetched code was run.

**Sources:**
- This request's context:
  - module h110 (`f3_load` fb mapping, `f3fb`, `f3fbr`, `f3fbi`, `f3fbw`, `f3fbc`, `status_show`);
  - `fb_breadcrumb.h` and `pongo-t7001.patch`;
  - the research log with batches FB/FB2 and the FB/FB2 check files;
  - our request 82 result.
- Orchard's `DISPLAY.md`, `a10/MESA.md` and `a10/RENDER.md`.
- Public sources, read on GitHub (read-only):
  - **checkra1n/PongoOS `src/drivers/tz/tz.c`:** the TZ0/TZ1 registers at gIOBase + 0x480 on non-0x8960 SoCs, with base = (raw << 12) + 0x8_0000_0000 and lock words;
  - **AsahiLinux/m1n1 `src/mcc.c`:** MCC TZ carve-out registers for M1 and later only. It has no pre-M1 code and no per-master access list.

**Tags:**
- **code:** our module, our Pongo patch, or public source;
- **capture:** our hardware runs;
- **orchard:** Orchard's documents;
- **inferred:** reasoning, not tested.

## Short answers

### 1. Is the iBoot framebuffer GPU-accessible on the A8X?

**Probably not:** the evidence points to a memory-side block, but it is not proven.

**What we saw** (capture):
- The VA translated: no MMU fault, and an unmapped VA does fault (run 100).
- The job completed.
- Reads returned zero and writes vanished.

That signature fits a carve-out closed to GPU masters at the memory controller or fabric (t1 H1). It also fits an address no slave answers (H2). It does not fit a mapping or translation error.

**Why the framebuffer is special** (code):
- It is an iBoot carve-out: Pongo reserves it no-map from `Video.v_baseAddr`.
- It sits at 0x8_7d0de000. That is about 35 MiB below the 2 GiB top of RAM and outside the RAM iBoot gives the kernel.
- It is not a CPU TZ region, because the CPU writes it.

**How iPadOS draws on screen** (inferred): the GPU renders into IOSurfaces in ordinary DRAM. The GPU reaches them through its page tables, and the display reaches them through the display DART (IOMobileFramebuffer / AppleH7DisplayPipe). Nothing suggests iPadOS's GPU ever writes iBoot's boot framebuffer.

**No public source describes per-master carve-outs before the M1.** m1n1's `mcc.c` covers M1 and later, has TZ start/end/enable registers only, and lists no agents (code).

### 2. Is the node's reg the buffer the display scans?

**Yes.**
- `reg` is iBoot's `boot_args` `Video.v_baseAddr` × `v_height · v_rowBytes`, via the Pongo hand-off (code).
- CPU writes to exactly this range appear on the panel: the f3draw tile, the breadcrumbs, and the host's /dev/fb0 frames (capture).
- So the display reads this physical range, either directly or through an identity DART mapping (Orchard: the A8 display is in DART bypass until adbe takes over).

**f3draw works because the CPU path is the right one.** Only the GPU's accesses to this range fail.

### 3. Could it be CPU/GPU coherency?

**Very unlikely** (code, capture, inferred). Our own region behaves identically in every respect that matters, and it works in both directions:
- **Memory type:** `dma_alloc_coherent` for a non-coherent device on arm64 is Normal non-cacheable, the same as `ioremap_wc`.
- **PTE flags:** the same 0x9.
- **Barriers:** the same `writel` + `wmb` (DSB ST) before the doorbell.
- **Flushes:** the same SLC flushes after the job (finish op `0x3818 = 8`; f3j2r `0x3818 = 1`).

A single stale buffer cannot explain zeros in both directions plus nothing on the panel.

**The exact sequence:**
- **For non-cacheable memory:** DSB after the stores, then the doorbell, and nothing more. On the GPU side, the SLC flush before the CPU reads.
- **For a future cacheable buffer:** `dma_sync_for_device` before the job and `dma_sync_for_cpu` after it (t2).

**One gap in FB2:** the CPU readback of its own pattern was never done (t3 rank 1).

### 4. Ranked tests (t3)

All of these are reads, except the CPU's own pattern writes.

| Rank | Test | What it decides |
|---|---|---|
| 0 | Our region's physical address, from the `f3=<dma>` status field already in the FB2 log | H2 |
| 0b | `/proc/iomem`, the reserved-memory names, and Pongo's `tz` command | whether a carve-out covers the framebuffer |
| 1 | The CPU reads back its own pattern (one line in f3fbw) | whether the CPU write lands |
| 2 | Blob flag 0x40000: PD1[64] → PT at region 0x467000 → our page 0x470000 at GPU VA 0x4800_0000, read by the GPU | whether the mapping mechanism works |
| 3 | An invalid PTE at 0x4800_1000 must fault | whether translation through PC[1] is live |
| 4 | GPU read of the kernel `_text` page and of a vmalloc page, compared with the CPU's view | whether the GPU reaches normal RAM outside our allocation |
| 5 | GPU read of another iBoot carve-out with known content (BootArgs or DeviceTree) | whether all iBoot carve-outs are closed, or only the display |
| 6 | Patterns at rows 0, 1024 and 2047 | the whole range, or a sub-range |
| 7 | PTE flags 0x1 | whether the SLC-bypass flag matters |
| 8 | Read TZ registers at 0x2_0000_0480 from Linux | only if Pongo's `tz` is unavailable |

### 5. The way around (t4)

**Now: W1.** The GPU renders into memory we own, and the CPU copies the damage rectangles to the framebuffer in a separate step (the run 6 rule). This is what simpledrm already does.

| Copy | From a cacheable source | From non-cacheable `dma_alloc_coherent` memory |
|---|---|---|
| Full 12 MiB frame | about 3–6 ms | about 12–40 ms |
| A 256×256 rectangle | about 0.1 ms | — |

So use a cacheable target with `dma_sync` (inferred; measure it with a timed step).

**Orchard on the A10 does the same** (orchard):
- `show-target` wrote to /dev/fb0;
- later, GBM scanout buffers are simpledrm dumb buffers imported into the GPU and then copied by simpledrm, at 89–98 fps.

**Later (W2):** scan out a GPU buffer directly through disp0/ADBE (`apple,t7000-display-pipe`, Orchard's series) and dart-disp0. That is what Orchard does on the A8 (N102, N61). On J81 it needs:
- the eDP board nodes;
- the DART self-check with a contiguous 12 MiB buffer;
- Martin's approval, because our rules keep disp0, its DART and the disp0/dp domains untouched.

**Not recommended (W3):** changing TZ or MCC registers in Pongo to lift the carve-out. If one does cover the framebuffer, the locks and side effects are unknown.

## Not verified / unknown

- **Our DMA region's physical address in FB2:** it is in the log, but not in this context.
- **Whether a TZ0/TZ1 or other MCC region covers 0x8_7d0de000:** Pongo `tz` was never run on J81.
- **Whether A8X memory controllers filter by master at all.** Apple documents nothing, and m1n1 has no pre-M1 data.
- **Whether the CPU read back its own pattern in FB2:** it was not measured.
- **How iPadOS treats the boot framebuffer after IOMobileFramebuffer starts:** inferred, not decoded.
- **All copy timings:** estimates, not measured.
- **The ADBE register offsets needed to retarget the scanout:** they are in Orchard's adbe source, which was not read here.

## Files

- `RESULT.md`
- `t1-access-hypotheses.tsv`
- `t2-visibility-and-barriers.tsv`
- `t3-ranked-tests.tsv`
- `t4-workaround-designs.tsv`

## Reviewer note (2026-12-02)

The `f3=` status field this result points to is not in the two check files that came with the request (`2026-12-02-j81-batchFB-check.txt`, `-FB2-check.txt`). Read it from the raw FB2 run log, or add our region's physical base (`f3.dma`) to the next check output.
