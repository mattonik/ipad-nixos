# Request 79 result: a compute-only GPU path for 2D (fill, copy-rect, premultiplied blend) on the A8X

Offline only. Nothing touched the hardware, nothing was downloaded, and no fetched code was run.

## Sources

- **Our module and builder** (`context/source/j81-gpu.c`, `j81_f3a_build.py`): `f3_job`, `f3_load`, `f3_j1p`, `f3_j2r`, `f3_draw`.
- **The research log** (`context/notes/2026-11-28-j81-library-battery.md`): requests 36–63, the library battery, the padding sweep (multi-h), the real kernels (multi-i), the Mandelbrot photo, and batches CW, CW2 and CW3.
- **Earlier results:** request 36 (kernel library, `t1-isa-forms.tsv`, `t2-kernels.tsv`, `t3-launch.tsv`, `t7-limits.tsv`), request 40 (`j81-f3a-real-workload-1`: forms, limits, display note), request 41 (emulator), request 63 (`j81-f3a-fence-1`), and request 64 (`j81-f3a-linuxpath-1`).
- **Orchard:**
  - `context/orchard/SHADERS.md`, `MEMORY.md`, `DISPLAY.md` and `A8X.md`;
  - `a10/COMPUTE.md` (how iPadOS ends a compute pass, the K1 flags, the event-ring hang);
  - the Linux driver at 9d08503bd9 (`t7000_submit_compute`, `T7000_VM_FLAGS`);
  - OrchardLinux/mesa `src/imagination/g5p` and `g9p` (directory listings and the g5p README, read on GitHub).
- **No Apple binary content** is quoted. Register numbers and offsets come from our earlier decodes.

## Tags

- **code**: our module or builder.
- **capture**: our hardware runs.
- **fwdis**: our firmware decode.
- **orchard**: Orchard's documents or source.
- **inferred**: reasoning, not tested.

## Short answer

**Yes: a compute-only 2D path is feasible now with forms that are already proven on J81.**
- **What is missing is plumbing:**
  - a framebuffer mapping in the job's GPU page tables;
  - a step that patches the kernel's constants and row count.
- **The one real risk is the compute cut-off.** Our working recipe (useqwait + pad 50) is a fixed firmware delay, not a wait for the work to finish. A blit large enough to outlast that delay loses its tail rows.
- **Measure the window before trusting full-screen jobs.** Steps 5 and 8 in t4 do this with blit-shaped work.

## 1. What our compute path can do today, and what limits it (t1)

- **Job format** (code):
  - a J2 payload:
    - a CDM stream of at most 0x80 bytes: binding, kernel, Apple's A8 tail (empty USC task, fenced DOUTC task) and terminate, 29 words;
    - a HALT terminate program;
    - a pipeline-heap image of at most 0x1000 bytes at GPU VA `0x3_00000000`: PDS programs, the argument table at `+0x240`, the thread count at `+0x280`, the kernel at `+0x300` and small inputs;
  - a 0x290-byte A9-form record W, built by the module (c1, c2, c3a and c3b in place);
  - a 39-word microsequence, plus pad and useqwait words when the blob flags ask for them.
- **The cut-off:**
  - the finish op stops the compute data master (`0x688 = 4`) once the CDM reports end of issue, so tasks that are still running are dropped silently (fwdis, request 63);
  - padding or the useqwait op stretches the window. useqwait + pad 50 passes spin256prog and spin4096, and pad 300 alone passes both (capture, batches CW2 and CW3);
  - the in-job sampler did not show CLK_STATUS bit 10 during resident work, so the wait is a delay, not a gate (capture);
  - the window in microseconds is **unknown**, because the tick unit is unknown.
- **Grid:**
  - one-dimensional only: there is no A8 form for workgroup ID y or z (orchard);
  - proven on J81: up to 32 groups and 64 lanes per group (48 masked), and 8 or 16 registers;
  - Apple's limit is 512 lanes, or 256 lanes at 16 registers (orchard); lid128 and lid512 were never run.
- **Memory:**
  - 32-bit loads and stores at a 64-bit register pair, built from 32-bit adds plus a carry;
  - loads in loops work once the window is long enough (matmul16 with pad 300, capture);
  - only 32-bit sizes are proven: the two-dword load was never run, and byte loads are unknown.
- **ALU forms proven on J81:**
  - add (register, immediate and common-store operand), move-immediate, left and right literal shifts, multiply (low 32 bits) and `and`;
  - compares, select, min/max, loops and if.
  - **Not proven:** `xor` and `or` (A10 hardware only). Never use subtract.
- **Buffers mapped per job:**
  - one 4 KiB output page at `0x203000`;
  - 2 KiB of inputs inside the heap image;
  - the state buffers.
  - **No framebuffer and no large source buffer are mapped.**
