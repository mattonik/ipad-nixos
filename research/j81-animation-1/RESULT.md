# Request 106 result: animation on the A8X: move the triangle with the viewport word or a UBO fetch, one context for all frames, and the ~520 ms is the firmware restart after the 10 s autosuspend (inferred)

Offline only. Nothing touched the hardware. The private Apple decodes were not needed.

## Sources

- **This request's context:**
  - the stage C6 and C7 results;
  - the request 104 result;
  - `a8-gpu-drm.c` (BO flags, RPL_BARRIER, submit_batch);
  - `gen_j81_clear_rpl.py` (run here only as a dry check that every t6 "old" value matches the g5i base).
- **Earlier results:**
  - request 103 (t1 page map, t5 variant 2) and request 104 t5 (T3);
  - requests 58, 86 and 102;
  - the stage C3 and C5 notes;
  - the series README (98-101).
- **Our code:**
  - `g5i.gfx`;
  - `j81_kernel_library.py`, the J81-proven compute forms (mov_imm, mov_cs, shift, iadd, add_imm, the U32 load, wait);
  - `j81_gfx_resize.py`, the viewport words.
- **Orchard driver:**
  - the base tree (`pvr_apple.c` runtime PM, prepare_job, poll; `pvr_apple_s8003.c` t7000 chip data);
  - series patches 7, 13 and 14 (amended).
- **Orchard Mesa:**
  - local `7df85604e5` csbgen `pds.xml` (DOUTD fields) and `vdm.xml` (PDS_STATE, VDM_STATE5);
  - `g5p_usc.c`, `g5p_recipes.c`, `pco_g5p_general.c`, `pvr_arch_g5p_upload.c`, read on GitHub (main, 2026-12-04).
- **Orchard Linux `drivers/gpu/drm/adbe/adbe_drv.c`** (main): register defines and the flip/IRQ logic, about the first third of the file.
- **Orchard gpu `a8/n102/DISPLAY.md` and `POWER.md`.**

## Tags

- **code:** our code; Orchard driver, Mesa and adbe source.
- **capture:** our hardware results.
- **orchard:** Orchard's docs and measurements.
- **inferred:** my reading, not tested.

## Short answers

### 1. Per-frame parameters (t1, t6)

There are three cheap paths. Use them in this order.

**A2a, the viewport word (no shader change, proven word).**
- The PPP viewport x offset sits at VDM page `+0x17c` (f32; Mesa order offset/scale/offset/scale at `+0x17c..+0x188`).
- `j81_gfx_resize --cover/--full` already moved the triangle on hardware by changing these words (capture).
- On 32×32, writing f32(16 + N·k) before frame k moves the triangle N px per frame. The frame-1 static check is `41800000` → `41880000`.
- It cannot rotate.

**A2b, a vertex USC fetch from a UBO (recommended for translation and rotation).**
- Add a new BO at `0x1_00204000` holding {x, y, R|u, G|v} for vertex i at +16·i. The CPU computes rotation and translation.
- The vertex USC (`+0x500..+0x600`, END `+0x600`, listing `a2-vertex-usc.txt`) does:
  - r2 = (r0 << 4) + 0x00204000, r3 = 1;
  - four U32 loads, each followed by a wait;
  - z = B = 0.5, w = A = 1;
  - vouts 0–7.
- **Every form is J81-proven:**
  - in compute: shift, mov_imm, iadd, add_imm, load, wait;
  - in the vertex task: the store sibling of the load, and vout slots 0–7.
- A vertex-task load ran without a fault in g5m, but its values were never checked.
- **The same program works on both bases:**
  - variant 2 (A2, 70 rows);
  - T3 (A2T, 81 rows), where u and v come from the UBO.
- **Frame 0 must reproduce the base pixel (15,15) = `0xff807878`.**

**A1c, the fragment DMA at `+0x440`.**
- This is proven per render (colour, texture state), but it reaches only the pixel shader.
- Per-frame colour rewrites at `+0x460` test the cache rule.

**Which re-reads memory every job (code, inferred):**
- **Fragment DMA:** the DOUTD runs at every pixel task.
  - src1 `cmode` (bits 26–27) is 0 = MCU L0/L1 cached. `+0x448` `0x90000004` → `0x94000004` gives BYPASS.
  - src0 `slcmode` bits 60–61 are 0. Whether the A8 has that field is unknown.
  - The runner's BOs are SLC-bypass in the GPU PTE (`DRM_PVR_BO_BYPASS_DEVICE_CACHE`).
- **USC loads:** they have no known cache-mode bit, and whether the cluster L0/L1 are invalidated between kicks is **unknown**. A2b shows it: a frozen or lagging triangle means stale data.
- **Code:** do not patch code words in place. The USC and PDS instruction caches have no invalidate we know of.
- **Textures:** rewriting a texture between jobs is untested (A1d).
- **CPU side:** issue `dsb st` after the per-frame writes and before SUBMIT_JOBS. Write only after the previous frame's fence.

