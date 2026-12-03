# Request 100 result: patch 12 is the A9's record writers on the A8's job skeleton, in three steps (compute, PM+TA, 3D); the A8X adds eight words over the A9, needs a 16 KiB-page PM pool, and can be tested with Orchard's static replay runner fed from our own jobs

Offline only. No hardware. Nothing downloaded or run. On GitHub I read Orchard's `examples/ipod-gpu-drm` (README, `tools/gen-replay.py`, `src/a8-gpu-drm.c`) and `pvr_stream_defs.c`, read-only. No Apple bytes. Scratch copies were used and then deleted.

## Sources

- **Short names used below:**
  - **T** = request 92's tree with `context/series/0002-0010` applied (the request-99 fixes included). The hunks outside the tree's `pvr_apple*.c/.h` files could not apply.
  - **M** = `context/module/j81-gpu.c` (h124).
  - **B** = `context/module/j81_f3a_build.py`.
- **Context:** `j81_gfx_resize.py`, `context/research-notes-2026-12-03.md`, `stage-b-result.md`.
- **Earlier results:** requests 64, 91-99.

## Tags

- **code:** module and builder.
- **orchard:** driver and examples.
- **capture.**
- **fwdis.**
- **inferred.**

## Short answers

### 1. Design of patch 12 (t1; sketch in `sketch-patch12.patch.txt`)

**The module ran exactly Orchard's A9 forms** (code): compute 0x290, TA 0x560, 3D 0x8c0, CMD_PM/CMD_WAIT, the A9 channel layout and the A9 3D wait list.
- **Compute:** M:2426-2436 and 2467-2510 against T:3011-3077.
- **TA:** M:2779-2866 against T:2294-2338 and 2502-2602.
- **3D:** M:2976-3095 against T:2353-2459.
- **PM control:** M:2666-2713, the words of T:2112-2205.
- **The wait list:** the module's f3_3dwait (M:2911-2917) is s8003_3d_wait.

**What can be reused as is:**
- `s8003_fill_ta`, `s8003_fill_3d`, `s8003_job_write`, `s8003_slot_of`, `s8003_3d_wait`, `s8003_rt_derive`;
- the S8003_CH/CU channel offsets;
- `s8003_channels_init`, already in 0003;
- `t7000_ring`, the A8 doorbell, which matches the module's kick (M:1956-1966).

**What changes:**
- **`t7000_publish`:** the render watermark goes at `S8003_CH_CTL`, and the work-ring entry gets no +12 word (T:5255-5283).
- **The submitters:** new `t7001_submit_compute/geom/frag`. They keep the t7000 bookkeeping (feedback, pool switch, waits, stats) and call the A9 writers. They use no 0x144 RCH ring, no `a8_joint` and no `pr_index`.
- **PM build:** a new `t7001_pm_build` with the A9 words at the A8's per-slot place. The free list is the A8's stack object, and the pool is made of 16 KiB contiguous chunks.
- **Region headers:** `t7000_prepare_job` skips the mirrored region ring; the module used a fixed base.

**Split it in three, in this order:**
- **12a, compute:** the A9 record with the A8X words and the useq quirk, the publish fix, and jobs enabled per type. **Pass:** a store kernel writes its 32 dwords within 5 s, and a second job passes too.
- **12b, PM set + TA:** **pass:** the TA stamp advances and the PM feedback is sane.
- **12c, 3D:** **pass:** the triangle's pixels are exact, first 64×64 or 512×512, then 1536×2048.

### 2. Firmware words beyond the A9 forms (t2)

**Compute** (code/capture):
- the descriptor +0x244 = 0x00900004 (M:2502);
- the cluster mask +0x18 = 0xff (M:2478);
- the useqwait + pad quirk (M:2366-2458).

**3D** (capture):
- +0x3bc EVENT_PIXEL_PDS_INFO with the shared size doubled: 0x402 for the triangle (B:251-253);
- +0x3c8 = 4 instead of 8;
- the PBE words at +0x158 (B:262-266), which the A9 record does not have;
- the output partition words +0x108..+0x130: probably 0x1c3 for count 4 (inferred). Check them against the private payload.

**PM:** 16 KiB PM pages (+0x34 = 0x4000) on a 4 KiB kernel (M:2700).

**Not needed** (capture: absent from the working runs):
- Apple's 0x8238 wait list;
- the per-cluster 0xe030 TA words;
- the channel-head words;
- the uncached windows;
- the region ring;
- the frag extras.

**Unknown:** TE_PSG (TA +0x3c0) and 3D +0x3c4 are payload values not visible here.

### 3. Testing without Mesa (t3; `sketch-static-submit.c.txt`)

**What Orchard's replay needs** (orchard):
- **Input:** Mesa recordings in the A8RPLAY1 format, with records BO/MAP/DATA/FREELIST/HWRT/CONTEXT/JOB/STORE/TRI.
- **The runner, `a8-gpu-drm.c`,** is static and uses no libc. Its order is:
  - CREATE_VM_CONTEXT;
  - CREATE_BO, then mmap;
  - VM_MAP;
  - CREATE_FREE_LIST and CREATE_HWRT_DATASET;
  - CREATE_CONTEXT;
  - SUBMIT_JOBS, with a syncobj;
  - a 10-second wait;
  - the STORE or TRI check.