- **Host side** (code):
  - one job at a time, at most 4 per shot (`f3j1` + `f3jn`);
  - completion is found by polling the stamp every 1 ms, for up to 250 ms; the event ring is acknowledged;
  - then a host SLC flush and a readback of 8 words per step;
  - `f3rearm` gives six shots per boot;
  - `f3draw` copies the 32x32 result to the panel with the CPU.
- **Latency:**
  - firmware start to finish is about 640 ticks unpadded (capture);
  - padding costs about 50–65 ticks per op (inferred);
  - host wall-clock per job was never logged (**unknown**).

## 2. Kernel designs: fill, copy-rect and premultiplied blend (t2)

**Common launch** (all J81-proven words):
- one workgroup per row: KERNEL3 = rows − 1;
- N lanes per row, each doing K = width / N pixels at x = i + N·k, so adjacent lanes touch adjacent words;
- the proven three-buffer binding (vadd4x32's PDS words) carries the constants:

  | Dword | Constant |
  |---|---|
  | u0, u1 | dst address of the rect's top-left pixel |
  | u2, u3 | src address, or u2 = fill colour |
  | u4, u5 | dst and src strides in bytes |
  | u6 | thread count N \| N << 16 |

- 4N (the pixel step) and K are baked in as immediates by the builder.
- **Kernel K0:**
  - `0x42106` for 8 registers;
  - `0x44106` for 16 registers, with temps `0x20`.

**Carry-free addressing** (inferred, built only from proven forms):
- map the framebuffer at GPU VA `0x4000_0000`, so the high word is 0;
- the host guarantees base + rows·stride < 2³²;
- every pixel address is then one 32-bit add, with no four-instruction carry build.

**The three kernels:**
- **blfill** (8 registers):
  - setup: row offset = gid·stride (imul), plus lane·4 (shift);
  - then K × {store, add step};
  - **13 + 2K instructions**, which is 25 for 256 lanes × 6 pixels.
- **blcopy** (8 registers):
  - src pair r0:r1, dst pair r4:r5;
  - K × {load, wait, store, two adds};
  - **16 + 5K instructions**;
  - overlapping src and dst (scrolling) is a race across clusters, so copy through a second buffer (inferred).
- **blblend** (16 registers, mask stack at r15 as mandel32 used it):
  - out = s + d·(255 − sa)/255, two channels per word (`0x00ff00ff` lanes);
  - 255 − sa is the top byte of ~s = s·(−1) + (−1): only imul and add, no subtract or xor;
  - rounding: (x + 128 + ((x + 128) >> 8)) >> 8;
  - **about 31 instructions per pixel**, with only proven forms: imul, lsr, shl, `and`, iadd and the loop shape;
  - checked offline (code, this request): the arithmetic equals exact round-to-nearest in 65,536 test cases. Example: `0x80402010` over `0xdead0001` = `0xef962010`.

**Compiler path:**
- **Shortest:** extend our generator `j81_kernel_library.py`, which uses Orchard's encoders transcribed and diffed against `g9p_isa.h`, and check the words with the request 41 emulator `emu.py`.
- **Orchard Mesa compiles A8 compute** through the G9P compiler in its A9 mode, with the `apple_g4p` feature (`g9p_compile.c`, `g5p/README.md`) (orchard).
  - No standalone compiler tool is in the tree, and there are no compute blit, fill or copy helpers.
  - Using it means a local Mesa build: a later option, not done here.

**Builder:**
- no format change for the output-page tests;
- for framebuffer jobs:
  - one image with all three kernels at different USC offsets, which avoids the stale-instruction-cache suspicion of request 41;
  - the argument table and the thread count as templates the module patches;
  - KERNEL3 at stream word 10, patched per call.

## 3. Linux side (t3)

**Ranking of the four options:**
1. **A step on our module** (`f3fb`): smallest, fits our tools, gives the visible demo.
2. **The DRM render node** through Orchard's pvr driver plus the request 64 layout table, with Mesa Vulkan compute: the production route.
   - It needs a real drain fix first.
   - Without 3D it has no GL.
   - simpledrm cannot scan out imported buffers; that needs adbe/eDP, untested on J81.
3. **A kernel-internal helper** (simpledrm damage copy or fbcon): small gains, and a GPU hang freezes the console.
4. **A compositor-side blitter:** the real desktop win, but it depends on 1 or 2.

**Smallest steps to a visible demo:**
1. Payload-only tests on the output page (t4 ranks 1–6).
2. Module h108, about 120 lines:
   - the framebuffer mapping, built in `f3_load` before the firmware boots;
   - `f3fb`, which patches the arguments and KERNEL3 and kicks job 1;
   - `f3fbr`, which reads framebuffer words back.
3. Stop tablet-dashboard and the console's repaint, as for the Mandelbrot photo.
4. Fill a 256×256 square at (64, 64), then full-width row bands.

**GPU VA mappings for the framebuffer:**
- **Physical address source:** the `chosen/framebuffer0` simple-framebuffer node's `reg` and stride. The same node feeds fb_crumb; `fb_breadcrumb.h` is not in the context.
- **Tables:**
  - PC[1] = ((PD >> 12) << 4) \| 1;
  - PD[0..5] = PT \| 1;
  - PT entries = phys \| wfl, where wfl = valid + bit 3 (SLC bypass). These are the flags `j81-gpu.c` uses for every job page and Orchard's `T7000_VM_FLAGS`;
  - no bit 62, which is for the firmware heap only;
  - 12 MiB = 3072 PTEs = 6 PT pages + 1 PD page, from the free f3 region `0x460000`–`0x466fff`.
- **No DART on the GPU side.** The GPU's MMU walks our tables (`f3_alloc` checks dma == phys). Leave the display DART and the disp0/dp domains alone.
- **After the job:**
  - the finish op already flushes the SLC for DM compute (`0x3818 = 8`, poll `0x3820` bit 2, fwdis);
  - `f3j2r` adds the host SLC flush;
  - the CPU's simpledrm mapping is write-combined, so it needs no CPU cache maintenance;
  - a cacheable CPU alias, or a CPU-written source buffer, needs an invalidate or clean (inferred).
- **Map before boot.** A runtime MMU invalidate on 19H394 is **unknown**.

## 4. Performance sanity (order of magnitude, all inferred)

**Assumptions:**
- **GPU:** 8 clusters (Orchard chip info {3,2,0,8}) at up to 550 MHz (our perf table). If each cluster has 32 lanes, as in Series6XT (not in our sources), that is about 110–140 G 32-bit lane-ops/s.
- **Memory:** 128-bit LPDDR3, about 25 GB/s peak (public figure, not in our sources); assume 10–15 GB/s in practice.

**One 1536×2048×4 frame is 12.6 MB.**

| Operation | GPU (estimated) | CPU (estimated) |
|---|---|---|
| Fill | ~1 ms | 3–6 ms into write-combined memory |
| Copy | ~2 ms | 3–7 ms |
| Blend in place in the framebuffer | ~3–4 ms; ALU ~1.5 ms, overlapped | tens of ms: it reads uncached memory |
| Blend in a cached shadow | — | ~5–10 ms per core, plus the copy |

**Verdict:**
- **For damage-sized 2D, the CPU is enough.**
- **The GPU pays off for full-screen blend, scale and colour conversion, and for freeing a core.** That needs two things:
  - a real drain, so a job is not limited to a fixed window;
  - interrupt or low-latency completion: today's 1 ms poll and padding cost about as much as a small blit.
- **The first demo is worth doing now anyway:** it is cheap, and it measures the window on real work.

## 5. Ranked next steps (t4)

1. **blfill4x256** (payload + flags `0x9`, pad 50): constants, imul row offset, carry-free addressing.
2. **blfill1x64k4:** pixels per lane.
3. **blcopy2x256:** load and store, two strides.
4. **blblend1x256:** against the sentinel destination. Expected words come from the builder's reference.
5. **blfillrep** (R = 64, 512, 4096 passes under three recipes): the store budget per job.
6. **blrows1024:** 1024 workgroups.
7. **Module h108:** mapping, `f3fb`, `f3fbr`, then the 256×256 square on the panel.
8. **Row-band ladder** (64 to 2048 rows): the cut-off on real sizes.
9. **The Mandelbrot drawn to the panel by a GPU scale-copy job.**
10. **The A10 iPadOS end-of-pass tail** (type-3 blocks with K1 \| 4) as a real drain. It needs a longer stream (module change); the A8 form of the type-3 block is **unknown**, and Orchard warns that a tail locked the A8 up.
11. **Unlimited same-payload jobs, with ktime per job.**

## Not resolved

- The tick unit, and the cut-off window in microseconds.
- Whether a full-screen job fits the useqwait + pad 50 window (steps 5 and 8 measure it).
- More than 32 groups, and more than 64 lanes per group, on J81.
- Two loads before one wait.
- The 4-buffer binding words: derived from the 1–3 buffer pattern, not run.
- The framebuffer's physical address, alignment and stride on our boots: read them from the DT at run time.
- The CPU mapping type of `fb_crumb_dev` (`fb_breadcrumb.h` is not in the context).
- The A8 form of a type-3 drain block.

## Files

- `RESULT.md`
- `t1-capabilities.tsv`
- `t2-kernel-designs.tsv`
- `t3-plug-in-options.tsv`
- `t4-ranked-steps.tsv`