**Float ALU (orchard):**
- Mesa's `g5p_usc_binary` uses the same 8-byte encoder as our proven iadd (`a1`) and imul (`a2`):
  - **fmul** = `99 31 DD 03 SA SB 48 00`;
  - **fadd** = `… 44 00`.
- **fma** = `9a HH DD 01 SA SB SC 01 4c 00`.
- **SFU cores:** rcp `0x80`, rsqrt `0x81`, sin `0x82`, cos `0x86`. Mesa's sin recipe multiplies by 1/(2π) = `0x3e22f983`, then floors and scales by 4.
- Mesa has no A8 branch in these encoders and no note that they were run on the A8.
- **None is proven on J81.** A3g (t6) is the optional GPU-rotation variant: 4 fmul + 4 fadd, at `+0x800`, with vertex PDS data `+0x400` → `0x1800`.

### 2. A frame loop in one process (t2)

**Keep alive for the whole loop:**
- the fd, the VM, the render context, the free lists, the HWRT dataset, the BOs and their maps;
- one syncobj per job, reset each frame.

A new VM costs a DC slot load (SLC and BIF invalidate) and a new PM set.

**Per frame, userspace does only this:**
- writes the parameters;
- sets `data_index` (k % 2 as r2, or 0; reuse beyond one render each is untested);
- sets geometry flags FIRST|LAST (3) and fragment flags 0.

**Everything else is re-armed by the TA or the kernel:**
- region headers (written by the TA at FIRST);
- the 3D stamps `+0x878/+0x87c/+0x880` and the record alternation (written by the driver per job);
- PM feedback (taken before each geometry job).

**The real stability risk is the PM** (fwdis, inferred). The PM set is built once per VM. Request 102 found the scene-end PM release compares list +0 with control +0, and ours stays 0. A1 must show whether pages run out:
- **Signature:** a 5 s hang plus reset every K frames, with `a8 pm_builds` rising.
- **Fix:** rebuild the PM set per geometry job in `t7001_submit_geom`.

**Excluded:**
- free-list growth (off on this path);
- the driver's MMU flush (a generation bump, no wait).

**The ~520 ms (code, inferred).**
- **The mechanism:**
  - The A8 family autosuspends after **10 s** (`autosuspend_ms 10000`).
  - `pvr_apple_power_on` does not boot an already initialised firmware.
  - So the **first job after any suspend runs `pvr_apple_fw_restart` in `prepare_job`**, which falls inside the runner's timed window.
- **Why `power/control=on` does not avoid it:** writing it while suspended only powers the domain. The next job still pays the firmware start.
- **Why it fits the pattern:** a different replay usually means tens of seconds of builder work in between.
- **Measure:**
  - `apple_jobs` `firmware_start_us` (n, last) before and after each run;
  - `runtime_status`;
  - runs after `sleep 5` (predict 3–4 ms) and after `sleep 12` (predict ~520 ms);
  - `echo 1 > apple_start` right before a run (predict fast).
- **What the other candidates would look like:**
  - scheduler timeout: 5.0–5.7 s;
  - park/wake: ~0.5–0.9 ms;
  - gate wait: ≤ 40 ms;
  - VM attach: first frame only.

### 3. Scanout without the CPU copy (t3)

**The GPU cannot render into the iBoot framebuffer** (code, capture):
- The PBE writes GPU VAs through the GPU's own Rogue MMU, not a DART.
- powervr maps only GEM objects or imported dma-bufs, so there is no physical-range BO.
- GPU accesses to the carve-out `0x8_7d0de000` read zeros and their writes vanish (FB3–FB5).

**What has to change:** the display must scan out a buffer in ordinary RAM.

**Orchard's adbe has the whole mechanism** (orchard):
- **Layer registers:** `ADP_BASE 0x4030`, `ADP_STRIDE 0x4038`, `ADP_FORMAT 0x402c`, `ADP_LAYERS 0x4068`.
- **How a base change is written:** as a parameter-FIFO packet to `ADP_PKT 0x10c0`. Busy is `ADP_FIFO_PTR 0x1040`, bits 12:0.
- **When it takes effect:** at the **next frame boundary**, so flips are tear-free.
- **Address rules:**
  - base = phys − `bus_offset` (32-bit bus window);
  - 64-byte aligned, with tag bits copied from the boot base;
  - in DART bypass the buffer must be physically contiguous;
  - with `dart_scanout=1` and the CRC self-check, any dma-buf works.
- **Panel table:** the t7000 table already lists 1536×2048.

**There is no J81 support yet:**
- PR 204 has no J81 node;
- the eDP path is untested;
- the J81 disp0/DART/dp addresses are unknown here.