- **Its recordings are A8 shaders** (BVNC 3.10.4.5) with a 64×64 twiddled target check, so they don't fit the A8X.

**The cheapest path:** convert our own J2 "store" compute job into an A8RPLAY1 file and run it with Orchard's unchanged runner.
- Regenerate the job for VAs inside Orchard's heaps (general 0x1_00000000, PDS 0x3_00000000).
- The job record is the Rogue compute main stream plus the G5P extension (`pvr_apple.h:150-164`).
- **Unknown here:** the extension header's numeric values (in Orchard's UAPI header).

**The triangle comes second.** The .gfx payload's VDM stream and PDS data hold absolute VAs, so they need relocating, as `--target-va` already does for the target.

**Failure path** (orchard):
- The queue times out after 5 s with "Apple GPU job timed out" (`pvr_apple_queue.c:25, 69-94`).
- That triggers `t7000_report_hang`, then `pvr_apple_reset`, and the context is marked faulty.
- A firmware lockup event gives "job lost to firmware fault".

### 4. The PM pool and the render target in the DRM path (t4)

**The client's free list and HWRT objects do not size the pool** (orchard).
- The A8 path keeps its own 32 blocks per VM (T:5587-5593), and the client's free-list BOs are never read.
- 32 blocks is 4 times the 8 the panel needed (capture).
- **What must change for the A8X:** the pool becomes physically contiguous 16 KiB chunks, not the 4 KiB GEM pool (T:5617-5639).

**The target address is entirely userspace's** (code/orchard):
- It sits in the end-of-tile program's PDS data: our programs page +0x100 holds the VA (`j81_gfx_resize.py --target-va`).
- The PBE layout, stride and maxclip words come in `regs.pbe_word`. The kernel only copies them to `soc->pbe_3d` (0x158) (T:5891-5892).

**A 12 MiB BO works at any general-heap VA** the client maps, preferably with `BYPASS_DEVICE_CACHE` (inferred). The module's VA 0x40000000 is not needed.

### 5. Ring lanes (patch 11; t5 row)

**Only the four-lane LOG object depends on the stride** (code).
- The stats, trace, event, DC and work rings use only +0/+0x10 (T:1336-1380).
- **The danger of the 0x30 drain:** if the firmware's stride is 0x20, the host's lane-1 "consumer" is the firmware's lane-1 producer, so the drain would overwrite it once lane 1 posts. With the strides the other way round, lane 1 is never given back and fills.
- **Recommendation:** drain lane 0 only on the A8X and warn once when a LOG ctl word beyond lane 0 changes. The first real post then reveals the stride. Keep 0x30 for the object size.

### 6. Risks and keeping stage C recoverable (t5)

**What protects us already** (orchard):
- **Jobs hold a runtime-PM reference until they retire** (`pvr_apple.c:1400-1412`), so autosuspend cannot hit a pending job.
- **The governor is pinned:** no OPP table, so devfreq never starts, and the A9 pins hold state 1 (T:890-916; `pvr_apple.c:234-270`).
- **Fender:** `t7000_ring` refuses to ring with Fender in state 0, so the job times out cleanly (T:5117-5162).

**What is untried on the J81:**
- reset after a real hang;
- suspend/resume;
- RGX reads during a hang. These go through `t7000_r0_gate` only (T:4555-4581); never add register polling.

**For stage C:**
- Set `power/control=on` to avoid idle power cycles in the first runs.
- Arm the Apple watchdog with a 30 s timeout, as Orchard's iPod payload does.
- Stream `dmesg -w` over the USB serial.
- Run each test under `timeout 20`.
- Run one job type at a time (12a, then 12b, then 12c), with sentinel-filled outputs.
- Do not load `j81-gpu.ko` in the same boot.
- Optionally set PLATFORM +0x254 = 1 so the firmware posts type-4 lockup records.

## Not verified / unknown

- **Nothing was compiled or run**; the sketches are design text.
- **Unknown values and encodings:**
  - the DRM_PVR UAPI numbers and the G5P stream-extension header encoding (Orchard's `pvr_drm.h`/`pvr_stream.h` are not in the context);
  - the EVENT_PIXEL_PDS_INFO field width;
  - the payload's TE_PSG, 3D +0x3c4 and partition words (private .gfx);
  - whether cluster mask 0 or the 4 KiB PM-page form would work on the A8X;
  - pm_id 0 (the module used 1).
- **Whether the A8's recordings would run on the A8X:** not tried, inferred not.
- **The library-job generator** (`j81_kernel_library.py`) is not in the context. That it can emit heap VAs is inferred from its payload fields (B:200-204).

## Files

- `RESULT.md`: this note.
- `t1-patch12-per-function.tsv`: each A8 function: today, the A8X form, what is reused, what is new, which sub-patch.
- `t2-a8x-words-beyond-a9.tsv`: every A8X word or behaviour beyond the A9 forms, with source and status.
- `t3-test-without-mesa.tsv`: the replay, the converter, the static client, the first job, the hang report.
- `t4-pm-and-target-path.tsv`: the pool, the HWRT dataset, the region headers, the target and PBE path.
- `t5-risks-stage-c.tsv`: risks and stage-C mitigations.
- `sketch-patch12.patch.txt`: patches 11 and 12a/b/c as design text.
- `sketch-static-submit.c.txt`: the smallest DRM_PVR compute job.