**Shortest tear-free route (Martin's call):**
1. Add the J81 dts nodes and enable adbe.
2. Use two scanout buffers, either CMA dumb buffers imported into powervr (S2), or powervr's own BOs through the translating display DART (S3, the direction Orchard proved on N102 and N61).
3. Render into buffer k & 1 and flip with an event.

**Without a display change:** copy only the damage rectangle into an mmap of `/dev/fb0`. Reading the write-combined BO is the slow side.

### 4. Frame pacing (t4)

**With adbe:**
- **Vblank:** `ADP_STATUS 0x102c` bit 0 (W1C), enabled in `ADP_INTEN 0x1028` together with bit 10 APPLIED. adbe sends the DRM flip event.
- **Fallback:** a 100 ms timer completes a flip that gets no interrupt.
- **Refresh:** 60 Hz (16.6 ms flips on N102 and N61). J81's own timing is not read.
- **IRQ line:** which of the disp0 IRQs (N102: 103, 108–111) is vblank is unknown.

**Without adbe:** pace with `clock_nanosleep` at 16.667 ms.

**What limits the rate:**
- with the CPU copy: the ~100 ms per full frame (~10 fps);
- with direct scanout: vblank (60 fps);
- the GPU's 1.4–4 ms is far below either.

### 5. Plan (t5)

| Step | What | Expected | Kernel/driver change |
|---|---|---|---|
| **A1a/b** | variant 2 ×100 in one process, index k%2 or 0, per-job times | constant pixel; frame 0 slow only after a suspend | none, unless PM exhaustion (then the PM rebuild per geometry job) |
| **A1c/d** | per-frame colour at `+0x460` (cmode 0, then BYPASS); per-frame texels on T3 | values follow the frame; if they lag, that cache needs BYPASS | none |
| **A2a** | viewport `+0x17c` per frame | bounding box x_min = 8 + N·k | none |
| **A2b** | UBO fetch (A2 / A2T) | frame 0 = `0xff807878`, then the move | none |
| **A3** | CPU-rotated vertices into the UBO | a spinning triangle | none |
| **A3g** | optional GPU rotation (fmul/fadd) | identity frame equals the A2 frame | none |
| **A4a** | paced and damage-rectangle copy | smooth motion, tearing | none |
| **A4b** | adbe double buffering | 60 Hz tear-free | dts nodes, adbe match, CMA, maybe powervr PRIME import |

**Changes needed outside the pages:**
- **Generator:** the UBO BO record (`0x1_00204000`, 4 KiB, kind 0, initial vertex words in t5).
- **Runner:** a `loop N` mode and an `RPL_ANIM` record (u64 va, u32 frame_bytes, u32 nframes, data) that the runner copies before each frame.

## Not verified / unknown

- **Whether USC loads, the PDS DMA and the TPU see CPU changes between kicks in one VM.**
  - Cluster L0/L1 and the TPU cache invalidation rules are unknown.
  - Whether the A8 has the DOUTD `slcmode` field is unknown.
- **Vertex-task loads returning correct values** (g5m never checked them).
- **Reading r0 as a vout source** (`1e 15 00 01 05 00`).
- **fmul, fadd, fma and the SFU on J81.**
- **The vertex unified-store unit.** A3g uses r8–r14.
- **The ~520 ms cause.** It is inferred from the code. The firmware start time itself is unmeasured.
- **PM release across many frames.**
- **J81 display hardware:**
  - the disp0/DART/eDP addresses and IRQs;
  - whether the T7001 pipe equals the T7000's;
  - `bus_offset`;
  - the ADP_PKT field positions;
  - which IRQ line is vblank;
  - powervr PRIME import in Orchard's tree.
- **The panel's 60 Hz on J81** (inferred).

## Files

- `RESULT.md`
- `t1-per-frame-params.tsv`: the paths, cache rules, and float and integer ALU forms.
- `t2-frame-loop-state.tsv`: what to re-arm and keep alive, the 520 ms candidates, what to measure.
- `t3-scanout-options.tsv`: S0–S4 and the adbe registers.
- `t4-frame-pacing.tsv`
- `t5-animation-plan.tsv`: A1–A4 with observable, failure signature and kernel change.
- `t6-animation-edits.tsv`: variant / page / offset / old / new / proven? / purpose for A2, A2T, A2a, A3g and A1c-bypass. Old values are the g5i base after the generator's `--tri` patches. All five build with `gen_j81_clear_rpl.py --tri --variant V --edits t6` (A2T with `--tex tw`); the asserts pass.
- `a2-vertex-usc.txt`, `a3g-vertex-usc.txt`: the vertex program listings.
- `gen_t6.py`: the script that assembled t6 (a record; it reads the library and the context files).
