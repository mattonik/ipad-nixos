# J81 A8 kernel library battery (request 36 result, built 2026-11-28; nothing here has run yet)

Source: `research/` copy of `from-builder/2026-11-28-j81-f3a-kernel-library-1-result/` (33 tests: exact words in `kernels/*.txt`, payloads in my J2 format, `.expect` sidecars). The researcher checked the transcription of Orchard's encoders (78 encodings diffed against `g9p_isa.h` in A8 mode); run 99's store kernel equals their `store1` word for word. Tags in their t1: J81 (run 99), orchard-HW (iPod touch 6), captured, inferred.

## What changed on our side
- **Module h74** (`artifacts/live/gcroot-j81-gpu-h74/j81-gpu.ko`, sha256 `2e7de6c08ed59b297786dcceb855eb249e2f0128715030ca42377dd9e70ec775`, commit 77bd749): the J2 pipeline-heap image may be up to 0x1000 bytes (kept in a second blob page `F3_J2IMG` = region +0x101000; blob size is now 0x102000), the whole output page (1024 words) holds the sentinel before the job, and the new read-only step **`f3j2q`** returns the next 8 output words (label `mKg`; call after `f3j2r`, each call advances by 8, the first returns words 0..7).
- **Builder** `boot/j81_f3a_build.py`: blob 0x102000 bytes, usc image up to 0x1000.
- **Blobs**: `artifacts/live/private/f3a-blob-20261128lib-<name>/j81-f3a.blob` for all 33 payloads (`store1 lid1 lid4 lid16 lid32 lid48 lid64 lid128 lid256 lid512 ldcopy4 ldk6_4 ldk32_4 gid1x32 gid2x32 gid4x32 gid16x32 gid2x4 gid4x4 gid16x4 gid64x4 wgidraw4x32 vadd1x32 vadd4x32 vadd8x32 vadd4x64 loop5x4 loopdiv32 condodd32 carry1 reg7a8 reg11a8 reg11a16`), all heap checksum bdd9e737. Payload copies and `.expect` files: `artifacts/live/private/lib36/payloads/`.
- **Runner** `boot/j81_lib_run.sh NAME` (one boot, one test; builds the step list incl. ceil(read_words/8) x `f3j2q`, runs `j81_gpu_run.py`, then `boot/j81_lib_check.py` compares the output words with `.expect` and prints PASS/FAIL, mJ1 and the fault census). Wrapper allow-lists have `f3j2q`.

## Order (the researcher's t5/t3 risk order; stop at the first failure)
1. `store1` (run 99's kernel in the new layout, expect `cafe0001` at 0), 2. `lid1`, `lid4`, `lid16`, `lid32` (local ID in r0), 3. `ldcopy4`, `ldk6_4`, `ldk32_4` (the load form is the likeliest first failure), 4. `lid64`, `lid128`, 5. `gid1x32`, `gid2x32`, `gid4x32`, `gid16x32` (workgroup counts in KERNEL3, group size in KERNEL8), 6. `vadd1x32`, then `wgidraw4x32` (diagnostic), `lid48`, `gid2x4`.. `gid64x4`, `vadd4x32`, `vadd8x32`, `vadd4x64`, then loops/branches `loop5x4`, `condodd32`, `loopdiv32`, `carry1`, limits `lid256`, `lid512`, register tests `reg7a8`, `reg11a8`, `reg11a16`.
Remaining J2 battery (still open): `j2F`, `j2Fneg`, `j2L` (the loop, riskiest, last; `loop5x4` here is a bounded loop).

## Reading a result
`mJ1` = consumer, producer, stamp0, stamp1, wm+0x100, wm+0x140, 0x130, 0x12b0 (stamps 1 = job finished; stamps 0 with 0x130 = 0x200 = a fault stall, then read `mKf`: TEXAS 0x1430/0x1438/0x143c, run 100: 0x1001 / 0 / 0xe07 for an unmapped store). A non-consumed entry (mJ1[0] = 0) is boot variance: retry the boot.

## Request 37 filed (2026-11-28)
Mailbox `to-builder/2026-11-28-j81-research-f3a-mesa-compare-1/`: compare the request 36 library (loads first: ldcopy4, ldk6_4, ldk32_4) with OrchardLinux/mesa main (7df85604, g5p compiler and compute path) word by word; compute launch record diff; ALU/loop/64-bit-add encodings; decode of TEXAS 0x143c = 0xe07; A8X notes. Prompted by a third-party note that Mesa's A8 path already compiles loads/adds/thread IDs, and that jump-to-self (j2L) can freeze the SoC on a second lockup: j2L is dropped from the plan (stores and local IDs already prove our USC code runs).

## Request 37 result (2026-11-28), copy in `research/2026-11-28-j81-request37-mesa-compare-result/`
Loads are identical to Orchard's A8 emitter (`2510 05(2d) 01(2p) 0020` + `004d`); launch matches Mesa; ALU forms agree (no native A8 64-bit add; never use `a5` as subtract); TEXAS 0x143c = 0xe07 decodes as a write to 0x7_00000000 (ADDRESS[39:32] = 7, TAG 14), 0x1430 = 0x1001 = fault in page catalogue 1. No kernel words change. New tests: **lid4b2** (lid4 with two buffers bound, no load: binding discriminator, run BEFORE ldcopy4) and **ldk6_outpg** (load from the proven output page, expects 0xdead002b; only if ldcopy4 fails). New order: lid16, lid32, lid4b2, ldcopy4 (ldk6_outpg only on failure), ldk6_4, ldk32_4, then as before. Blobs `f3a-blob-20261128lib-{lid4b2,ldk6_outpg}`.

## Requests 38 and 39 filed (2026-11-28)
- 38 `to-builder/2026-11-28-j81-research-f3a-boot-variance-1`: why the firmware sometimes does not consume the compute CL entry (runs 89, 94, 105 vs 8 consumed runs, logs in context), a host-side retry, and how to get several tests into one boot (multi-job or one multi-sub-test kernel); battery in at most 4 boots.
- 39 `to-builder/2026-11-28-j81-research-f3a-linux-driver-path-1`: Orchard's Linux pvr driver (OrchardLinux/linux 9d08503b) against our proven boot sequence: gap list, T7001 chip entry and DT node draft, ABI check of our 19H394 firmware against the third party's claims, shortest plan from probe to alive to compute to Vulkan via Mesa.
Next on hardware: retry lid4b2 (run 105 was not consumed), then ldcopy4.

## Library battery complete; request 40 filed (2026-11-28)
Runs 101-111 (store1, lid4/16/32, lid4b2, ldcopy4, ldcombo4, vaddgid4x64, cfcombo32, loopdiv32) all PASS on h75. Request 40 `to-builder/2026-11-28-j81-research-f3a-real-workload-1`: demo kernels (SAXPY 1024, fixed-point Mandelbrot tile, small matmul or convolution), the missing integer forms (multiply high/low, signed compare, arithmetic shift, min/max/select) with isolated tests, the remaining limits tests (lid48..512, register limits, 8-cluster note), a multi-job run description, and an optional display path.

## Request 40 result (2026-11-28), copy in `research/2026-11-28-j81-request40-real-workload-result/`
Run order: 1 forms32 (imul low, literal lsr, bias-trick ashr, register compare, select, min/max, sel/movf pair; regions 3 and 6 informational), 2 lim48r16 (48 lanes, 16 registers), 3 saxpy256 (z = 47x + y, 256 elements), 4 matmul16 (16x16 int), 5 mandel32 (32x32 Q12 Mandelbrot, 1024 words, expected tile in mandel32-expected.txt), 6 lid128 then lid512. lid64 and reg7a8 already proven by earlier passes (vaddgid4x64 ran 64-lane groups). Multi-job (`f3jn`, ~60 lines) and display (`f3draw` into the loader framebuffer chosen/framebuffer0, own step, after all GPU steps) are described in t6-module-patch.md. Blobs built: `f3a-blob-20261128lib-{forms32,lim48r16,saxpy256,matmul16,mandel32}` (heap checksum bdd9e737). 1024-element SAXPY needs two more data pages (module change).

## Request 41 filed (2026-11-28)
`to-builder/2026-11-28-j81-research-f3a-matmul-no-store-1`: matmul16 (alone, run 116) and demo3 job 2 complete with no stores and no fault; mandel32 (demo3 job 3) stalls with a TEXAS fault at about VA 0x3_00200400. Asks for the bug, an emulation check, a test ladder and a module-side check. Multi-job itself works (run 114); f3draw works (run 115). mandel32 alone not yet run.

## Request 41 result (2026-11-28), copy in `research/2026-11-28-j81-request41-matmul-no-store-result/`
Word-level emulator (`emu.py`): all 53 library tests match their .expect, including matmul16 and mandel32: the kernel words are logically right; the failure is a hardware behaviour only they exercise: (A) workgroup-ID launch with 16 registers (K0 0x44106, temps 0x20; lim48r16 passed with 0x4106, saxpy256 with 0x42106), (B) mask-stack register above r7 (r12, r15), (C) one-source/immediate forms on r8..r15, (D) backward jump of 168/210 bytes (passing loops jump 44), (E) loads in a loop. mandel32's fault in demo3 = a READ at 0x3_00200400 (RNW = 1, TAG 14): fits matmul16's A/B load = stale USC instruction cache between jobs (every job's kernel at heap +0x300); inferred. Ladder, one boot each, stop at first failure: 1 saxr16 (1a saxk0r16, 1b saxtr16), 2 saxst12, 3 saxhi, 4 looplong, 5 matk1, 6 matk2, 7 matmul16, 8 mand0, 9 mandit1, 10 mandel32 alone, 11 multi-job saxpy256 + lid32 (different kernel, same address), 12 multi-job saxpy256, matmul16k5, mandel32k7 (distinct kernel offsets). Blobs built for all new payloads.

## Requests 42 and 43 filed (2026-11-28, researcher idle)
- 42 `to-builder/2026-11-28-j81-research-f3a-linux-driver-patches-1`: a patch series against OrchardLinux/linux 9d08503b for T7001: P1 probe/identity (binding, DT node, chip tables), P2 alive (hybrid variant, ring drain from the first poll), P3 device control, P4 one compute job through a test interface; Apple-derived data stays out (loaded from firmware files).
- 43 `to-builder/2026-11-28-j81-research-f3a-graphics-path-1`: the A8X render path: TA/3D records from our firmware, PB/free list/tiles/PBE, the minimal clear, a flat triangle, module patch description, display note, test ladder from an empty 3D job.
Compute ladder (request 41) continues on hardware: step 2 saxst12 next.

## Requests 42 and 43 results (2026-11-28), copies in `research/2026-11-28-j81-request42-driver-patches-result/` and `research/2026-11-28-j81-request43-graphics-path-result/`
- **42**: a 5-patch series against OrchardLinux/linux 9d08503bd9 (0001 binding, 0002 DT node, 0003 T7001 chip + identity-only probe (P1, safe alone), 0004 `s8003_variant_a8x` firmware variant with the ring drain (P2, blocked by the 19H394 LDR target, 13 FIXME(unknown)), 0005 device control + compute job). Apple-derived data stays out: firmware (`apple/gfx-t7001.bin`) and the 66 bridge stores (`apple/gfx-t7001-bridges.bin` made by `make_bridge_fw.py` from our `gfx-bridge-plan.h`). Raw-job test = a userspace tool on the powervr UAPI (not written). Not compiled. Needs next: `pvr_fw_meta.c`/LDR loader, `pvr_job/vm/queue.c`, our `tools/j81_meta_ldr_layout.py`.
- **43**: graphics: the TA/3D ops of the 19H394 firmware are the A9's (decoded: 17/14/21/18 words, A9 layout plus 8-cluster arrays; PBE words at W+0x158+16k), queues type 0 TA / 1 3D / 2 compute, doorbells MTS 0x10/0x11/0x12, stamps at channel +0x1840/+0x1844; the rings and channel objects already exist after alive. Ladder G0 (read-only lanes) .. G5 triangle; module ~270 lines; unknowns: PDS BGRND packing, EOT DMA word, packmode, raw VDM/PPP words (need Mesa `pvr_arch_g5p.c` and the csbgen XML), whether a 3D job can run without a TA.

## Request 44 filed (2026-11-28)
`to-builder/2026-11-28-j81-research-f3a-loop-loads-1`: matmul16's loop (two loads per iteration) passes at 1 and 2 iterations and stores nothing at 4, 8, 16 (runs 116, 121-124; no fault); loops without loads pass; asks why (load wait in a loop, mask stack depth, register aliasing), Mesa's loop-with-loads word sequence diffed against ours, a test ladder, an unrolled matmul16 payload first (workaround and demo), corrected kernels if a rule is found.

## Request 45 filed (2026-11-28)
`to-builder/2026-11-28-j81-research-f3a-graphics-words-1`: the packed words request 43 left open: PDS background/EOT, packmode, PBESTATE, ISP_CTL, empty TA VDM stream, then the triangle (VDM/PPP words, vertex and fragment USC), 3D without a TA, the PM model and the register names, a refreshed module patch description and payloads for G1 (empty TA), G2 (clear 32x32), G3 (clear 64x64). Context: Mesa csbgen XML and render code, Orchard Linux render paths, request 43 tables.

## Status snapshot (2026-11-28 evening, while the researcher works on requests 44 and 45)
**Open research requests (in the mailbox, no result yet):**
- 44 `2026-11-28-j81-research-f3a-loop-loads-1` (matmul loop with loads): matmul16's loop (two loads per iteration, mul-add, -168 backward jump) works with 1 and 2 iterations and stores nothing from 3 on (runs 121-125: matk1, matk2 PASS; matk3, matk4, matk8, matmul16 FAIL silently: job completes, no fault, no lane stores). Addendum with the matk3 result (run 125) added to the request folder (`ADDENDUM-1-matk3.md`, log in `context/logs/`; the folder's SHA256SUMS does not cover these two files). Asked: cause, Mesa's loop-with-loads word sequence, a test ladder, an UNROLLED matmul16 first (workaround and demo).
- 45 `2026-11-28-j81-research-f3a-graphics-words-1` (graphics packed words): PDS background/EOT, packmode, PBESTATE, ISP_CTL, empty TA VDM stream, triangle words, 3D without a TA, PM model, register names, module patch refresh, payloads for G1 (empty TA), G2/G3 (clear).
**Answered and recorded:** 36 (library), 37 (Mesa compare), 38 (boot variance: trace ring), 39 (driver path), 40 (real workload), 41 (matmul no-store ladder), 42 (driver patches), 43 (graphics path, incl. the t8 firmware-op decode).
**Hardware state:** module h76 (`artifacts/live/gcroot-j81-gpu-h76/j81-gpu.ko`, sha256 b41d9b69..872e) = h75 ring drain + f3jn (jobs 2..4) + f3draw. Runs 101-125 recorded in `2026-11-22-j81-gpu-f1-f2-result.md`. Consumption variance gone since the ring drain (h75): every job boot since run 106 consumed on the first try (about 20 boots).
**PASS on hardware:** store1, lid4/16/32, lid4b2, ldcopy4, ldcombo4, vaddgid4x64, cfcombo32, loopdiv32, forms32 (imul, lsr, bias ashr, register ashr, compare, select, min/max, sel/movf), lim48r16, saxpy256 (as job 1), saxpy256 x2 multi-job (run 114), saxr16, saxst12, saxhi, looplong, matk1, matk2, f3draw (runs 115, no hang).
**FAIL (silent, no fault):** matmul16 and matk3/4/8 (loop with loads, see request 44); demo3 jobs 2 (matmul16) and 3 (mandel32: stalls, TEXAS READ fault at ~VA 0x3_00200400; mandel32 alone not run). Not run: mand0, mandit1, mandel32 alone, multi-job with different kernels at distinct offsets (matmul16k5, mandel32k7), lid128/lid512, the unrolled matmul16 (not yet generated).
**Next on hardware (no research needed):** mand0 / mandit1 / mandel32 alone; the researcher's unrolled matmul16 when request 44 answers; graphics ladder G0 (read-only TA/3D lanes) after request 45.

## Request 44 result (2026-11-28 night), copy in `research/2026-11-28-j81-request44-loop-loads-result/`
Kernel words = Orchard's A8 compiler word for word (loop/break/exit, carry address build, load + `004d` after every load); emulator matches all 65 tests; no rule broken. Failure = hardware limit, two explanations that the bisect could not separate (loads per lane and backward jumps moved together: passing kernels had <= 4 loads/lane and <= 1 backward jump with loads; failures start at 6 loads and 2 jumps): (1) a per-lane load limit near 4 per job (a load/fence counter wraps or saturates), (2) loads plus >= 2 backward jumps (task resuming after a load wait), (3) r8-r15 state damaged across load waits. Ruled out: mask-stack depth, wrong words, corrupted store address. Ladder (one boot each): 0 `matmul16u` (matmul16 unrolled, 32 loads, no jump = THE DEMO; if rank 1 holds it fails too), 1 `matu4` (8 loads, no jump), 2 `ldloop3` (3 loads, 2 jumps), 3 `ldloop4`/`ldloop8`, 4 `matk4nm`, 5 `matk4lo`. mandel32 has no loads (its failure is separate: stale icache between jobs, inferred; mandel32 alone unrun). Blobs for all new payloads built.

## Request 45 result (2026-11-28 night), copy in `research/2026-11-28-j81-request45-graphics-words-result/`
All unknown words of the clear are packed with a reproducible packer reading Mesa's `rogue` csbgen XML (it fits the A8X: our compute words decode field for field); every word agrees with Orchard or Apple's A8 captures where those exist (PDS BGRND0-3, DOUTD 0x90000004, EOT code/data/info 0x202, PBE words, ISP_CTL, empty TA stream: PPP_STATE0 0x300, STREAM_TERMINATE 0xc0000000). End-of-tile block is A8-specific {target lo, hi, packmode<<16 | 2, 0}. A 3D job needs a TA before it (empty TA then 3D, every Orchard path and Mesa). The 19H394 firmware uses the A9 PM model (12 shared sets, CMD_PM {6, slot, pm_id, control} ahead of the TA; one set of 3 x 16 KiB, aux tables 0x14000 at VM 0x1_01000000, 2-block pool). Registers named: 0xf18 ISP_MTILE_SIZE, 0xf38 ISP_CTL, 0x6a0-0x6b8 PDS_BGRND0-3, 0x618/0x620/0x628 EVENT_PIXEL_PDS_*, 0xc28 TE_PSG, 0x408 VDM_CTRL_STREAM_BASE, 0x1510+8k/0x1550+8k = PBESTATE_REG_WORD0/1. Unknown: ISP_CTL value for the A8X (A9 0x0023000f vs A8 0x0003700f; G2 uses A9), TA record program slot W+0x88, PM control +0x34 page size, BGRND3 shared size, the triangle's vertex USC words, Apple's 3D-only command. Payloads: `payloads/g1-empty-ta.gfx`, `g2-clear32.gfx`, `g3-clear64.gfx` (text key/value, not compute payloads) + `t6-module-patch.md` (module steps). Order: G0 read-only lanes, G1 empty TA, G2 clear 32x32 (expect 1024 x 0xff0000ff), G3 clear 64x64, G4 show, G5 triangle. The module needs the graphics steps (~270 lines) before G0..G2 can run: not written yet.

## Request 46 filed (2026-11-28 night)
`to-builder/2026-11-28-j81-research-f3a-load-limit-1`: a kernel that executes more than about 4 loads per lane stores nothing (matk2 = 4 PASS; matk3 = 6, matu4 = 8 straight-line, matmul16u = 32 unrolled, all FAIL silently; runs 121-127). Asks for the mechanism (Apple/Orchard/Mesa rules on loads per task, counters, register pressure), a threshold ladder (N = 4, 5, 6 loads, same address, 8-register allocation, wait placement, a split by a store), and a multi-job matmul16 with at most 4 loads per lane per job and partial sums through memory; also mand0/mandit1/mandel32-alone readiness.

## Request 46 result (2026-11-28 night), copy in `research/2026-11-28-j81-request46-load-limit-result/`
Orchard's A8 compiler has no load limit or splitting rule (one `004d` wait after every load). New leading hypothesis (rank 1, inferred): TIME, not loads: the job may be reported complete while slow USC tasks are still running, and its end drops them before they store (Orchard's A10 compute notes, shader 38: "fast pass, slow loses groups", results only visible after FinalizeCompute; every failing J81 kernel is a slow one: 6+ serial load round trips; the loss is all-or-nothing and nothing faults). Rank 2: a per-lane load limit of 4 or 5 (no counter field known in the load word). Ladder: 0 matu4 with `f3j2r` repeated about 1 s later (late stores appear = rank 1), 1 spin256 (no loads, 255 backward jumps; FAIL = rank 1), 2 spin4096, 3 ld4s, 4 ld5s/ld6s, 5 ld6same, 6 ld6r8, 7 ld6pair, 8 ld8split, 9 ldw2 (two-dword load, size 5). mandel32 (no loads, long) is at risk under rank 1: run spin256 before it. If rank 1: the fix is in the stream's tail (iPadOS's USC fence kernel `c401` then the jump to the end word; K1 `|4` already set), a module/library change. Matmul16 as 16 jobs (mmj00..mmj15, 2-3 loads each, partial sums carried in the output page) needs: keep the output page between jobs (f3_job refills the sentinel for every job today), room for 15 job pages (blob has jobs 2..4 only), same pages and VAs. Blobs built for all new payloads. Runner: `boot/j81_late_run.sh NAME SUFFIX` = ladder step 0 for any single-job payload (two read-backs of the output page: right after the job and about 2 s later) plus `g0r` before and after (module h77).

## Request 47 filed (2026-11-28 night); status after runs 126-129
Hardware: matmul16u (32 loads, no loop) FAIL, matu4 (8 loads, no loop) FAIL with no late stores after 2 s, **spin256 (no loads, 255 backward jumps) FAIL**: the failing kernels are the long-running ones, not the load-heavy ones (every passing kernel is short). G0 PASS (TA/3D lanes live and empty). Module h77 = h76 + `g0r`.
Request 47 `to-builder/2026-11-28-j81-research-f3a-job-end-fence-1`: what makes the end of a compute job wait for the USC (Apple's fenced tail, USC fence kernel `c401`, K0 fence, K1 sd_type, FinalizeCompute; what the firmware waits on before the stamp), `spin256` variants (spin256f1..) each adding one candidate fence mechanism, the fence kernel's words if it is a USC kernel, impact list (matk3/4/8, matmul16, matu4, matmul16u, spin256, mandel32), module-side changes. Fallback for matmul16: 16 short jobs (mmj00..mmj15, request 46). Graphics G1+ is affected by the same end-of-job question (long USC tasks); G1 (empty TA) has no USC work and can proceed.

## G1 built (module h78, 2026-11-28 night; not run yet)
`kernel/j81-gpu/j81-gpu.c` h78 (sha256 7ca9dc98928088d0292b6ba3be43c20c9958b493d40ab47c6db601c421102fca) adds, on top of h77: graphics page mappings in `f3_load` when the blob has a GFX1 header page at F3_BLOB (TA/3D channels at region 0x140000/0x144000 and the PM set at 0x148000 with heap flags (pages 0x140..0x153); PM aux 20 pages at region 0x158000 mapped at VM VA 0x1_01000000 through PC index 4 (PD5 0x13a000, PT5 0x13b000, heap flags = PM/FW-protect); region headers 0x210000, TPC 0x230000, VDM stream 0x231000, target 0x240000 (4 pages) in the PT0B window; programs page at 0x3_00001000 via PT4[1]), and the steps `g1pm` (PM set: 2 blocks, 64 free-list pages, control +0x14 free-list VA, +0x20/+0x24 = 64/63, +0x34 = 0x4000, record at +0x80, pool at region 0x400000), `g1ta` (TA channel init in the A9 form, CMD_PM {6, slot 1, pm_id 1, PM control}, the TA record with the values of request 45 g1-empty-ta.gfx, the 43-word microsequence, the ring pair, TA lane entry {0, channel, end 2}, Fender +0x14 = 7 then MTS 0x10) and `g1p` (polls the TA stamp +0x1844 up to 250 ms with the ring drain; reads the lane, stamps, CHANNEL 0x47 +0x72c, region header and TPC non-zero word counts, PM +0x20). Builder: env `J81_GFX=<.gfx file>` writes the GFX1 header and the VDM and programs pages at HDR + 0x2000/0x3000/0x4000. Blob `f3a-blob-20261128lib-g1gfx` = the store1 compute job (for the VM structure) + g1-empty-ta.gfx. Runner: `boot/j81_g1_run.sh SUFFIX` (labels mKl = g1pm, mKm = g1ta, mKn = g1p, mKk = g0r). Expectation (request 45 t5): TA stamp +0x1844 == 1, region headers non-zero, CHANNEL 0x47 +0x72c != 2, no fault. First DM0 doorbell with a real job; the PM set's units and flags (page size 0x4000, aux flags) are unknown/inferred; failure meanings in `research/2026-11-28-j81-request45-graphics-words-result/t5-ladder-checks.tsv`.

## Request 47 result (2026-11-28 night), copy in `research/2026-11-28-j81-request47-job-end-fence-result/`
The firmware's compute finish op 0x33 (0x80007408) waits for ONE hardware bit only: it writes RGX 0x3818 = 8 (SLC flush) and tests 0x3820 bit 2, then waits for RGX 0x4a0 bit 1 to clear, then writes the stamp; nothing waits for the USC or fences memory. So the end of a job is the CDM's own status; what holds it back must be in the stream tail. Our tail (K3 empty USC task on all clusters, K4 fenced PDS DOUTC) = AGXMetalA8's last two records; Apple's A8 has a third record BEFORE them (K2: a DMA of 12 dwords from a driver buffer at 0x1_00000000 and a USC program), which on the A9/A10 is the compute FLUSH program that iOS runs after every dispatch (device fence `c310 0100 0100 1000` + `004d` twice, an emit 0xb `011c b800`, branch, END); Orchard: without it the A9 lost the last workgroups' stores (never reached memory). Leading cause (inferred): the missing flush task. Ladder (one boot each, stop at first PASS): 0 spin256early (marker before the loop at C[256+g]: marker alone landing = running tasks cut off; neither = stores lost on the way), 1 **spin256f1** (K3 kicks the flush program: stream K3 record words 14-16 = 00040004 0000009a 000000b0, PDS data at image +0x090, PDS code +0x0b0, source {0x40,0x10,0,0} at +0x0c0, USC flush program at +0x2a0 (33 words); stream stays 29 words, NO module change), 2 spin256f2 (device fence `c330 0900 0900 1000` after the store), 3 spin256f3 (K3 = c401), 4 spin256f4 (K4 kicks c401 through DOUTU). If f1 passes: matu4f1, matmul16uf1, matmul16f1, spin4096f1, then re-check saxpy256 before making the tail the default. If all fail: Apple's own K2 words (not in the files) or a separate fifth record (module change: a J2P2 magic moving the stream to +0x100, ~10 lines). Blobs built for all new payloads.

## Request 48 filed (2026-11-28 night); status after runs 130-131
spin256f1 (flush-program tail) does NOT help (run 130). spin256early (run 131): the marker stored before the loop lands (256 words correct, both read-backs), the sums after the loop never land: the running kernel is cut off or stuck in the loop. Request 48 `to-builder/2026-11-28-j81-research-f3a-cutoff-1`: cut off vs stuck vs time limit; progress-counter family (spin256prog), spinN thresholds, straight-line long kernels (separates instruction count from jumps); is it instruction count or time; fixes to try (keep the job alive, different end-of-pass, K0/K1 fields, record fields); impact on the render path. G1 (empty TA job, module h78, blob g1gfx, `boot/j81_g1_run.sh`) is built and not run yet; it has no long USC work. Remaining spin ladder blobs (spin256f2..f4, matu4f1, matmul16uf1, matmul16f1, spin4096f1) are built but low value now that f1 failed.

## G2 built (module h79, 2026-11-28 night; not run yet)
`kernel/j81-gpu/j81-gpu.c` h79 (sha256 f9beb92c8f3364aafc37ff96cbaa5b20ecfc9d16a453ffddd3644b92fc8dd498) adds `g2fr` (3D channel at region 0x144000 in the A9 form, CMD_WAIT {4, TA channel +0x1844 address, 1, 1}, the 3D record (0x8c0 bytes at +0x400: the payload's blocks at W+0x3a0 (11 words) and W+0x58 (49 u64: positions, scissor/dbias/oclqry, ZLS, ISP_RGN 0x14, PDS_BGRND0-3, 8 x 0x3c3 output partitions, PBE words at W+0x158 + the 7 unused targets, zls[5]) + Orchard's fixed words (+0x3cc 0xf8, +0x6b0 = 2, +0x868 = 0x08002358, copies at +0x5b8 background, +0x680 eot[0..2] (eot[0] = data, eot[1] = code, eot[2] = info), +0x6a8/+0x6ac) + the render-target scale words (+0x3c/+0x44/+0x4c and +0x3d0.., computed by the builder from Orchard's s8003_rt_derive constants) + region headers 0x210000, positions 0x88, padded 0x00040004, region 80), the 84-word microsequence (0x25 start 21 words, time start, the 34-word 3D wait, time end, 0x26 finish 18 words, 0x40000017), the lane entry {1, channel, end 2}, Fender +0x14 = 7 and MTS 0x11), `g2p` (polls the 3D stamp +0x1844 up to 250 ms with the ring drain; m2 = lane, stamps, CHANNEL 0x48 +0x72c, region header nonzero words, TA stamp; label mKp) and `g2r` (SLC flush as f3j2r, then the target (header +0x14 words) against the expected clear word (header +0x10 = 0xff0000ff for clear (1,0,0,1)): good, sentinel, other counts, first bad index and value, word 0, last word; label mKq). `g1ta` now takes the TA block (W+0x3a4, 8 words) from the GFX1 header page (so the 32 x 32 values (TE_SCREEN 0x001f001f / 0) are used for G2). Builder: the GFX1 header page now carries rt_w/rt_h, the expected word, the word count, the three scale u64, the TA block (+0x40), the 3D block (+0x60) and the 64-bit block (+0x90 count, +0x98 list). Blob `f3a-blob-20261128lib-g2gfx` = store1 + g2-clear32.gfx (g1gfx rebuilt). Runner `boot/j81_g2_run.sh SUFFIX` (g1pm g1ta g1p x12 g2fr g2p x12 g2r g0r + diagnostics; labels mKo = g2fr, mKp = g2p, mKq = g2r). Expectation (request 45 t5): 3D stamp 1, the 1024 target words = 0xff0000ff. Failure meanings: stamps but sentinel = ISP_CTL (try the A8's 0x0003700f), the PBE pair at W+0x158/+0x160 or the EOT block format; stamp and garbage = packmode/conversion; fault at VA 0 = the end-of-tile's data-less write (zero page is mapped); no stamp = record layout / CMD_WAIT. Risk: the first 3D job, MTS 0x11 (first DM1 doorbell with a job), the long-kernel cut-off (request 48) could also hit the 3D USC programs.

## Request 48 result (2026-11-28 night), copy in `research/2026-11-28-j81-request48-cutoff-result/`
Leading reading (inferred): the CDM CONTEXT-STORES the running compute tasks and our store and resume programs are lone HALTs. The compute start op (0x32 -> 0x80007290 -> 0x10018dac) writes RGX 0x4a8 (u64) and 0x4b0 (CDM_CONTEXT_PDS0/1 by Rogue's register order) from the record's work area W+0x21c/0x220/0x224; a context-store request (seg0 0x10018e34) loads 0x4a8/0x4b0 from W+0x23c..0x244, writes 0x490 = 1 and polls it; the finish waits for 0x4a0 bit 1 (CDM_CONTEXT_STORE_STATUS "need resume"). Our module fills both program slots (store W+0x21c / descriptor W+0x224, resume W+0x22c / W+0x234) with the payload's PDS program (a HALT) and the descriptor 0x00900004 (data_size 2, unified_size 4, common_shared; NO fence, usc_seq_dep or pds_seq_dep): when the CDM stores a running job, each task is "saved" by a HALT and "resumed" by a HALT: the early store survives, the rest is gone, nothing faults, the job completes. What triggers the store is unknown (timeslice? end of pass?). Ladder: 1 spin256prog (progress store per round at C[256+g]), 2 **spin256q1** (w244 = 0x10900004 = usc_seq_dep; PASS = the fix), 3 spin256q2 (0x30900004), 4 spin256q3 (0x00900005 = fence), 5 spin32/16/64/8/128 (binary search; 5 pass, 256 fail), 6 line200/100/380/50 (straight-line N adds), 7 line360early, 8 spin256g32. Steps 2-4 change only the payload's `w244` line (the module writes it to W+0x224, +0x234 and +0x244): NO module change. If q1 passes: set w244 = 0x10900004 in every payload after one short regression (saxpy256), rerun matk3, matu4, matmul16u, matmul16. Graphics: render jobs have their own completion events and resume words (A9 3D record eot_resume/restore, left 0 in G2/G3 payloads); the clear programs are short, G1-G3 not at risk (unknown). Blobs for all new payloads built.

## G2 result and request 49 (2026-11-28 night)
Run 133 (module h79, blob g2gfx): the TA job completes (stamps 1, 256 region header words), the 3D lane entry is consumed (3D lane 1/1), the 3D stamps stay 0 (3 s), the target is untouched (1024 sentinel words), EVENT_STATUS (0x130) = 0x4000 (bit 14, new; no MMU/TEXAS fault). Request 49 `to-builder/2026-11-28-j81-research-f3a-g2-stall-1`: decode bit 14, what the 3D start/finish ops wait for, ranked fixes with one-change `.gfx` variants (ISP_CTL, PBE, restore/resume words, ZLS/scissor tables, CMD_WAIT form, PM scene record fields), and whether it is the same mechanism as the compute cut-off (request 48). Module h80 (sha256 46f5f30911e03b0463e9025e2a0b7cf5a99396704e55da40b205833ed91de077) adds `g2t` (the last 12 firmware trace records, label mKr) and `g2x` (RGX 0xf18 0xf38 0x618 0x620 0x628 0x6a0 0x6a8 0x6b0 / 0x6b8 0x1510 0x1550 0xc28 0x408 0x470 0x4a0 0x130, label mKs). Next boot: `boot/j81_g2c_run.sh g2q1 spin256q1 a` = the compute job spin256q1 (request 48 step 2: w244 = 0x10900004, usc_seq_dep; read back twice) THEN G2 with the diagnostics, in one run.

## Request 49 result (2026-11-28 late), copy in `research/2026-11-28-j81-request49-g2-stall-result/`
EVENT_STATUS bit 14 (0x4000) = ZLS_FINISHED by Rogue's layout (recalled, not in the XML): a NORMAL progress bit the 3D job's completion wait polls and clears (`0x13000a 0x4000 0x4000`, then `0x138204 0x4000` write to 0x138); no host acknowledgement needed; it is not in the firmware's event mask 0x83ec. So the ISP finished the render but the job is stuck EARLIER in its wait sequence (0x201 event flag, clear bit 4, 0x8388/0x1040 polls ...). Leading cause A: the pixel side never finishes: our A9 record's pixel-output words (W+0x408 -> RGX 0x4070, partition count 8 -> 0xfd8, eight 0x3c3 words in the 0xe080 array) vs Orchard's A8 record (0x1fc, 0, no partition words): the A8X pixel hardware is the A8 family. Cause B: the wait's pipe selector (A9 writes 0x8388; J81's pipe-idle loops use 0x8238); unlikely after run 134 (the trace has no event handling at all: the firmware sits on step 1, op 0x201). Cause C (compute cut-off link): low. ISP_CTL reads back 0x0003000f (bit 21 does not exist). Variants (one change each, `payloads/`): **g2a** the A8's pixel-output words (td_block32 +0x24 (RGX 0x4070) = 0x1fc, +0x28 (0xfd8) = 0, td_block64 [24..31] = 0), g2b ISP_CTL 0x0003700f, g2c both; module variants m2 (3D wait with 0x8238204 for 0x8388204) and m1 (Orchard's A8 wait, 74-word microsequence, finish -0xdc). Order: g2a, g2c, m2, m1. Next-boot checks: trace shows 0x102/0x103 event records with 0x8 for a healthy job; add read-only reads of 0x8238, 0x1040, 0x8388. Blobs built: g2a_q2, g2b_q2, g2c_q2 = spin256q2 compute job + the variant.

Request 50 `to-builder/2026-11-29-j81-research-f3a-stall-2` (filed 2026-11-29): both stalls survive q1, q2, the flush tail (spin256f1), spin256early (marker lands, sum lost; also re-run today) and g2a. Asks: what else ends a running compute task (timeout/timeslice/timer-triggered context store, code-4 trace record = periodic tick?), concrete m1/m2 3D wait variants, which third-set g2x register is dangerous, a safer readout, and the order of the next five boots. Pending boots meanwhile: spin256q3, spin256prog, g2b/g2c, m1/m2.

Request 50 RESULT (2026-11-29, `research/2026-11-29-j81-request50-stall-2-result/`): trace code 4 = utilisation sample every ~2.5 ms (not the trigger); 0x4a0 = 1 at the end is the normal end (the start waits for bit 0 via `0x004a000a`), check with a read after saxpy256; compute decider = `line380` (380 adds, no load, no jump: PASS = time is not the cause, the cause is loads/loop rounds; FAIL = time/instruction count). 3D: g2a's A8 words made EVENT_STATUS end at 0 (A9 words gave 0x4000), so keep A9 words; new variants g2d (EVENT_PIXEL_PDS_INFO = 0, skip end-of-tile) and g2e (BGRND3 uniformsize 0, skip clear DMA); m1/m2 wait variants as module changes; third g2x set: drop 0x1040/0xfc0/0x138, read 0x130/0x4070/0xfd8/0x8238/0x8388 one per step. Boot order: 1 line380 + g2d; 2 spin256prog + g2e; 3 spin32 + 0x4a0 read + g2b; 4 spin256q3 + m2 with early trace dump; 5 mandel + m1.
Blob recipe (reproduces g2a_q2 byte for byte): `J81_GFX=<.gfx> python3 boot/j81_f3a_build.py $LDR OUT 0x8000b3c820000000 1 1 1 0 1 0 0 1 1 1 - lib36/payloads/<NAME>.payload`. Boot 1 blob: `artifacts/live/private/f3a-blob-20261128lib-g2d_line380` (line380 + g2d); run `boot/j81_g2c_run.sh g2d_line380 line380 a`.

Request 51 `to-builder/2026-11-29-j81-research-f3a-timelimit-1` (filed 2026-11-29): after line380 FAIL (time/instruction count), spin256prog (rounds 6/7/1 across lanes), q1/q2/q3 and f1 all unchanged, and g2d FAIL (3D hang before end-of-tile). Asks: what sets the compute time/instruction limit (start-op register writes, defaults we leave), instruction-count arithmetic of the 133/91/32 pattern, whether tasks run in slices needing a resume program, the early 3D trace dump design and the g2e/g2b/m1/m2 ranking, and the next five boots. Pending boots meanwhile: boot 2 (spin256prog + g2e is partly done: spin256prog is already run), spin32/spinN, g2e, g2b.

Request 51 RESULT (2026-11-29, `research/2026-11-29-j81-request51-timelimit-result/`): our compute record differs from Mesa's in W+0x10 config[0] (Mesa 0x40200003, ours 0; loaded into RGX 0x4c0 on every job: c1), W+0x60/W+0x20c (context state buffer 0x8000 + 0x6020, ours points at the stream page: c2), W+0x214/W+0x23c terminate (stream's terminate word, ours the stream start) and W+0x224/W+0x234 (0 in Mesa, ours the descriptor): c3. HALT store/resume are not the cause (Mesa uses them too). Limit is time, not instruction count (looplong 106 instr pass, line380 397 fail, matu4 87 + 8 loads fail). Binary search so far: spin32 PASS, spin128 PASS, spin256 FAIL. Module h82 (`artifacts/live/gcroot-j81-gpu-h82`, sha256 a8c9b5e08a9a2ed15152e23b715d2f23b166755b6ef76257efe83bb2a9a71303) = h81 + c1 + g2t5 (24-record trace snapshot 5 ms after the 3D kick; g2t x27 reads the snapshot). Boot 1: `boot/j81_g2c_run.sh g2base_spin256prog spin256prog a` (blob = spin256prog + g2-clear32.gfx, MOD default now h82). Not yet built: c2, c3, 3D extras (restore/eot_resume words), payloads spin256g32prog/f5/f6/progf4.

Request 52 `to-builder/2026-11-29-j81-research-f3a-3dstart-1` (filed 2026-11-29): after boot 1 (h82: c1 neutral; early trace shows no 3D start record 5 ms after the doorbell, only code-4 records). Asks why the lane entry is consumed but no start is traced (CMD_WAIT form, dependency, queue-type-1 gates), whether EVENT_STATUS 0x4000 means the 3D started something, whether every-other-slot-zero is a ring stride, c2 vs c3 priority and the next five boots. Pending boots meanwhile: spin192 (limit 128..255), c2/c3 module changes, g2c.

Request 52 RESULT (2026-11-29, `research/2026-11-29-j81-request52-3dstart-result/`): the 3D job DOES start (start op 0x25 loaded our 0xf18/0x618..0x628/BGRND/PBE words); it is stuck inside its wait (microsequence word 26 = 0x201 event flag 2, or the 0x1040 polls at words 31-38/52-59). The trace we read cannot show jobs: job/event records go to the ring at ROOT +0x30/+0x34 only when the debug-flag word STATE+0 has bit 0 (jobs) / bit 1 (events), ours was 0; the +0x38 ring gets only the governor (code 4, and code 0 = the empty slots). EVENT_STATUS 0x4000 is from the 3D render (G1 TA-only ended 0). Compute: c3a (W+0x224 = W+0x234 = 0, as Mesa) first, then c3b, then c2. Module h83 (`artifacts/live/gcroot-j81-gpu-h83`, sha256 4bb3e828dec57e93f63e99a8c43b2e3127684ce1dc442b0dc15a79911a1167a8) = h82 + c3a + g2s (ROOT+0x30 ring raw) + g2pc (heap scan for the 3D microsequence pointer). Builder env J81_FWDEBUG sets STATE+0. Boot 1 blob: `g2dbg_spin256prog` (J81_FWDEBUG=1, spin256prog, g2-clear32): `boot/j81_g2c_run.sh g2dbg_spin256prog spin256prog a`.

Request 53 `to-builder/2026-11-29-j81-research-f3a-3dflag-1` (filed 2026-11-29): the g2pc probe shows the 3D job parked at word 26 (op 0x201) awaiting flag mask 0x8, so the stall is before the 0x1040 polls (m2 is not the fix). Asks: what sets flag bit 3 and which unit raises it, what a clear needs for end-of-render (a primitive? tile entry? EOT? PBE emit), ranked single-change 3D variants and a safe diagnostic read at the stuck point, c3b/c2 priority and whether the +60% (13 rounds) with c3a is real, and the next five boots. Pending boots meanwhile: c3b on compute (module change, 2 lines) if no research is awaited.

Request 53 RESULT (2026-11-29, `research/2026-11-29-j81-request53-3dflag-result/`): flag mask 0x8 = EVENT_STATUS bit 3 PIXELBE_END_RENDER (inferred, strong); firmware latches `EVENT_STATUS & 0x83ec` into a pending word at engine block +0x2bc (so EVENT_STATUS never shows it); two cases: the PBE never raised end-of-render, or it came but the 3D runner was not re-run; `g2ev` reads the pending word (find 0x83ec in heap, validate with debug copy at +0x170), `g2kick` rings 0x11 again. Job ring records are 11 words (code 7/8 compute start/finish, 0xe stamp, 0xf PM load, 0/1 TA start/finish); dump had to be 99 words. Compute start->finish = 640 ticks, TA 623: the completion event arrives at once whatever the kernel length (the 'fixed time'). Module h84 (`artifacts/live/gcroot-j81-gpu-h84`, sha256 ea1567bdd789695f5437917ad55cac37066031e5a46cd99dffb4c7360075bb37) = h83 + g2ev + g2kick + g2s 99 words + c3b (terminate word at stream_va + stream_len - 4, with c3a). Boot 1: `boot/j81_g2c_run.sh g2dbg_spin256prog spin256prog a` (runner default module now h84: g2pc, g2ev, g2kick, g2pc, g2ev, g2p, g2s x13). Next payload: g3a.gfx (Apple's captured 64x64 twiddled pass shape).

Module h85 (`artifacts/live/gcroot-j81-gpu-h85`, sha256 a0d2fc4cf98495c5b28f6d5ee754924da7c7700cc1a3559f5faf2651eac2044a) = h84 + c2: a 0x8000-byte zeroed CDM context state buffer at GPU VA 0x380000 (backed at region 0x180000, mapped through PT0B in the J2 branch of f3_load); W+0x60 and W+0x20c = 0x380000 + 0x6020, W+0x1ec + 8 i = 0x380000 + 4 i (i < 6, compute J2 jobs only). Boot (request 53 plan boot 2): blob `g3a_spin256prog` (J81_FWDEBUG=1, spin256prog, request 53's g3a.gfx = Apple's captured 64x64 twiddled pass shape): `boot/j81_g2c_run.sh g3a_spin256prog spin256prog a`.

## 2026-11-29: f3rearm and the multi-shot runner (module h86, not yet run on hardware)

Why: every shot costs a manual DFU cycle. The one-run-per-boot rule is a software guard (the module has no unload path, one-shot atomics, the wrapper's `/tmp/j81-gpu.once`), not a known hardware limit: `h3pb`/`step_at` already power-cycle the GFX domain inside one run.

Module h86 (`artifacts/live/gcroot-j81-gpu-h86`, sha256 `624900cee9e13a69c07fef298f7a3edffee6ca4f03a2d7cf431c35a25f785962`) = h85 + `f3rearm` (`step_rearm`). From `ST_IDENTIFIED` only: `pm_runtime_put_sync` (GFX off, PS bits 7:4 must be clear, else fail `rearm-gfx-not-off`), vfree the blob snapshot, zero the f3 DMA buffer (kept, so no second `f3alloc`), reset `f3`, `res`, `wr`, `fr`, `gs`, `hs`, all one-shot atomics (w1, w2a, activate, batch, f_attempted[3]), `cfg_n`, `autopm_done`, `h_nowr`, `z3_done`, peek/meta flags and the g2s/g2x call counters (hoisted from function statics to file scope), then `state = ST_PMGR_DONE`. The PMGR stores of `step_pmgr` stay in place (h3pb runs with them applied; `batch` ran after them in shot 1). The host then repeats `activate`, `batch` and a full shot.

Runner side: `boot/j81-gpu-run` allows `activate batch f3rearm f3upload2..6` as write steps (`f3uploadN` writes `/tmp/j81-f3a-N.blob`); `boot/j81_gpu_run.py` takes `--f3a-blob` repeatedly and `--deadline`; new `boot/j81_multishot_run.sh LOG_SUFFIX BLOB:COMPUTE:KIND ...` (KIND c = compute shot, g = compute + G2 3D) with `boot/j81_multishot_check.py` for per-shot results. (`boot/j81_multi_run.sh` is the older multi-JOB runner and is unchanged.)

First hardware test, no new risk beyond today's: three known-PASS compute shots in one boot, `boot/j81_multishot_run.sh a spin32:spin32:c spin128:spin128:c spin32:spin32:c`. All three PASS means the rearm works. Then `g3a_spin256prog:spin256prog:g` plus further variants in the same boot. A failed rearm step stops the run with `stage=failed-write-f3rearm` and the reason; a hang resets the iPad as before.

**Hardware result, 2026-11-29 (module h86, log `artifacts/live/private/j81-gpu-run-20261129-multi-a`):** `boot/j81_multishot_run.sh a spin32:spin32:c spin128:spin128:c spin32:spin32:c`, one boot, rc=0, no INCOMPLETE. Both `f3rearm` steps completed; all three shots PASS (264 of 264 words right each, 256 differ from the sentinel). So the GPU domain can be powered off, the module state reset, and a new blob loaded and run in the same boot: up to 6 shots per DFU cycle. Next: the g3a 3D shot plus variants in one boot.

## 2026-11-29: SecureROM dump attempt (for the DFU-after-reset research)

No SecureROM dump existed (only the BCM4350 chip ROM and LLB/iBoot Ghidra work). Linux cannot read it: on the booted iPad `dd if=/dev/mem skip=0x100000000` returns EFAULT ("Bad address") and the range is not in /proc/iomem. Route chosen: the PongoOS shell, whose `physdump <phys>` maps one 16 KiB page at 0xc10000000 and hexdumps it. `boot/pongo_rom_dump.py` (read-only, stops at the first incomplete or all-00/ff page, writes bin + sha256 + transcript under `artifacts/live/private/securerom-t7001/`) is self-tested against a mock shell; not yet run on hardware. Run it after palera1n reaches the Pongo shell and before `load_m1n1`.

**SecureROM dump, 2026-11-29 (hardware, read-only):** `boot/pongo_rom_dump.py` via the Pongo shell (after fixing the line regex: the shell prompt shares the first row's line) read 8 pages from phys `0x100000000`; page 9 (`0x100020000`) is all zero and the guard stopped. Result: 131072 bytes, last non-zero byte at `0x1cdc4`, sha256 `44afff10a470c1f7d234fab57e555033eb936af3924818230f0d536624c6b57f`, in `artifacts/live/private/securerom-t7001/securerom-100000000.bin` (strings: "SecureROM for t7001si, Copyright 2013, Apple Inc." at 0x200, "iBoot-1991.0.0.2.16" at 0x280, "Apple Mobile Device (DFU Mode)" at 0x18958). Next: Ghidra the boot path and find the force-DFU decision (what the reset path reads).

**Multi-shot run b, 2026-11-29 (module h86, log `artifacts/live/private/j81-gpu-run-20261129-multi-b`):** `boot/j81_multishot_run.sh b g3a_spin256prog:spin256prog:g g2dbg_spin256prog:spin256prog:g spin256prog:spin256prog:c`; one boot, rc=0, three shots finished (two rearms).
- **Compute spin256prog with c1+c2+c3a+c3b: still FAIL.** The 8 marker words per group of 32 lanes show the round reached: shot 1 (g3a blob) 13 (215 lanes) / 12 (9) / 1 (32); shot 2 (g2dbg blob) 12 (174) / 13 (82); shot 3 (compute-only blob, no graphics, debug off) 7 (106) / 8 (86) / 1 (64). Needed: 255. So c2 (the zeroed CDM context buffer) does not fix it (c3b alone gave 15). Observation, inferred: the rounds reached are higher in the blobs with `J81_FWDEBUG=1` and a graphics payload (12-13) than in the plain blob (7-8), so the cut-off point depends on what else the firmware does around the job.
- **3D with Apple's captured 64x64 pass shape (g3a): no change.** 3D lane consumed 1 / produced 1, stamp 0, target 4096 words all sentinel (g2r good 0). Same stall as the 32x32 clear (g2dbg: 1024 words all sentinel). The pass shape is not the cause.
- **f3rearm with 3D shots works**: shot 2 and 3 ran normally after a 3D shot.

## 2026-11-29: SecureROM trace, where a reset goes (Ghidra project `artifacts/live/private/ghidra-securerom`, decompile `all.c`, scripts RomDecomp/Callers/DecompAll.java)

The ROM (base 0x100000000, 128 KiB) boot path, `FUN_1000004f0` (main):
1. Early init, then `FUN_10000b110` **latches the boot straps** (9 GPIOs 0x803/0x804/0x805/0xc00/0xc02/0xd01/0xd04/0xd05/0xd07, read after 100 us with pulls) into **PMGR `0x20e029000`, bits 8..23, and sets bit 0, but only `if ((reg & 1) == 0)`**: on a warm reset with bit 0 already set the straps are NOT re-sampled and the stored field is used. The same word holds more handoff state: bit 1 (saved value at +0x38/+0x3c), bit 3 (a flag with get/set accessors), bit 4 (a 5-word record at +0x40..+0x50).
2. **Force-DFU** (`uVar6`): GPIO ids 1 and 0 (the two buttons, active low) both pressed, plus `FUN_10000b94c` (`FUN_1000027d8`, probably USB/VBUS present); waits up to 6 s with 100 ms polls. Result -1 forces source 4 (DFU).
3. **Boot-source selection `FUN_10000b5d4`** switches on `(0x20e029000 >> 8) & 0xff`: 0 -> source 1; 1,7 -> 1; 2,3,6 -> 2; 4,5,8,9 -> 3; 10..13 -> 5; others -> none. Source 1 = `FUN_100000854(DAT_100018800)`, 3 = "nvme_firmware0" (the iPad Air 2's ANS NAND), 4 = DFU (`FUN_100011dbc`, USB "Apple Mobile Device (DFU Mode)"), 5 = something else.
4. The loop: if a source fails to load LLB, `param_1` becomes 1 and **the next call forces source 4 (DFU) unless the source is 5**. If no source remains, `FUN_10000db74` calls `FUN_1000013ac`, which is the **watchdog reset** (`0x20e027004 = 1, 0x20e02700c = 4, 0x20e027000 = 0`; Linux sees `watchdog@20e027000`).

Consequence (inferred, not yet tested): if `0x20e029000` keeps its value across the watchdog reset (the `bit 0` latch design suggests it does), then writing the strap field `[15:8]` to a value that selects a source which fails on this board (e.g. 0 -> source 1, which has no device on the iPad Air 2) makes the next ROM run fail that source and fall to DFU: a software "reboot to DFU", no buttons, no hardware. Test (one DFU cycle, in the Pongo shell, no Linux needed): `peek 0x20e029000` (record V), `poke 0x20e029000 <V with bits 15:8 = 0>`, `reset`; success = the iPad comes back as USB DFU (05ac:1227) instead of iPadOS. `boot/pongo_cmd.py` sends such commands over USB.

**Reboot-to-DFU test, 2026-11-29 (hardware): FAILED, the iPad came back as iPadOS.** In the Pongo shell: `peek 0x20e029000` = `0x0106025f` (strap field [15:8] = 2, i.e. boot source 2; also `0x20e029038` = `0xb37eb838`), `poke 0x20e029000 0x0106005f` (field -> 0, read back `0x0106005f`, so the write stuck), `reset` (Pongo's reset = the ROM's own watchdog write). Result: USB device "iPad" 05ac:12ab (normal iPadOS), not 05ac:1227 (DFU). So either the register is cleared/re-latched by the watchdog reset (the strap field returns to 2 and iBoot loads normally) or source 1 exists and boots on this board. The first is far more likely, but not distinguished. A distinguishing test, if wanted: write a field value with no source (e.g. 0xff in bits 15:8): if the register persists the ROM finds no source and resets in a loop (button-DFU recovers), otherwise iPadOS boots.

**Multi-shot run c, 2026-11-29 (module h86, log `artifacts/live/private/j81-gpu-run-20261129-multi-c`): the debug word, not c3a/c3b/c2, sets the compute round count.** `boot/j81_multishot_run.sh c spin256prog_dbg:spin256prog:c spin256prog:spin256prog:c spin256prog_dbg:spin256prog:c spin256prog:spin256prog:c`: the same compute job (spin256prog, all of c1+c2+c3a+c3b in the record), blobs alternating between STATE+0 = 1 (`J81_FWDEBUG=1`, new blob `f3a-blob-20261128lib-spin256prog_dbg`) and STATE+0 = 0 (the plain blob). Rounds reached per 32-lane group (needed 255), marker words 256..511:
- shot 1 (debug on): 15 (175 lanes), 14 (49), 1 (32 lanes stuck);
- shot 2 (debug off): 8 (125), 7 (67), 1 (64 lanes stuck);
- shot 3 (debug on): 15 (122), 14 (102), 1 (32);
- shot 4 (debug off): 8 (96), 7 (96), 1 (64).
So **debug on gives 14-15 rounds, debug off 7-8, repeatably and independent of the shot position**. This also corrects my earlier reading of the history: the jump from c1 (8/7) to c3a (13/12) and c3b (15) coincided with switching to blobs that had `J81_FWDEBUG=1` (the g2dbg/g3a blobs), so **c3a, c3b and c2 probably have no effect at all**; the debug word alone explains 7-8 -> 13-15. What the debug word changes is the firmware posting job/event records (ring writes) around the compute job, i.e. extra firmware time between the job start/finish ops. Inferred: the loop's stores are cut when the firmware reaches a point that depends on elapsed time, and more firmware work before that point buys ~7 more rounds (about 1 round per extra ring record?). Candidate fix to test: lengthen the firmware path around the compute job from our own microsequence (extra ops/waits before the finish op 0x33), or find what the finish op does to the USC that kills running tasks.

**Strap test 2, 2026-11-29 (hardware): `0xff` in the strap field also ended in iPadOS.** `peek 0x20e029000` = `0x0106025f`, `poke 0x20e029000 0x0106ff5f` (read back `0x0106ff5f`), `reset`; the iPad came back as iPadOS (user report). With a field value that selects no source at all, a persistent register would have made the ROM reset in a loop, not boot iPadOS. So **the strap latch is re-sampled (or the register cleared) by the watchdog reset: the strap route to "reboot into DFU" is dead.** Remaining ideas, none tested: a persistent flag the ROM does read (none seen in the trace), or making the first boot source fail (LLB corruption: destructive, not attempted).

## 2026-11-29: request 54 result and the test package (module h87)

Request 54 (filed 16:36, result 17:01, `research/2026-11-29-j81-request54-4rounds-result/`): the full job ring of multi-b shows the 3D CMD_WAIT (code 0xb) satisfied and the 3D start (code 4) 3283 ticks later, no 3D finish; compute start->finish 639 ticks; the cut-off is the firmware's own start->finish path (inferred: debug posts add firmware time between the CDM kick and the teardown; c2 neutral fits). Fix direction: the completion event must wait for the tasks (Mesa ends each compute pass with a fence kernel; its PDS words are not in the context). New 3D diagnostics: markers inside the pixel programs (g2mc/g2me/g2mb) and the A8 TE_PSG 0x22000 (g2psg).

Package built (nothing run yet): module **h87** (`artifacts/live/gcroot-j81-gpu-h87`, sha256 `0f214909894848937c1909a6e80fecbcd1de5d2bcc56e08addcf53f94a781f49`) = h86 + `useqpad` (blob flags word at header +0x3f0, builder env `J81_FLAGS`, bit 0: five extra copies of the start timestamp op before 0x101, 39 -> 64 words, W+0x1e4 = words*4, and **the finish op's relative operand -0x6c is rewritten to -(27+5*pad)*4** since the finish op moves; the researcher's sketch did not mention this), `g2ev2` (read only, label mKx, all 0x83ec words unchecked), and `g2r` word 7 now = target word 1 (was 0x3898) so the g2mc marker is visible. Blobs (all in `artifacts/live/private/f3a-blob-20261128lib-*`): g2psg/g2mc/g2me/g2mb_spin256prog (J81_FWDEBUG=1 + request 54 .gfx), g2dbg3_spin256prog and spin256prog_dbg3 (J81_FWDEBUG=3), saxpy256_dbg, spin32_dbg, spin256prog_dbg (J81_FWDEBUG=1), spin256prog_pad (J81_FWDEBUG=1 J81_FLAGS=1). Runners: `boot/j81_batch54_a.sh SUFFIX` (3D, 6 shots: g2psg g2mc g2me g2mb g2me g2dbg3) and `boot/j81_batch54_b.sh SUFFIX` (compute, 6 shots: spin256prog, _dbg, saxpy256_dbg, spin32_dbg, _pad, _dbg3), one DFU cycle each. Not included: the Mesa 3D extras (module bit 1 reserved), G5, m1.

## 2026-11-29: batches A and B of request 54 (module h87, one boot, 12 shots, no hang)

Infrastructure fixes found on the way: (1) the writes list of a 6-shot batch (1696 steps, 9.2 KB) was staged as ONE console line and silently dropped by the iPad's shell, so the first attempt (log `multi-e`) ran no steps and burned the wrapper's once-per-boot guard; staging is now chunked (`stage_list` in `boot/j81_gpu_run.py`, with a line-count check). (2) New guarded modes of `boot/j81-gpu-run`: `--resume` (module loaded, state=identified, no f3 state: skip insmod and precheck..batch) and `--resume 2` (chained after a finished multi-shot run: the first step must be `f3rearm activate batch f3upload`), used via `RESUME=1|2 boot/j81_batch54_*.sh`. So one DFU cycle now covered batch A (log `multi-f`, resume 1) and batch B (log `multi-g`, resume 2). (3) The checker drops the empty leading part of a chained log.

**Batch A (3D, 6 shots): every shot all sentinel.** g2psg (A8 TE_PSG 0x22000), g2mc (clear-program marker), g2me (end-of-tile marker), g2mb (both), g2me repeat, g2dbg3: the target (32x32 = 1024 words, `g2r`: good 0, sentinel 1024... all) never changed, **word 0 and word 1 both stay 0xdead0001: neither marker landed**, 3D stamps 0/0, lane cons = prod = 1, TA stamp 1. Per the request 54 table (all sentinel) the pixel programs never ran (or their stores were lost): the problem is before the USC: the ISP->PDS launch, EVENT_PIXEL_PDS_*, or the PDS allocation; the PSG word is not the cause. `g2ev2`: 0 hits for 0x83ec anywhere in the heap (the engine block is not in the host-visible heap, as before). Shot 6 (STATE+0 = 3): the job/event ring has producer 252, consumer 238 and its first records are **a flood of alternating event records 0x105 / 0x106** (each `{5, timestamp, 3, 0, 0, 0, 0, 0x105|0x106, ...}`, ~24000 ticks apart) from the start, with no job records in the first 9 slots: event codes 5 and 6 fire repeatedly.

**Batch B (compute, 6 shots): rounds are firmware time.**

| Shot | Blob | Rounds reached (of 255) |
|---|---|---|
| B1 | spin256prog (STATE+0 = 0) | 7-8 (stuck group 64 lanes) |
| B2 | spin256prog_dbg (= 1) | 14-15 (stuck group 32) |
| B3 | saxpy256_dbg | PASS 264/264 |
| B4 | spin32_dbg | PASS 264/264 |
| B5 | spin256prog_pad (= 1, 5 extra timestamp ops, 64-word sequence) | **22-23** |
| B6 | spin256prog_dbg3 (= 3) | 21-22 |

The window is the firmware path time between the CDM kick and the finish op: debug job records add ~7 rounds, five extra timestamp ops ~8 more (about 1.6 rounds per op), event records ~7 more. Short kernels pass in every mode. The padded sequence with the finish op's relative offset rewritten (-(27+5N)*4) ran without a hang. To reach 255 rounds at ~1.6 per op we need on the order of 150 more ops (750 words): the sequence must be relocated out of the channel page (it ends at ch+0x900 where the TQ starts). Next module change (h88): move the microsequence to a larger heap area, with the pad count N a blob flag field.

## 2026-11-29: module h88 and request 55

**Request 55** `to-builder/2026-11-29-j81-research-f3a-pixeltask-1` (filed 2026-11-29 ~18:05; context: batch A and B logs, module h87, notes incl. request 54's result): what launches the background/end-of-tile pixel tasks and which preconditions our 3D record or TA job misses; whether the empty scene is the cause (a G5 one-triangle payload); what events 0x105/0x106 are; non-hanging diagnostics at the stall; two six-shot batches.

**Module h88** (`artifacts/live/gcroot-j81-gpu-h88`, sha256 `0ca01097525e3f99fd9675bf016d4b29c0a2ceddf570ceec4ad234da32cc0497`) = h87 + a relocated, configurable microsequence: the pad count N comes from the blob word at header +0x3f4 (builder env `J81_PADN`, with `J81_FLAGS=1`; 0 = 5, at most 400); for N > 5 the sequence (39 + 5N words, at most 2039) is written to the free channel-window pages at F3_CHAN + 0x1000 (fwaddr +0x1000), W+0x1e0 points there, W+0x1e4 = words*4, and the finish op's relative operand is -(27+5N)*4. Blobs `spin256prog_pad{20,50,100,150,200,300}`; runner `boot/j81_batch_pad.sh SUFFIX` (six compute shots, one boot). Model from batch B: rounds ~ 14.5 + 1.6 N, so N ~ 150 should pass 255 rounds. Not yet run (needs one DFU cycle: the module cannot be reloaded).

**Padding sweep, 2026-11-29 (module h88, log `artifacts/live/private/j81-gpu-run-20261129-multi-h`, six shots in one boot, no hang): THE LONG-KERNEL CUT-OFF IS BEATEN.** `spin256prog` with N extra copies of the start timestamp op in the relocated microsequence (STATE+0 = 1), rounds reached per lane group (needed 255):

| N | Shot | Rounds | Result |
|---|---|---|---|
| 0 (batch B, dbg only) | - | 14-15 | FAIL |
| 20 | 1 | 35-37 | FAIL |
| 50 | 2 | 86-87 | FAIL |
| 100 | 3 | 116-118 | FAIL |
| 150 | 4 | 229-230 | FAIL |
| 200 | 5 | 256 for 160 lanes, 11-12 for 92 lanes | partial: 392 of 520 words right |
| 300 | 6 | 256 for all 256 lanes | **PASS, 520 of 520 words right** |

Not linear (about 1.6 rounds per op at N = 5, 1.7 at 20-50, and 2.3 at N = 100-150): the cost per op or the teardown point depends on more than the pad count; but N = 300 is enough for spin256. So **the cut-off is the firmware's start->finish path time and a padded microsequence works around it.** Cost: each padded job takes longer to finish (not measured yet). Next: the real long kernels (matmul16, matmul16u, matu4, matk3/8, mandel32) with N = 300 and more, and a longer sequence for spin4096 (needs a larger relocation area, or a better fix: make the finish wait for the tasks, the Mesa fence kernel).

**Real kernels with the padded sequence, 2026-11-29 (module h88, N = 300, STATE+0 = 1; log `artifacts/live/private/j81-gpu-run-20261129-multi-i`, chained after the sweep in the same boot via `RESUME=2 boot/j81_batch_real.sh i`): ALL SIX PASS.** matk3 264/264, matk8 264/264, matu4 264/264, matmul16u 264/264, matmul16 264/264, mandel32 1024/1024. These are the kernels that stored nothing in runs 126-129 (">4 loads", the matmul family, the Mandelbrot): the whole "long kernel" failure class was the firmware's start->finish time window, not loads, instructions, descriptors or tails. Workaround in the module: pad the compute microsequence with copies of the start timestamp op (blob flag bit 0 + count). A proper fix would make the finish wait for the tasks (Mesa's fence kernel record). Next: show the Mandelbrot tile on the panel with `f3draw` (host writes the loader framebuffer), vary N (find the smallest N per kernel, test spin4096), measure the added job latency.

## 2026-11-29: FIRST GPU-COMPUTED IMAGE ON THE PANEL (Mandelbrot, J81 / A8X GPU under Linux)

`mandel32` with the padded microsequence (N = 300, module h88, logs `j81-gpu-run-20261129-multi-i` and `-l`, PASS 1024/1024 words) computed a 32x32 grid of escape-time iteration counts on the GPU. Drawn on the iPad's own screen: the correct Mandelbrot set (cardioid, left bulb, antenna), user photo `artifacts/live/private/photos/mandelbrot-gpu-20261129.jpg`. How it got on the screen, for the record: (1) the module's `f3draw` writes the tile to the loader (simple-framebuffer) memory directly, but the console layer (simpledrm fbdev emulation) keeps a shadow buffer and repaints the whole framebuffer on its next flush, so that write is overwritten within a second and the dashboard also repainted; it showed as "blinked twice, empty now". (2) `boot/draw_mandel_fb.py LOGDIR` reads the 1024 words from the run log, renders a 1536x2048 xrgb8888 frame on the host (tile scaled 16x, centred, my own colour map) and writes it with `cat > /dev/fb0` over ssh after clearing the console (`printf '\033[2J\033[H\033[?25l' > /dev/tty0`) and stopping `tablet-dashboard` (`STOPDASH=1`). Only the colours and the scaling are host-side; every iteration count is the GPU's. Open: draw from the module so the GPU output lands in the shadow buffer without a host round trip, larger grids, then 3D (request 55).

## 2026-11-29: request 55 result and batch P (module h89, built, not run)

Request 55 (filed ~18:05, result 17:31 by the clock of the NAS; `research/2026-11-29-j81-request55-pixeltask-result/`): **events 0x105/0x106 are the firmware's periodic housekeeping tick** (seg0 0x10010038: tick counter, debug-word reload, timer-gated governor/power/utilisation checks), expected on an idle GPU, not render events; **STATE+0 = 3 is hazardous** (two records per tick nearly filled the ring, 252/238; a full ring stalls the firmware: request 38), keep STATE+0 = 1. **Our 3D record equals Orchard's A9 s8003_fill_3d word for word in every pixel-relevant field**; what differs is A8X-only: the pixel output partitions (the 8-entry 0xe080 array at W+0x118, 0x3c3 x 8, and the count 0xfd8 = 8; the A8X has 8 clusters in two groups, Orchard chip info {3,2,0,8}) and the unknown tail positions of the record. An empty scene is unlikely the cause (Orchard's A8 clears are an empty TA plus a 3D job). G5 (one triangle) is blocked: the A8 vertex-output USC encoder / Apple's vertex program is not in the context. **Fastest discriminator: a real A8X 3D record captured from iOS on J81 (dump the 0x8c0 bytes behind the 3D channel's pointer ring while iOS draws): a capture task for Martin, not a batch shot.**

Module **h89** (`artifacts/live/gcroot-j81-gpu-h89`, sha256 `f696a733f4b5daf2c897dd688203d4a647fd11e487128188c5fbc24cca4587c1`) = h88 + the request 55 diagnostics: `g2ctx` (3D runner context 0x2e8 bytes at heap 0x177c8, 24 calls, label mKy), `g2rgn` (region headers + TPC diff against a snapshot taken before the 3D kick, label mKz), `g2x4` (RGX 0x210 0x218 0x220 0x230 0x390 0x398 0x130 x2, label mK{, register-read risk: last step of a boot only) and the Mesa extras (blob flag bit 1, `J81_FLAGS=2`: W+0x600/0x604 restore words and eot_resume = eot). New blobs: `g2q4_spin256prog`, `g2q4z_spin256prog` (partition count 4; second cluster group zeroed), `g2mb_extras_spin256prog`; existing `g2dbg_spin256prog` (clear32, STATE+0 = 1) and `g2base_spin256prog` (STATE+0 = 0). Runner: new shot kinds `h` (g + g2ctx twice + g2rgn) and `x` (h + g2x4 last) in `boot/j81_multishot_run.sh`; `boot/j81_batch_p.sh SUFFIX`: P1 g2dbg (h), P2 g2q4 (h), P3 g2mb+extras (h), P4 g2q4z (h), P5 g2base (g, STATE+0 = 0 control), P6 g2dbg (x, the PM register read, last).

**Batch P, 2026-11-29 (module h89, log `artifacts/live/private/j81-gpu-run-20261129-multi-m`, six 3D shots in one boot, no hang): NOTHING CHANGES.** P1 baseline, P2 g2q4 (partition count 4), P3 g2mb + Mesa extras, P4 g2q4z, P5 STATE+0 = 0 control, P6 baseline + g2x4: every shot left the target all sentinel (good 0, sentinel 1024, words 0 and 1 = 0xdead0001), 3D stamps 0/0, lane cons = prod = 1, TA stamp 1. So the A8X partition fields, the Mesa restore/eot_resume words and the debug posts are not the cause. `g2ctx`: the same 8 words of the 3D runner context change between 5 ms and the stall in every shot: word 2 0->1, word 3 0->8 (the awaited mask 0x8), word 4 0x10->0, words 6 and 28 0 -> a timestamp, words 7 and 29 0->1, word 26 c0144d00 -> c0144d68 (the microsequence pointer at word 26 = op 0x201, as before). `g2rgn`: **no region-header or TPC word changed** (0 diffs in all shots): the ISP/PM never wrote anything back, consistent with no tile being processed. `g2x4` (RGX, at the stall): 0x210 = c0150000, 0x218 = c0150000, 0x220 = 0x00000040, 0x230 = 0x0f000040, 0x390 = 0, 0x398 = 0, EVENT_STATUS 0x130 = 0x4000 (twice). The TA-side and 3D-side PM context registers point at the same list (0xc0150000); 0x390/0x398 are 0 on both sides. The register read was safe. Remaining candidates: something in the A8X 3D record we cannot guess (tails, other A8X-only words), a non-empty scene, or an input only the TA job provides. The decisive next step is the real 3D record iOS submits on J81.

**Request 56** `to-builder/2026-11-29-j81-research-f3a-g5-1` (filed 2026-11-29 evening, after Martin's go for the download): the A8 vertex-output USC encoders (`g5p_usc.c`, `g5p_usc.h` with `g5p_usc_vout`, `g5p_recipes.c`, 175 KB of MIT source from github.com/OrchardLinux/mesa at 7df85604e5, fetched with `gh api` into the request context only) are now in the context. Asks for the one-triangle G5 payload for our `.gfx`/`g1ta` shot format, the smallest non-empty TA job, the three most likely other A8X-only reasons the ISP launches nothing, and two six-shot batches. Context also carries the batch P log and module h89.

**Request 56 result and batch Q, 2026-11-29 (log `artifacts/live/private/j81-gpu-run-20261129-multi-n`, module h89, six 3D shots on a fresh boot, no hang): NO CHANGE AGAIN.** Request 56 (`research/2026-11-29-j81-request56-g5-result/`): G5 still blocked, now by the A8 vertex fetch (the DDMAD DMA control word, which USC bank the vertex program reads the fetched position from, the VDM draw order); the vertex output words are settled (A8 = A9 form: `1e14`, `1e15 0201 0100`, `1e15 0401 0200`, `5e15 06c1 0300`). A point or sprite is not simpler (no POINT object type). Batch P's `g2x4` 0x210/0x218 = c0150000 is the low half of our free list 0xe1c0150000, i.e. correct; `g2rgn` unchanged says nothing (the ISP only reads region headers and the TPC); ZLS images all 0 are right without a depth attachment. Batch Q (the "all A8 values together" family): Q1 g2c (A8 pixel words + A8 ISP_CTL), Q2 g2all8 (+ A8 TE_PSG 0x22000), Q3 g2b8psg (A8 ISP_CTL + PSG, A9 pixel words), Q4 g3all8 (64x64 twiddled, all A8), Q5 g2-clear32 baseline, Q6 g2all8 + g2x4: **every shot left the target all sentinel** (good 0; sentinel 1024, or 4096 for g3all8), 3D stamps 0/0, the same eight context words change, no region/TPC diff. Q6 `g2x4`: 0x210/0x218 = c0150000, 0x220 = 0x40, 0x230 = 0x0f000040, 0x390/0x398 = 0, **EVENT_STATUS = 0 (not 0x4000)**: with the A8 pixel words the ZLS-finished bit is absent (as g2a found), so those words do change what the ISP does even though nothing finishes. Remaining candidates per the researcher: A8X-only record contents (capture a real iOS 3D record on J81), the pixel back-end power/clock island (unknown bit), and G5 (needs four more Mesa files: `vulkan/pds/pvr_pds.c`, `pvr_arch_g5p_vertex.c`, the file with the VDM_STATE emission, and the g5p vertex-input lowering).

**Request 57** `to-builder/2026-11-29-j81-research-f3a-g5-2` (filed 2026-11-29 evening): after Martin's go, eight more OrchardLinux/mesa files (commit 7df85604e5, 437 KB of MIT source, `gh api` into the request context only): `vulkan/pds/pvr_pds.c`, `vulkan/pvr_arch_g9p_gfx.c` (the A8 is g9p), `pvr_arch_g5p_vertex.c`, `pvr_arch_g5p_vdm.c`, `pvr_g5p_vdm.h`, `pvr_g5p_vertex.h`, `pvr_g5p_vertex_nir.c`, `pvr_g5p_a8_fetch.h`. Asks for the one-triangle G5 payload with source-named words and the `g1ta` module changes, what else a non-empty TA job needs, the pixel back-end power step, and a six-shot triangle batch. Context carries the batch Q log.

## 2026-11-29: request 57 result, G5 built (batch T ready, not run)

Request 57 (`research/2026-11-29-j81-request57-g5-result/`, filed ~19:45, result 19:56): **the A8 runs Orchard's G5P (A9) draw path with the `apple_g4p` feature, not G9P (that is the A10).** G5 = request 45's g2-clear32 (same 32x32 target, TA and 3D records, red background) + **one triangle covering the whole target, drawn green**, with no module change: the VDM stream follows `g5p_cmd_draw()` (VDM_STATE0 `44002f80`/`48002f80`, STATE5 `0x1082`, PPP blocks, INDEX_LIST0 `6e000600`, PPP_CTRL `0x6a0`, STREAM_OUT1 `0x11`); the vertex PDS kick is our J81-tested compute kick without its branch (data `1500 10 80000000 0`, code `f0024001 fc000002 d3000000`; Apple's DDMAD `e0180002 fc00000a` was avoided because its DOUTU operand names c0:1, colliding with the DDMAD base: unresolved); the vertex program loads its own position (130 bytes: `r1 = r0<<3`, `r2 = 0x1C00 + r1`, two U32 loads, vout r4-r7 to slots 0-3), vertex data (-1,-1) (3,-1) (-1,3) f32 at `+0xC00`; fragments reuse the background's programs with a green colour block. Inferred and tested by variants: the vout bank flag (`g5` register form 0x11, `g5t` temp form 0x15), that the PDS temp t0 carries the vertex index, STATE5's unified size. No pixel back-end power step is known (low rank); batch Q's EVENT_STATUS 0 with A8 pixel words confirms those words change the ISP for the worse: G5 keeps the A9 pixel words. Next file if needed: `src/imagination/pds/pdsc*` (the DDMAD/DOUTU operand packing).

Built: blobs `g5`, `g5t`, `g5psg`, `g5all8` (`_spin256prog`, STATE+0 = 1); runner `boot/j81_batch_t.sh SUFFIX` (T1 g2-clear32 control, T2 g5, T3 g5t, T4 g5psg, T5 g5all8, T6 g5 + g2x4 last; kind h = g2ctx twice + g2rgn). Reading T2: region headers changed = the TA binned the primitive; target green = pixel tasks run; headers changed but target sentinel = the ISP has a primitive and still launches no pixel task (evidence for an A8X-only record field: capture an iOS record next). The iPad did not answer a ping at the time of writing; a fresh DFU cycle is needed.

**Dashboard and GPU images together (2026-11-29, h90 + tooling, built, not yet run on the iPad):** the stock `tablet-dashboard` clears the whole screen every 5 s (`\033[H\033[2J`), which erases anything painted. New: `boot/gpu-dashboard.sh` (same text via `tablet-dashboard --once`, redrawn in place in the top 35 rows with clear-to-end-of-line only, no full clear), started by `boot/j81_gpu_run.py --dashboard-top` (env `KEEPDASH=1` in the multi-shot runner; it stops the stock one first); `boot/gpu_show.py LOGDIR` draws the 32x32 render targets of every `v`-kind shot below it (y = 1152, 6x scale, 4/5 targets side by side, white borders, a dark hatch where nothing was written) through `/dev/fb0` with `dd` (aligned 256-byte blocks), so the console's shadow buffer keeps them. Module **h90** (`artifacts/live/gcroot-j81-gpu-h90`, sha256 `09264c3448b6e2e262bf606bb7bb8c6bc6a0fc3625a50799008e618a7ee6f2ac`) = h89 + `g2tgt` (read only: the target words, 8 per call, label mK|); shot kind `v` = h + 128 `g2tgt` calls. `boot/j81_batch_t.sh` now uses h90, kind `v` for T1-T5 and `KEEPDASH=1`. The viewer was tested offline with a synthetic log (hatch, red, green, mixed images render correctly).

**Batch T, 2026-11-29 (module h90, log `artifacts/live/private/j81-gpu-run-20261129-multi-o`, six shots in one fresh boot, no hang, dashboard kept in the top rows by `gpu-dashboard.sh`, targets drawn below it by `gpu_show.py`): THE TRIANGLE CHANGES NOTHING.** T1 g2-clear32 control, T2 g5 (one full-target green triangle, vout register form), T3 g5t (temp form), T4 g5psg, T5 g5all8, T6 g5 + g2x4: every shot left the 32x32 target all sentinel (`g2r`: good 0, sentinel 1024), 3D stamps 0/0, lane consumer = producer = 1, TA stamp 1; **the TA job with the triangle completes exactly like the empty one** (`g1p`: cons/prod 1/1, stamps 1/1), **the tail-pointer-cache non-zero word count (g1p field "tpc nz") is 0 in every shot, triangle or not, and the region-header non-zero count is 0x100 in both**, no `g2rgn` diff, the same eight 3D-runner-context words as always (`g5all8` shows none changed). So no primitive is binned that we can see: the vertex stage (PDS kick, vertex program, fetch) is not producing positions, or the primitive is culled. `g2x4` (T6): 0x210 = 0x218 = c0150000, 0x220 = 0x40, 0x230 = 0x0f000040, 0x390/0x398 = 0, EVENT_STATUS 0x4000. The five targets drawn on the panel below the dashboard are all the dark hatch (never written). Next: a marker store inside the vertex program (did any vertex task run?) and an ALU-only vertex program that avoids the fetch: request 58.

**Request 58** `to-builder/2026-11-29-j81-research-f3a-vertex-1` (filed 2026-11-29 ~20:40, no new downloads): the triangle TA job completes but bins nothing (tpc nz 0, no region/PM change). Asks for a marker store in the vertex program (`g5m`: did any vertex task run, and may a vertex task store at all), an ALU-only vertex program (`g5a`, no fetch), where a binned primitive must show up in readable RAM, a word-by-word comparison of our `g1ta` TA record against Orchard's TA fill (VDM stream pointer/termination in particular), and a six-shot batch. Context: batch T log, module h90 source, request 57's G5 builder.

## 2026-11-29: request 58 result and batch V (module h91, built, not run)

Request 58 (filed ~20:40, result 20:32 by the NAS clock; `research/2026-11-29-j81-request58-vertex-result/`): **the TA allocated nothing**: PM control +0x20 (free pages) is 64 after the TA in every shot, TPC all zero, so no primitive reached tiling; the TA did read our stream (RGX 0x408 = 0x231000). The marker cannot go to the render target (`g2fr` refills it after the TA), so it goes to the compute output page words 1008..1010 (VA 0x203000, mapped in the same VM): `g5m`/`g5am` = r4 = 0x600D7E50 + vertex index stored by the vertex program; markers present = a vertex task ran. `g5a` = ALU-only positions from the vertex index (no fetch, no vertex data: r2 = (i&1)*0x80C00000, r3 = (i>>1)*0x80C00000, x = 0xBF800000 + r2, y = 0xBF800000 + r3, z 0, w 1.0; 194 bytes). **A real gap in our TA record (t1):** W+0x48/+0x50 (VDM_CONTEXT_STATE_BASE 0x428, 0xcc0), W+0x58..0x6c (VDM_CONTEXT_STORE_TASK0-2 0x438/0x440/0x448) and W+0x70..0x84 (RESUME_TASK0-2 0x450/0x458/0x460), W+0x468..0x488 are all 0, where Orchard's `g5p_geom_stream` sets a 0x8000-byte scratch and `{0x24001002, 0x00030005, HALT code, 0, 0x00004820, HALT data}` / `{0x21001002, 0x00030021, ...}`; an empty TA never needed them, a real one may. The stream termination is not the gap. Evidence of binning to read: PM control +0x20/+0x24 (cheapest), the PM pool (non-zero parameter data), TPC, region-header values; the 256 non-zero region-header words are not the module's (it never writes F3_RGN): take a snapshot before the TA.

Module **h91** (`artifacts/live/gcroot-j81-gpu-h91`, sha256 `ceec05cb1df13c6c3cb58d21483539bd1a70e09ef26f4b7e015ab5b608cd8716`) = h90 + `g1mk` (output page words 1008..1015, label mK}), `g1pb` (PM +0x20/+0x24/+0x10, pool nz in 64 KiB, TPC nz, region/TPC diffs against a snapshot taken at the start of `g1ta`, region nz; label mK~), the snapshot (`g1rs`, inside `g1ta`), a 0x8000-byte TA scratch mapped at GPU VA 0x390000 (region 0x188000, zeroed, PT0B, next to c2's 0x380000) and **t1**: with blob flag bit 2 (`J81_FLAGS=4`) `g1ta` writes Orchard's scratch/context words (W+0x48/0x50/0x58..0x84/0x468..0x488, HALT code 0x1490, data 0x1480). New blobs `g5am`, `g5m`, `g5a`, `g5amt`, `g5am_t1` (`_spin256prog`, STATE+0 = 1); shot kind `w` = v + `g1mk` + `g1pb`; `boot/j81_batch_v.sh SUFFIX`: V1 g5am, V2 g5m, V3 g5a, V4 g5amt, V5 g5am_t1, V6 g2-clear32 control last; dashboard kept in the top rows, targets drawn with `boot/gpu_show.py`.

## 2026-11-29 batch V (module h91, log j81-gpu-run-20261129-multi-p)
Result: VERTEX TASKS RUN. Markers 0x600D7E50..52 at compute output words 1008..1010 present in V1 g5am, V2 g5m, V4 g5amt, V5 g5am_t1; absent in V3 g5a (no marker program, expected) and V6 control.
Binning still nothing: PM +0x20 = 0x40 (64 free pages), +0x24 = 0x3f, TPC nz = 0 in every shot. Only V4 (temp-form flag) showed pool nz = 0x15 (21 words changed in the 64 KiB pool) - lead.
t1 (TA scratch/context words) made no difference to binning. Region diff 0x100 is the same in all shots (incl. control).
Conclusion: the vertex shader executes, the tile accelerator consumes its output without allocating a page: next suspects are the vertex output/position format (V4's temp flag touched the pool), the TA primitive-block/region setup, or clip/cull rejecting the triangle.

## 2026-11-29 request 59 (binning) result and batch W (module h92)
Result in `research/2026-11-29-j81-request59-binning-result/`: the temp-form vout (0x15) is the one the TA takes (only V4 changed the pool, 21 words, TA's own); PM +0x20/+0x24 not live; TPC tile 0 and region header words 0-7 plus a pool dump are the new observables; candidates for the drop: clipping (g5amt's triangle reaches 3.0), z = 0 on the near plane, A8 TE_PSG with the temp form, wrong position layout. New payloads g5i (inside, z .5), g5f (full, z .5), g5iz (inside, z 0), g5ipsg, g5iall8.
Module **h92** (`artifacts/live/gcroot-j81-gpu-h92`, sha256 `2cfd047fb08a7385706df4a5306da636777c5d9a6cf210c3392382ef4dbc5d1a`) = h91 + `g1pd` (4 non-zero pool words as offset,value per call, label mPD) + `g1rd` (RGN and TPC words 4n..4n+3 per call, label mRD). Shot kind `y` = w + g1pd x12 + g1rd x4. `boot/j81_batch_w.sh SUFFIX`: W1 g5amt, W2 g5i, W3 g5f, W4 g5iz, W5 g5ipsg, W6 g5iall8.

## 2026-11-29 batch W (module h92, log j81-gpu-run-20261129-multi-u, check output research/2026-11-29-j81-request59-batchW-check.txt)
Note: Python got "No route to host" to the iPad console for ~1 h after load_m1n1 (macOS Local Network permission suspected; nc/perl worked); after the user re-toggled it, the same boot ran the batch (suffix u).
Results (all six shots, kind y, STATE+0 = 1): vertex markers present in every shot. **Nothing binned in any variant**: TPC words 0..15 all zero, region header words 0..15 identical to the empty-TA values (0x90,0x6000,0x600000,0x70000000,... same in every shot), PM +0x20 = 0x40. Target not rendered.
**The TA writes a fixed 21-word pool structure in every shot, inside/full, z .5/0, PSG/all8 alike**: 0x0000 0113f001, 0x0004 8, 0x1000 08011001, 0x5000 1, 0x5004 80000000, 0x5008 1, 0x500c 84000000, 0x6000 0110c001, 0x6004 8, 0x6008 0110b001, 0x600c 8, 0x6010 0110a001, 0x6014 8, 0x6018 01109001, 0x601c 8, 0x7000 01106001, 0x7004 8, 0x8000 08011071, 0xc000 2c170000 (full triangle g5amt/g5f) or 2c070000 (inside g5i/g5iz/g5ipsg/g5iall8), 0xc004 9, 0xc008 c0000000. Only 0xc000 depends on the geometry (bit 20): the TA saw the triangle size. Clipping, near plane, PSG and the all-A8 values are ruled out as the cause of the drop.

## 2026-11-29 request 60 (link) result and batch Y (module h93)
Result in `research/2026-11-29-j81-request60-link-result/`: the pool words decode to a complete binned triangle: pool+0xc000 is a tile control stream (PRIMITIVE_FORMAT 2c170000 = cs_prim_total 2 for the full triangle, 2c070000 = 0 for the inside one; PRIMITIVE_BASE 9; TERMINATE c0000000); pool+0x0/0x6000.. are PM virtual-heap page-table entries (first entry page ..10C = pool+0xc000), allocated from our free list top. Region headers are 5-byte entries (flag byte + 4-byte pointer; entry 0 flag 0x90, others 0x60/0x70, pointer 0 = virtual page 0 = the control stream); the TPC staying 0 is expected for one primitive. So the TA does bin; the blocker is the 3D side. Leading suspect (rank 1): the PM wrote its page table into the pool, not into our aux tables (scene record +0xa0/a8/b0 point to the aux pages at VA 0x1_01000000), so the 3D's PM may look up the wrong tables.
Module **h93** (`artifacts/live/gcroot-j81-gpu-h93`, sha256 `348aba2c76dff7a7bf95062febb52878f941f895e5171268a6db600064dc9b82`) = h92 + `g1ax` (aux page nz counts, scene record PM+0x80..0xbc, label mAX), `g1rg` (region-array flag bytes, label mRG), `g1pd` scan range 256 KiB. Shot kind `z` = y + g1ax x3 + g1rg x8 (g1pd x16). `boot/j81_batch_y.sh SUFFIX`: Y1 g2dbg (empty), Y2 g5i, Y3 g5f, Y4 g5i, Y5 g5i + g2x4 (kind x), Y6 g2dbg.

## 2026-11-29 batch Y (module h93, log j81-gpu-run-20261129-multi-v, check output research/2026-11-29-j81-request60-batchY-check.txt)
(The iPad took ~3 min to enumerate USB after load_m1n1 this time; Python console connection fine this boot.)
- **Region entry 0 flag byte: 0xb0 (empty TA) -> 0x90 (g5i, g5f)**: bit 0x20 cleared. All other entries unchanged (0x60/0x70). Tile 0 is marked non-empty by a triangle. Same for inside and full triangle.
- **The PM does use our aux tables**: aux page 0 non-zero words 0x22 (empty) -> 0x28 (+6), aux page 4 0 -> 2 non-zero words; scene record +0xb0 gets a page-table entry 01108001 (+8) that the empty TA does not write. So the PM maps its page table partly into the aux pages, partly into the pool: request 60's "rank 1" suspect is not the blocker.
- **Pool, empty TA baseline (shots 1, 6)**: 35 words: 0x19000..0x1907c 16 page entries (0111f001 .. 0110d001, each + 8), 0x1a000 01119001 +8, 0x1b000 080111a1. With a triangle (g5i/g5f) the same + the 21 words of request 59 + **0x1f000 7f000000, 0x1f008 00001000, 0x1f00c 00001040, 0x1f010 00800000, 0x1f014 00001490, 0x1f01c 00001440, 0x1f020 00800000, 0x1f024 03c40000** (the scan stops at 64 pairs, so more may follow). 0x1f000.. looks like a TA/VDM context-store block (1490 and 1440 match firmware halt/data addresses).
- **g2x4 after the 3D (Y5, g5i)**: 0x210 = 0x218 = c0150000, 0x220 = 0x40, **0x230 = 0x0a800040 (was 0x0f000040 with the empty TA, request 56 T6)**, 0x390 = 0, **0x398 = 0x0000000c (was 0)**, 0x130 = 0. The 3D-side PM state differs with a real scene. Target still blank, 3D still parks (g2r sentinel only).

## 2026-11-30 results of requests 61-64 (copies: research/2026-11-29-request6x-{3dpm,usermode,fence,linuxpath}-result/)
- **61 (3dpm)**: the 0x1f000 block is the triangle's primitive block (our own PPP words copied by the TA: PDS base 0x1000, code base 0x1040, varying base 0x1490, uniform 0x1440, ISPA 0x03c40000; 7f000000 = block header), not a context store; the pool holds two PM page trees (V: primitive blocks, root S record +0x10; C: control streams, root +0x30); correction: "aux page 4" was actually S record +0x80.. (PM control), only aux page 0 changes. PM 0x230 = 0x0a800040 (64 pages, top 42: 18 more pages used than the empty TA), 0x398 = 0xc unknown (count to free at end of render?); neither is a flag we must set. The 3D record matches the 19H394 loader (A9 form) except two zero fields: **W+0x60 ISP scissor-table base (RGX 0xfb0) and W+0x68 depth-bias-table base (0xfb8)**, which the triangle's ISPDBSC selects entry 0 of. Payloads g5isd (g5i + W+0x60/0x68 = 0x231C00/0x231C40) and g2sd (empty clear, same). Module h94 = h93 + g1pf (primitive block pool+0x1f000, 8 words/call, label mPF, m2sel 77).
- **62 (usermode)**: the A8X pixel words are computed in the AGXG4G kext (HAL vtable slot 0x1a0 at 0xfffffff0066980d4), not user mode. Apple's consistent set for a 1x width-2 clear: **W+0x3c0 ISP_CTL = 0x0003700f, W+0x3c4 (RGX 0x4070) = 0x1fc, W+0x3c8 (RGX 0xfd8) = 4 (3 for f=5), W+0x118..0x150 (0xe080) left untouched/zero**. Our eight 0x3c3 partition words are a value Apple never produces; the TA 0xe030 array question is closed (0 = no instance memory). No earlier shot had Apple's combination (g2c had 0xfd8 = 0, g2a 1fc with the A9 ISP_CTL, g2q4 4 with 0x408). No PIXELBE_END_RENDER flag is written by any driver (mask 0x8 is the firmware's own event). Needs later: the 19H394 iPad5,3 dyld shared cache (AGXMetalA8X) for C values; recipe t5-recipe.md. Payloads g2k, g5ik, g2k3, g2kq, g2k9.
- **63 (fence)**: the finish op's preamble (0x800086f0) stops the compute DM (RGX 0x688 = 4, spin on bit 2), fences MCU, flushes SLC; nothing waits for the USC. COMPUTE_FINISHED = end of CDM issue, not of work; 639 ticks = the firmware's own path time. **Proposed fix W1: a register-poll op `{0x0000800a, 0x00000400, 0}` (reg 0x0008 CLK_STATUS bit 10 USC_RUNNING must be 0) inserted after the 0x4a0 poll**: no per-kernel N, any length; risk: spin without timeout, hence read-only CLK_STATUS samples first (g3clk). Needs a module change (batch Z of request 63, see t4/t5 there).
- **64 (linuxpath)**: Orchard already has the A8 path our module reimplements; the 19H394 blocker is the firmware layout (INIT -0x24, PLATFORM +0x2f0/+0x2f8/+0x300, CONTROL tag ptrs +0x1044/+0x1048, POLICY 0x938, A9 record forms 0x290/0x560); proposed one `struct t7000_fw_layout` table keyed on the LDR SHA-256; patch series, dtsi and test plan in the result.
- **Run plan**: module h94 (`artifacts/live/gcroot-j81-gpu-h94`, sha256 89b24c33ab3af8ed7fd7cb94fdc2995c82e80a9fe3918dca7236ac5c550b39cc); `boot/j81_batch_zk.sh SUFFIX`: ZK1 g2k, ZK2 g5ik, ZK3 g5iskd (triangle + Apple pixel words + table bases, our merge), ZK4 g2skd (empty + both), ZK5 g2k3, ZK6 g2dbg control. `boot/j81_batch_z.sh` (request 61's own batch: g5i dumps, g5isd, g2sd, ...) kept for later. New shot kind u (= z + g1pf x8 + g1ax x3 after the 3D).

## 2026-11-30: Orchard overlap check and the debug-marks layer (module h95)

- **Overlap with Orchard (request 64, re-checked against the clone at `~/Work/Sandbox/orchardlinux/orchard`):** Orchard main carries `drm/imagination: Support the Apple A10 (T8010) GPU` (`pvr_apple*.c`) and the A8/A9 `t7000_*`/`s8003_*` paths. Our module re-implements PMGR/bridges/boot/rings/compute-kick (production candidates about 1575 lines, about 600 real logic) that Orchard already has hooks for. What is new here and not in Orchard: the 66 bridge stores re-applied per power-on, core revision 7.5, `dwi` always-on, the 64-bit SLC word, core memory in the firmware image, the 19H394 firmware layout, and everything 3D-related. Plan stands: no new driver, a `t7000_fw_layout` table on Orchard's path (research/2026-11-29-request6x-linuxpath-result/t4-patch-series.md); the module stays the experiment vehicle only (~2700 experiment-only lines).
- **Debug squares were overwritten by the dashboard:** the module's breadcrumbs write the physical framebuffer, which fbcon repaints. Fixed as a separate layer, like the 3D targets: the module records `crumb_last` (highest mark since the last clear; status line field) and `boot/gpu_show.py` draws N white squares through `/dev/fb0` in their own band (y = 1152 + target height + 24; `--marks N`, default read from sysfs; `--marks-only` skips the targets). The physical crumbs remain for hang cases. Module h95 sha256 `15f8785726280239c5f56ec27d79c9b404bb08b16d0275ed6ea07241696d6e96`; batches Z and ZK now point at h95. Not yet run on hardware.

### Batch ZK result (module h95, run `j81-gpu-run-20261129-multi-w`, 2026-11-30 07:52, check in `2026-11-30-j81-batchZK-check.txt`)

Negative. In all six shots (g2k, g5ik, g5iskd, g2skd, g2k3, g2dbg control) the target stays untouched (g2r: good 0, sentinel 0x400, first word 0xdead0001), the 3D parks exactly as in the control (g2ctx: the same 8 words change, 26: c0144d00→c0144d68; the only differing words are the timestamp in 6/28), and g2fr is identical. Vertex markers appear only in the triangle shots (g5ik, g5iskd), as before. So Apple's A8X pixel words (0x0003700f / 0x1fc / 0xfd8 = 4 or 3 / 0xe080 = 0) and the scissor/depth-bias table bases (W+0x60/+0x68) make **no observable difference**; they are ruled out as the cause of the parked 3D job. Open: the flag 0x8 that microsequence word 26 awaits.

### Batch Z result (module h95, run `j81-gpu-run-20261129-multi-y`, 2026-11-30 08:10, check `2026-11-30-j81-batchZ-check.txt`)

Ran after an aborted attempt (`-x`: a second fresh batch on a boot that had already run ZK; the iPad rebooted into iPadOS right after the watchdog armed, before any step. Rule: one fresh batch per DFU boot). All six shots: target untouched (g2r good 0, sentinel 0x400), 3D parked. Triangle shots (g5i, g5isd) show the vertex markers. g1pf in the triangle shot (u): block 0x1f000 = `7f000000 0 1000 1040 00800000 1490 0 1440 | 00800000 03c40000 003e0f00 0e000000 00200800 00090090 200 00424140 | 10180800 10180800 3f000000 24`, i.e. our PPP words as decoded in request 61; the empty-clear control has an all-zero block (nothing binned). g1ax after the 3D: aux nz count 0x28 (triangle) vs 0x22 (control); S record words differ (call 1: triangle `2,0,9,0,0111b001,8`, control `0,0,3,0,0111b001,8`). No pixel task, no write to the target, same as before. Files: `2026-11-30-j81-batchZ-check.txt`.

Request 65 filed 2026-11-30 (`to-builder/2026-11-30-j81-research-f3a-pixelflag-1`): what raises event flag 0x8 that the 3D microsequence waits for, preconditions the producer checks, why no pixel task launches, five ranked experiments, user-mode driver pointers. Context: notes through batch Z, module h95 source.

## 2026-11-30: request 65 result, researcher proposal, module h96, batch CK, request 66

- **Request 65 result** (`2026-11-30-j81-f3a-pixelflag-1-result`, copied to `research/2026-11-30-request65-pixelflag-result` is pending; read in the mailbox): flag 0x8 = EVENT_STATUS bit 3 (PIXELBE_END_RENDER), raised only by the GPU interrupt handler (fw 0x80009970 ORs status & 0x83ec into pending +0x2bc); no firmware path sets it. The 3D start passes every check and writes RGX 0xf00 = 1 (the ISP kick); the stall is inside the GPU between the ISP kick and the pixel back end. Skip path: `[W+0x878]` != 0 → RGX 0x130 = 0x4008 (the two events the 3D wait consumes) instead of the kick. Ranked experiments: 1 skip-kick, 2/3 event records, 4 one EVENT_STATUS read at 1 ms, 5 offline kext trace of who sets `W+0x878/0x7f0/0x7f4/0x6d8`.
- **Proposal** (`2026-11-30-j81-proposal-clock-capture`): batch CK (clock registers at the stall) and capture from iPadOS (stage 1 planned panic at the AGXG4G 3D doorbell `0xfffffff006690ffc`, stage 2 passive hook for the real 3D record, stage 3 GPUCapture.app, stage 4 replay and bisect). Approved by Martin 2026-11-30.
- **Module h96** (sha256 `00fe2fa1fc9c35f2b634f2600f257222c5a591296ce664445b1476d9f1a2db69`, gcroot `artifacts/live/gcroot-j81-gpu-h96`): blob flag bit 5 = skip-kick (`W+0x878` = 1 in `f3_g2fr`); step `g3clk` (one safe-list register per call: CLK_STATUS 0x0008, CLK_CTRL 0x0000/0x0004, SIDEKICK_IDLE 0x03c8; label mCK). Runner kind `k` = `u` + g3clk ×4 before the kick and ×4 at the stall. **Batch CK** `boot/j81_batch_ck.sh`: g2dbg, g5i, g2dbgsk, g2dbg, g5isk, g2dbg (sk blobs = copies of g2dbg/g5i with blob flags word +0x3f0 = 0x20). Not yet run.
- **Request 66** filed (`to-builder/2026-11-30-j81-research-f3a-iosprobe-1`): write the iPadOS stage 1/2 probes as reviewed offline code, replay plan, cheaper capture routes.

### Batch CK result (module h96, run `j81-gpu-run-20261129-multi-ck1`, 2026-11-30 08:47, check `2026-11-30-j81-batchCK-check.txt`)

Fresh DFU boot, all six shots completed. Same stall in all (target untouched, g2ctx 26: c0144d00→c0144d68, parked).
- **CLK_STATUS (0x0008)**: before the kick 0x00600000 (idle) in every shot (0x00600100 in the triangle shot: SLC clocked after the TA); **at the stall 0x00600001 or 0x00600101: ISP_RUNNING = 1**, SLC sometimes 1; TSP, USC, PBE, IPP, PDS, TE all 0. So the ISP is clocked and busy (or at least clocked) after the kick; nothing downstream runs. No unit besides the ISP and SLC is ever clocked.
- **CLK_CTRL (0x0000/0x0004)**: lo `0x2a2aaaaa`, hi `0xa02aaa00`, identical in all shots and before/after the kick. Decoded with the upstream layout: ISP, TSP, TE, GPP, PM, VDM, PDS, UVS, SLC, TLA, USC, TPU, MCU all **AUTO (2)**; BIF, BIF_SIDEKICK, SIDEKICK, CDM, MCU_L1, PBE, USCS AUTO. **OFF (0): hi bits 0..7 (MCU_FBTC and neighbours), and the pairs at bits 54-59 (FB_TLCACHE, FBDC, FBC).** IPP and BIF_TEXAS (60..63) AUTO. So ISP/TSP/PBE are not clock-gated OFF; the three frame-buffer cache/compression units are OFF in our boot. Whether Apple has them AUTO is the stage-1 question (needs the exact 19H394 bit layout of the hi word; decode here relies on the researcher's table).
- **SIDEKICK_IDLE (0x03c8)**: 0x6a or 0x7a (bit 4 varies): MMU idle (bit 5 = 1) at the stall, so no translation in flight: the ISP is not stuck on a page-table walk.
- **Skip-kick** (shots 3 and 5, blob flag 0x20): no change: still parked at word 26, ISP_RUNNING still 1 at the stall, target untouched. Either the skip branch writes RGX 0x130 = 0x4008 and that does not raise the events (request 65's open question), or the branch was not taken (we have not verified W+0x878 reached the firmware). Not decisive.
- **Reading:** the ISP runs after the kick and never completes, with the MMU idle and no downstream unit clocked. Candidates: the ISP waits for tiles/macrotile data it never gets, or waits on the three OFF cache units. Next: Apple's CLK_CTRL (stage 1) and a check that the skip word reaches the record.

### Module h97 and batch CK2 (CLK_CTRL write, approved by Martin 2026-11-30)

Module h97 (sha256 `f23a45e89ed23689addff6b93944ca0f923da2827646e6320178b786b2489f66`, gcroot `gcroot-j81-gpu-h97`): step `g3clkw` = one store to RGX 0x0004 (CLK_CTRL hi) that only ORs AUTO (0b10) into fields that read OFF in batch CK: variant A (blob flag bit 6 clear) hi |= 0x0a800000 (bits 54..59: FB_TLCACHE, FBDC, FBC; 0xa02aaa00 → 0xaaaaaa00), variant B (flag 0x40) also hi |= 0xaa (bits 32..39; → 0xaaaaaaaa); read-back logged (label mCW). Runner kind `l` = k + g3clkw + 4 clock reads before the kick. Batch CK2 `boot/j81_batch_ck2.sh`: g2dbg A, g5i A, g2dbgB, g5iB, g2dbgBsk (B + skip-kick), g2dbg control (kind k, no write). Not yet run.

### Batch CK2 result (module h97, run `j81-gpu-run-20261129-multi-ck2`, 2026-11-30 10:45, check `2026-11-30-j81-batchCK2-check.txt`)

Negative, and informative. The CLK_CTRL hi store **did not take**: in all five write shots `g3clkw` logs before = `0xa02aaa00`, written = `0xaaaaaa00`, **read-back = `0xa02aaa00`** (unchanged), and the four reads before the kick still show lo `0x2a2aaaaa`, hi `0xa02aaa00`. So bits 54..59 (and 32..39) are not host-writable here (read-only status-like fields, or the firmware/hardware owns CLK_CTRL). The 3D parks exactly as before in every shot (target untouched, g2ctx 26: c0144d00→c0144d68), the skip-kick shot too. The "written" value in the variant-B shots was also `0xaaaaaa00`, so the blob flag bit 6 did not reach the module (flags word read differently from bit 5?) — moot, since the write is ignored. No hang, no side effects. **Conclusion:** the three OFF-reading fields cannot be turned on from the host, so they are not the lever; Apple's value for CLK_CTRL (stage 1) would say whether they differ at all. Kept as an open comparison.

### Request 66 result (iPadOS probes), received 2026-11-30

`research/2026-11-30-request66-iosprobe-result/`, probe copied to `research/probes/j81-agx-3dkick/`. Stage 1 = one-word patch at unslid `0xfffffff006690ff8` (`mov w9,#0x11` → `b cave`, signature unique in the 19H394 kernelcache), a 30-word read-only cave (R0+0x0/4/8/c/0x3c8/0x130, the ring entry, channel block words) ending in a planned fault; the doorbell is never rung. Stage 2 = a second planned panic carrying the 3D record (0x8c0), microsequence (0x180), command (0x40), PM control + S record (0x200) as hex (~5.8 KiB; panicString truncation unknown; depends on stage 1's pointer check). Stage 3 (GPUCapture.app) feasible but never sees the firmware record. No kext boot-arg dumps commands (50 `gpu_`/`agx_` args checked). Verified here: native arm64 host test PASS (30 cave words), `test_cave_contract.py` PASS, `decode_panic.py --self-test` PASS. **Not done before a run:** Pongo-environment build, native KPF harness (accept 19H394; refuse wrong UUID/missing/duplicate site/19H422), independent review of cave and component. Run needs Martin's go and a DFU boot (palera1n `--rootless --override-kpf`, then `idevicecrashreport`).

## iPadOS stage 1 probe: first run, inconclusive (2026-11-30)

Two `idevicecrashreport` pulls and a full `log collect --device` archive
(private, `artifacts/live/private/j81-ios-agx-3dkick-01/logarchive.logarchive`)
show no panic report, no `J81_AGX3DKICK` line and no panic string for the
probe run. The archive holds one boot since 08:01 (system boot 11:08:39,
GPU firmware booted, AGXk reports `release`, the device still logging at
14:05, PMU fault data: panic count 0, unexpected reset count 4, wdog).
So either the patch was never applied (no `EMIT/PATCH` line was captured
from palera1n either), or it applied and no 3D job reached the patched
site before the boot ended. Not a negative result for the method.
Next: rerun with palera1n output captured to a file, check the KPF
receipt first, and force GPU work (a Metal app) after unlock.

### Stage 1 probe run 3 (2026-11-30 14:15) and offline checks

palera1n (output kept in `artifacts/live/private/j81-ios-agx-3dkick-run3.log`)
stalled at "Booting PongoOS" once, then on rerun uploaded 128248 bytes as the
KPF (equal to the probe module size, SHA-256 verified ba908e25...) and printed
"Booting Kernel...". No `J81_AGX3DKICK` line in the output (PongoOS output is
not shown by palera1n, so this is not evidence either way). The iPad restarted
by itself about a minute after boot, before Maps was opened: a
`forceReset-full` report 14:16:34 with panic string `btn_rst`, kernel UUID
CC26BE6A, no `brk 0x3d00`, no far 0x3d00, patch site (slide 0xb400000 ->
0xfffffff012090ff8) not in the backtrace. Same report type as 11-20 and 11-25.
A later boot with Maps 3D buildings open produced no panic. Offline: the
module bytes uploaded match the harness-tested module; the harness cannot dump
the patched kernel, so "patched word is b cave" is still checked only by
test_cave_contract.py. Conclusion: cause of the restart unknown, probe not
shown to fire. Next: add a visible marker to the probe (a log string like the
earlier J1) so firing can be confirmed without a panic.

### Stage 1 probe with K1 marker (built 2026-11-30)

Same stage 1 module plus a second component (`j81_argument_k1.c`, the J1
startup-log marker with string `K1`: replaces two instructions at the AGXG4G
log-argument site, guarded by the same UUID/version/unique-match checks).
Harness on the retained 19H394 kernel: `J81_AGX3DKICK_EMIT prepared=1`,
`PATCH applied=1`, `J81_K1_CHECK uuid=1 count=1 approved=1`,
`J81_K1_PATCH applied=1`; kernel hash unchanged. Private module
`artifacts/live/private/j81-ios-agx-3dkick-k1/agx-3dkick-panic-k1` (see
SHA256SUMS there). Read the result from the boot log archive: the line
`AGXk: Starting GPU driver. Available features: K1` shows the KPF ran
(then check the probe patch separately: panic report or none).

### K1 probe run 4 (2026-11-30 14:28): marker absent

palera1n printed "Booting Kernel..." at 14:28:12 (after one PongoOS stall,
rerun). Opened Maps with 3D buildings: no panic, no reboot. Log archive
(`artifacts/live/private/j81-ios-agx-3dkick-04`): boot 14:28:49, AGXk startup
line reads `Available features: release` (not `K1`), GPU firmware booted
normally, PMU fault data panic count 1 / unexpected resets 1 / wdog (history
of the earlier boot). So the combined module's patches did not take effect
on the device although the host harness applied both. The earlier J1 module
did work through the same palera1n flow. Next: bisect on the device with a
K1-only module (same component, capture removed) to separate "module not run /
component broke" from "capture component prevents the finish phase".

K1-only module built (capture component removed from `kpf_components[]`,
no `J81_AGX3DKICK_DEVICE_BUILD`): `artifacts/live/private/j81-ios-agx-3dkick-k1only/k1-only`,
SHA-256 745d3e98710af2926e2cf9688e56463a011aa05711f2e5ac2c4ddf5aef4f6ae4.
Device run pending.

### K1-only run 5 (2026-11-30 14:48): marker present

Archive `artifacts/live/private/j81-ios-agx-3dkick-05`: boot 14:48:17, AGXk
startup line `Available features: K1`. So the K1 component works on the device
through palera1n; the failure in run 4 comes from the combined module (capture
component first, K1 second). Mach-O layout of both modules is the same shape
(no load problem visible). Built bisect step 2: combined module with K1 first,
capture second: `artifacts/live/private/j81-ios-agx-3dkick-k1first/k1-first`,
SHA-256 00a77e34d0400783978eec66661e6d29adcbce18c6ae6d71cbdda0f4fba1b551;
harness on the retained kernel: EMIT prepared=1, K1 applied=1, AGX3DKICK
PATCH applied=1. Device run pending: K1 in the log means K1 survives the
capture component; Maps 3D then shows whether the capture fires.

### K1-first run 6 (2026-11-30 14:55): marker absent again

Archive `artifacts/live/private/j81-ios-agx-3dkick-06`: boot after palera1n,
`Available features: release`, PMU unexpected reset count 3, boot app hash 0.
So K1 is lost with the capture component present in either component order,
while K1 alone works (run 5). Next bisect: `j81-ios-agx-3dkick-k1emit/k1-emit`
= K1 first + capture component built WITHOUT `J81_AGX3DKICK_DEVICE_BUILD`
(shellcode emitted, kernel site not patched). K1 present there means the
site patch write is what breaks the boot's patchset; K1 absent means the
emit/shellcode area step.

### K1+emit-only run 7 (2026-11-30 15:20): marker present

Archive `artifacts/live/private/j81-ios-agx-3dkick-07`: `Available features: K1`
with the capture component's shellcode emitted but its kernel-site patch not
written; PMU panic count 0. So emit is harmless and the K1 loss in runs 4 and
6 comes with the site patch written (runs 3/4/6 each show PMU panic count 1
and boot app hash 0 or no palera1n boot in the log). The four
`forceReset-full-2026-11-30-*` reports (14:16, 14:28, 14:48, 14:55) are all
`btn_rst` at uptimes of 11109 s, 596 s, 1123 s and 339 s: they are the
button resets used to re-enter DFU, not probe faults (no brk/far 0x3d00).
Reading: with the probe site patched the patched boot dies before it logs
and no panic report is stored. Next: boot the armed module with palera1n
`-V` (verbose boot) and photograph the iPad screen: a kernel data abort
prints far and x0..x28 on the console.

### Armed K1-first module, verbose boot (run 8, 2026-11-30 15:29): iPad reaches userland, then restarts

Three phone photos of the iPad console (`-V`, not saved in the repo; they show
only ordinary boot output): kernel 21.6 (kbase 0xfffffff013204000, kslide
0xc200000), fakedyld/payload set-up, APFS mounts, keybag, HID, OSCAR sensor
driver up (`bootUpTime=57`). No panic text on screen in any photo; the iPad
then restarted by itself. So the armed probe does not kill the boot early:
the patched kernel runs to userland (about 60 s) and a reset follows,
consistent with the probe firing at the first 3D doorbell (SpringBoard/
backboardd), with the panic text not on screen long enough to photograph and
no paniclog saved (earlier reports: PANICLOG not written, wdog fault). The
K1 line is missing from that boot's archive because the boot's unified log
was lost with the reset, not because the patch phase failed.
Next: repeat with a phone video of the screen from 45 s after
"Booting Kernel" until the restart, step through frames for any panic text.

### Run 9/10 (2026-11-30 15:41, verbose boot with video attempt): same stop point

Phone photos again (not stored): the console ends at the same line as run 8,
`OSCAR: Heap size=19312` (OSCAR bootUpTime 52 s), then the iPad restarts. No
panic text on screen: production iOS kernels do not draw panic output on the
verbose console, so screen capture cannot deliver x0..x17. The stop point is
the same in two runs, so the event is deterministic (first 3D doorbell, or a
hang) rather than a timing artefact.
Plan (stage 2 variant): replace the planned fault with a printing cave that
saves registers, calls the kernel's own console printf (`kprintf`/`printf`,
address located offline in the retained 19H394 kernel) with the register
values and a format string held in the cave, restores everything and falls
through to the displaced `mov w9,#0x11` so the kernel continues. The verbose
console then shows CLK_CTRL/CLK_STATUS etc. on screen to photograph, and the
iPad is not reset. Needs the same harness plus independent review before a
device run.

### Run 10 video (IMG_5121, 88 s, user's Downloads; not stored in repo)

Last 8 s: the console is frozen on the same text (`OSCAR: Heap size=19312`
is the last line) for about 6 s, then the screen goes black. No panic text.
Frozen console then reset = a CPU hang followed by a watchdog reset, not a
panic. New reading: the stage 1 probe fires at the first 3D doorbell and hangs
on one of its six RGX reads (CLK_CTRL +0x0/+0x4, CLK_STATUS +0x8/+0xc,
SIDEKICK_IDLE +0x3c8, EVENT_STATUS +0x130); the planned fault is never
reached. Not yet shown which read, or that it is a read at all.
Plan: printing cave that prints a marker after each read via the kernel
console printf, so the last line on the verbose console names the read that hung.

### Printing cave built (stage 1b), 2026-11-30

See `research/probes/j81-agx-3dkick/README.md` (Stage 1b). Module (K1 marker first,
then the printing cave): `artifacts/live/private/j81-ios-agx-3dkick-print/k1-print`,
SHA-256 in the SHA256SUMS next to it. Not yet run on the iPad. An independent
review of the cave is outstanding (earlier probes required one).

### Run 11 (2026-11-30 15:52): printing cave crashed PongoOS, slide bug found and fixed

A phone photo of the iPad (not stored) shows PongoOS' own panic screen after
the KPF "Found ..." lines: `panic: caught sync exception with interrupts held`,
FAR 0x00000003ee6d66d4, x21 = 0xfffffff0076d66d4 (the unslid IOLog VA from my
component), ELR in PongoOS (0x10001a218). Cause: `xnu_va_to_ptr()` takes the
live (slid) VA; the kernel slide here is 0xc200000 (kbase 0xfffffff013204000),
so the unslid constant gave an unmapped pointer that the prologue check then
dereferenced. The host harness has slide 0, which is why it passed. Fix:
`iolog_va = IOLOG_VA + xnu_slide_value(kernel)` for both the pointer and the
branch target. Rebuilt; harness unchanged (slide 0). New module
`artifacts/live/private/j81-ios-agx-3dkick-print2/k1-print2`
(SHA256SUMS next to it). Lesson: a PongoOS-phase exception shows on the iPad
screen in `-V` boot; the host harness cannot catch slide-dependent code.

### Run 12 (2026-11-30 15:55): printing cave reached; first RGX read hangs

Phone photos of the verbose console with `k1-print2`: the kernel booted to
userland (OSCAR `Heap size=19312`), then the last two console lines are
`J81R pre 0` and `J81R pre 1`, then nothing (and the reset ~6 s later). So:
the patched site IS reached at the first 3D doorbell, IOLog works from that
context, and the CPU stops at the first read, R0+0x0 (CLK_CTRL low), which is
the first instruction after `pre 1`. Either that read hangs the bus (GPU
register block gated or unpowered at this point on iPadOS) or R0 is not what
the static decode says (a data abort with no panic text on the production
console would look the same). Stage 1 never got past this read, which
explains runs 8-10 as well.
v3 cave: after `pre 0` it prints R0 and PAR_EL1 from `AT S1E1R` on R0 (no
access to R0): PAR bit 0 = 0 means mapped, 1 = translation fault, attribute
bits show device vs normal memory. Module `j81-ios-agx-3dkick-print3/k1-print3`.
Host test: PASS (9 IOLog calls, 105 cave words). Harness unchanged.

### Run 13 (2026-11-30 16:02): R0 is mapped device memory at the GPU core; the first read still hangs

Phone photos of the console with `k1-print3`: `J81R pre 0`, `J81R r0 <ptr> par 201000b00`,
`J81R pre 1`, then the freeze/reset. PAR_EL1 = 0x201000b00: F=0 (translation
succeeded), PA[47:12] = 0x201000 so R0 maps physical 0x201000000 (the Rogue
core, as in the DT `reg[0]`), ATTR = 0x00 (Device-nGnRnE), NS=1, SH outer. So
R0 is the GPU core register page, correctly mapped, and the read of R0+0x0
(CLK_CTRL low) at the first 3D doorbell does not complete (bus hang or an
SError with no console text). With the GPU domain up that read works on
Linux, so on iPadOS the domain may be off at that moment, or reads of +0x0
are special. Not yet separated.
v4 cave: reads in the order +0x20 (CORE_REVISION), +0x130, +0x3c8, +0x8, +0xc,
+0x4, +0x0, each as `J81R rd N +off` before and `J81R = value` after, so the
console names the first offset that hangs and shows every value that returned.
Module `j81-ios-agx-3dkick-print4/k1-print4`; host test PASS (16 IOLog calls,
132 cave words).

### Run 14 (2026-11-30 16:18): even the core-ID read (+0x20) never completes

Phone photos of the console with `k1-print4` (boot 16:18:53): `J81R pre 0`,
`J81R r0 <ptr> par 201000b00`, `J81R rd 1 +20` and nothing after it. So the
very first read, R0+0x20 (the core-ID register), does not complete at the
first 3D doorbell, before the doorbell store. That is exactly the signature
of the 2026-11-21 finding (GPU core-ID read hangs when the `dwi` PMGR domain
0x20e020120 is off; see `research/2026-11-21-j81-dwi-gpu-core-id-summary.md`).
Reading: at the first doorbell the core is not powered/clocked and not
readable. The stock path only writes (the +0xb00 store), so it never notices.
Not yet shown: whether the store itself wakes the core (a hardware auto-wake)
or the kext powers it earlier and something else is different here.
Also confirmed: `_IOLog` is a kernel symbol at 0xfffffff0076d66d4 (nm).
v5 cave: performs the doorbell store itself first (the same store the stock
kernel does), prints `J81R kicked`, then R0/PAR and the ordered reads, and
returns to the instruction after the original store (doorbell rung once).
Host test PASS (doorbell stored, 17 IOLog calls, 140 cave words); harness
checks decode: IOLog branch and return branch (site+8 = 0xfffffff006691000).
Module `j81-ios-agx-3dkick-print5/k1-print5`.

### Run 15 (2026-11-30 16:26): the read hangs even after the doorbell store

Phone photos with `k1-print5` (boot 16:25:5x): `J81R pre 0`, `J81R kicked`,
`J81R r0 <ptr> par 201000b00`, `J81R rd 1 +20`, then nothing. So the doorbell
store at +0xb00 completes (it printed `kicked`), and the core-ID read right
after it still never completes. The core is not readable at the first 3D
doorbell and the store does not make it readable (at least not immediately,
or not before a read that needs the CPU to service something). Reading
registers at this point is a dead end; the first doorbell is probably issued
with the core gated and woken by something later (hardware auto-wake or the
kext's power code), or the register bus is blocked until an interrupt is
taken.
v6 cave (no reads): does the doorbell store itself and prints one line per
doorbell, `J81R k t=<cntpct> a=<x20> b=<x21> c=<x22>`, to learn how many
doorbells there are, when they happen and which job stamps they carry; it
then returns after the original store. Module
`j81-ios-agx-3dkick-print6/k1-print6`; v5 cave with the reads is kept as
`j81_agx3dkick_print_v5_reads.S.txt`. Host test PASS (47 cave words).

### Run 17 (2026-11-30 16:34): v6 prints the first doorbell, then the iPad resets

Phone photo with `k1-print6` (no register reads): after `OSCAR: Heap size=19312`
and one `AppleCredentialManagerUserClient` line the console shows
`J81R k t=460752b1 a=3 b=1 c=2` (cntpct low word, x20, x21, x22 = the
doorbell function's x4, x3, x2: so the first 3D doorbell has x4=3, x3=1,
x2=2 (job stamp 2)). Nothing printed after it in the photo, and the user
reports the iPad later rebooted to iPadOS by itself. Earlier K1-only boots
(no cave) stayed up for minutes, so the cave perturbs the system even without
reads; when the reset happens relative to the photo is not known. Candidates:
IOLog in the doorbell path (console lock or context), or the first kick of the
GPU in this boot environment being fatal once its timing changes.
Conclusions so far: (1) GPU core registers cannot be read at or just after the
first 3D doorbell on iPadOS (reads hang, runs 12-15); (2) RAM-side job data
(ring entry, channel block, records) are plain memory and safe to read.
Plan: capture the 3D job from RAM at the first doorbells (stamps <= N only, no
register reads), which is the original goal (Apple's working 3D task).

### RAM capture cave built (v7, 2026-11-30)

Register reads are gone. The cave performs the stock doorbell store itself and,
only for job stamps in [J81_GATE_LO, J81_GATE_HI] (default 2..2, the first
3D doorbell seen in run 17), prints through IOLog: a header line (lane,
channel, block kernel VA, newest ring entry words, x20-x22) and 80 words of
the channel block at +0x100..+0x240 (`J81R 1xxxx w0..w7` lines, tag 1; the
words at +0x140 and +0x200..+0x20c should hold the record pointers). Outside
the gate it stores only. Host tests: capture and control builds PASS (122
cave words); harness: EMIT prepared=1, both patches applied, fixups decode to
IOLog and site+8. Modules in `artifacts/live/private/j81-ios-agx-3dkick-ram/`
(SHA256SUMS): `k1-ctl7` (control, never prints) and `k1-cap7` (capture).
Run the control first: if the iPad still resets after the first doorbell
with the control, the cave's store/skip is the problem and not IOLog.
v6 cave and tests kept as `*_v6*.txt`.

### Runs 18/19 (2026-11-30 16:42/16:47): the verbose boot itself restarts the iPad

Control cave (`k1-ctl7`, never prints) with `-V`: the iPad restarts by itself
about 30 s after "Booting Kernel...". The K1-only module (no probe patch at
all) with `-V`: the same, about 30 s. Earlier K1-only boots WITHOUT `-V`
(runs 5 and 7) stayed up. So the restarts in every `-V` run (8-19) are not
caused by our cave; the `-V` palera1n boot dies around the first GPU
doorbell (about the time `OSCAR: Heap size` appears) by itself. Consequence:
the readings "the first register read hangs" (runs 12-15) are not proven:
the system may simply have died at that moment for the unrelated reason,
and the console froze with it. The doorbell args from run 17 (a=3, b=1, c=2)
and the RAM-side plan stand. Next: run WITHOUT `-V` so the iPad survives,
and read the IOLog lines from the log archive.
Module `k1-cap7b` (gate stamps 2..4, header + block dump per doorbell, no
register reads) added to `j81-ios-agx-3dkick-ram/` (SHA256SUMS lists k1-ctl7,
k1-cap7, k1-cap7b); harness unchanged (applied=1).

### Run 21 (2026-11-30 17:00): the dump scrolled by too fast to photograph; cap8 holds before the doorbell

With `k1-cap7b` and `-V` the user saw one fast move of the console (the capture)
but could not photograph it. `k1-cap8` (gate stamp 2 only) now: header +
block dump, `J81R done`, then spins 5 s (cntpct) BEFORE it performs the
doorbell store, so the screen stays still, and the system is not yet kicked
while the user photographs. Host tests PASS (control and capture); harness:
both patches applied, fixups decode to IOLog and site+8.

### Run 22 (2026-11-30 17:07): kernel panic on screen; [x23+0x120] is not a kernel pointer

Phone photos (not stored) with `k1-cap8` and `-V`: the console prints
`J81R hdr lane=<ptr> chan=<ptr> blk=e1c3200080 e=1,43200000,2 a=3 b=1 c=2`
(IOLog redacts kernel-looking %lx values as `<ptr>`; the others print), then a
full kernel panic text on the console: `Kernel data abort at pc 0xfffffff014b2dcd8`
(our Ldump, kernel slide 0xda00000, cave unslid 0xfffffff00712db88), far
0x000000e1c3200180 = blk + 0x100, panicked process mediaserverd, x1 = 0x50
(80 words left) so it faulted on the first dump line. Findings:
1. A production kernel DOES draw its panic text with registers on the `-V`
   console, so earlier runs that froze without panic text (runs 12-15) did
   hang rather than panic, and a planned fault would show its registers.
2. Channel +0x120 holds 0x000000e1c3200080: not a CPU-mappable kernel VA (a
   GPU/firmware-side address). So the stage 1/2 "block kernel VA" model was
   wrong; the ring entry word 1 is 0x43200000.
3. The job stamp of the first doorbell is 2, a=3, b=1.
v8 cave (`k1-cap9`): no dereference of +0x120; dumps plain kernel objects: the
channel object x23 +0x000..+0x180 (tag 1, 96 words), the lane object x19
+0x140..+0x1c0 (tag 2) and +0x2c0..+0x300 (tag 3), `J81R done`, 5 s hold,
then the doorbell store. Host test PASS; harness: both patches applied.
Next: follow the pointers found in those objects to the real kernel buffers.

### Run 23 (2026-11-30 17:17): channel and lane objects decoded from the console

`k1-cap9` with `-V`: the dump printed completely, `J81R done`, the 5 s hold, then
the doorbell store, and the iPad kept running (console to bootUpTime 71 s,
USB stack messages). Photos transcribed (hex words, low word first; a pair
`lo hi` is one 64-bit value):

hdr: `blk=e1c3200080 e=1,43200080,2 a=3 b=1 c=2` (lane, channel kernel VAs are
redacted `<ptr>` by IOLog; blk is [x23+0x120]; e = newest ring entry words).

Channel object x23 (tag 1, words from +0x000):
```
10000 19b2f070 fffffff0 1 0 034e0640 fffffff8 d0b10000 fffffff5
10008 1 0 9 0 0 0 0 0
10010 0 0 0 0 0 0 0 0
10018 0 0 0 0 2 0 cfc87000 fffffff5
10020 cfc87000 fffffff5 24 90 1440 0 cfc87000 fffffff5
10028 cfc88440 fffffff5 0 0 0 0 0 0
10030 0 0 0 0 0 0 0 0
10038 0 0 0 0 1 1 24 144
10040 ca260080 fffffff9 ca264570 fffffff9 ca2645d0 fffffff9 2 0
10048 c3200080 e1 c0208570 e1 c02085d0 e1 c0200000 e1
10050 0 0 d015e080 fffffff5 0 1 0 0
10058 9dafc558 fffffff7 9d6f3b80 fffffff7 1 1 1 1
```
Decoded: +0x118 = 2 (the last stamp, as the request-66 decode said);
+0x100/+0x108/+0x110 = kernel VAs 0xfffffff9ca260080, 0xfffffff9ca264570,
0xfffffff9ca2645d0; +0x120/+0x128/+0x130/+0x138 = GPU/firmware-side VAs
0xe1c3200080, 0xe1c0208570, 0xe1c02085d0, 0xe1c0200000 (the low 12 bits match the kernel VAs: the same
buffers seen from the GPU); +0x148 = 0xfffffff5d015e080; +0x160 =
0xfffffff79dafc558; +0x168 = 0xfffffff79d6f3b80; +0x170/+0x174 = 1/1.
Ring entry word 1 (0x43200080) = the first GPU VA with bit 31 cleared:
so the record the ring entry points at lives in the buffer at kernel VA
[x23+0x100] = 0xfffffff9ca260080.

Lane object x19 (tag 2 from +0x140; tag 3 from +0x2c0):
```
20000 ffffffff 0 0 0 0 0 0 2
20008 b6a4c190 fffffff6 580 0 8c0 0 600 0
20010 2c0 0 40 0 0 0 40 0
20018 40 0 d0b10000 fffffff5 9d004000 fffffff7 0 0
30000 ca3beec0 fffffff9 c025adc0 e1 c025aec0 e1 ca3bee00 fffffff9
30008 ca3c02c0 fffffff9 c025ae00 e1 c025c2c0 e1 ca3bee40 fffffff9
```
Decoded: +0x160 = 0xfffffff6b6a4c190 (the Fender object); sizes at +0x168
.. : 0x580, 0x8c0 (the record size), 0x600, 0x2c0, 0x40, 0x40, 0x40, 0x40;
+0x1a8 = 0xfffffff5d0b10000 (the RGX object: the same value as channel
+0x18 word pair 10000: d0b10000 fffffff5, so the channel owner is the RGX object);
+0x2d8 = 0xfffffff9ca3bee00 (ring control), +0x2e0 = 0xfffffff9ca3c02c0 (ring entries).
v9 cave (`k1-cap10`, 8 s hold): dumps the three kernel buffers, tag 4 =
[x23+0x100] 0x8c0 bytes, tag 5 = [x23+0x108] 0x60 bytes, tag 6 =
[x23+0x110] 0x60 bytes. Host test PASS; harness: both patches applied.

### Run 24 (2026-11-30 17:41): different job at stamp 2; photo taken mid-dump

`k1-cap10` with `-V` (this boot was slower: doorbell at about 79 s). Header of
this boot's stamp-2 doorbell: `blk=e1c3200180 e=1,43200180,2 a=0 b=3 c=2` — NOT
the same job as run 23 (blk 0x...80, a=3, b=1). So the stamp gate matches
different jobs from boot to boot (the record offset in the buffer was 0x80 then
0x180; x4 = 0 or 3, x3 = 3 or 1). First lines of the tag-4 dump (buffer
at [x23+0x100]), photographed while the dump was still printing:
```
40000 c0209050 c0209090 c020000c 0 0 24 ffffffff 1
40008 0 1 0 43335e80 0 0 1 0
40010 .. 40068: all zero
```
The dump takes seconds to print (the console is slow), so a photo has to be taken
after `J81R done`. v9b (`k1-cap11`): all-zero lines are skipped (offset simply
absent), so the printed text is shorter and quicker. Host test PASS (149
cave words); harness: both patches applied.

### Run 24 complete (cap10, 2026-11-30 17:41): the first stamp-2 job's buffers are almost empty; the iPad rebooted afterwards

Photos of the whole sequence (not stored). The dump of the buffer at
[x23+0x100] (tag 4, base kernel VA from this boot) is all zeros except the first
sixteen words:
```
40000 c0209050 c0209090 c020000c 0 0 24 ffffffff 1
40008 0 1 0 43335e80 0 0 1 0
40010.. 40228 all zero
```
(the first three words are GPU VAs 0xe1c0209050, 0xe1c0209090, 0xe1c020000c:
pointers to the record and its parts; 0x24 and 0x144 appear in the channel
object too). Tag 5 ([x23+0x108], 0x60 bytes): `50010: 2 0 0 0 144 0 0 0`, all
other words zero. Tag 6 ([x23+0x110]): `60000: 432bc000 43234000 0 0 0 0 0 0`,
rest zero. After `J81R done` and the 8 s hold the doorbell was rung and the
system ran on (bootUpTime 72 s, USB messages to 75 s); a later reboot came
with the console showing a fresh verbose boot (palera1n `-V` keeps verbose
boot-args in NVRAM, so ordinary iBoot boots are verbose too).
Reading: the buffer at [x23+0x100] is just the 0x40-byte command (matches
the lane's 0x40 sizes and the request-66 "command 0x40"); the 0x8c0-byte record
is at the GPU VA in its first word, 0xe1c0209050. If the mapping around
[x23+0x108] (GPU 0xe1c0208570) is contiguous the record is at kernel VA
[x23+0x108] + 0xae0 (the next page). v10 cave `k1-cap12`: command (2 lines)
+ the 4 KiB page of [x23+0x108] + the next page (all-zero lines skipped).

### Run 26 (2026-11-30 17:49): cap12, another small job; pages around the record are empty

`k1-cap12` with `-V` (photos; last lines read from an enlarged crop, some digits
uncertain). Header: `blk=e1c3200000 e=1,43200000,2 a=3 b=1 c=2` (a third
offset, 0x00 this time). Tag 4 (command at [x23+0x100]):
```
40000 c0208570 c02085d0 c0200000 3 0 24 ffffffff 1
40008 0 1 0 43333e00(?) 0 0 1 0
```
The first three words are exactly channel +0x128, +0x130, +0x138: the command
holds the GPU VAs of the three buffers B, C, D, in this job (in run 24: c0209050 c0209090
c020000c). Tag 5 (the 4 KiB page holding [x23+0x108]): only
`50010: 0 0 0 0 144 0 0 0`, `50160: 2 0 0 0 2 0 0 0`, `50170: 144 0 0 0 432bc000 43234000 0 0`;
tag 6 (the next page): all zero, so it is mapped and empty. The stamp-2
doorbell on every boot so far is a trivial/initial job (a=3,b=1 or a=0,b=3),
not a frame render. Next: record which jobs follow. `k1-tl3` / `k1-tl6`: gate
stamps 2..40, per doorbell the header and the command (2 lines), and at the
hold stamp (3 or 6) also 560 words from [x23+0x108], then `J81R done` and an 8 s hold.
Host test PASS; harness: both patches applied.

### Runs 27-29 (2026-11-30 17:59-18:08): the palera1n boot restarts by itself about 30 s after "Booting Kernel", with or without our cave

- Run 27/28 (`k1-tl3`, `-V`): the iPad restarted "very fast", before any `J81R`
  line (a photo shows the console just before the OSCAR lines): the restart came
  before the first doorbell, so our cave is not what kills it.
- Run 29 (`k1-only`, NO `-V`, no probe patch): restarted by itself again
  at about 30 s (user estimate, maybe less) after "Booting Kernel".
- With the earlier `-V` K1-only runs (19: about 30 s), the control cave (18) and
  the cap runs that survived to uptime 70-79 s, the palera1n boot of this iPad
  dies at a random point between uptime ~30 s and ~80 s; the point is often
  near the first GPU doorbell but also earlier (run 28). The Wi-Fi driver
  (AppleBCMWLAN firmware load on BCM4350, which the Linux bring-up notes list as a
  read hazard) is active at uptime 69-79 s; not shown to be the cause.
- Data obtained so far, independent of the instability: the channel and lane
  object layout (run 23), the first stamp-2 job (command and buffers) on three
  boots (runs 23, 24, 26): a small initial job, not a frame render. No real
  3D frame job was captured, and none can be while the boot keeps dying.

### Decision and request 67 (2026-11-30)

Martin chose to stop the iPadOS capture here (the palera1n boot restarts by
itself ~30 s after the kernel starts; no real frame job obtainable) and to go
back to the Linux-side items. Filed request 67 for the researcher:
`builder-mailbox/to-builder/2026-11-30-j81-research-f3a-ipados-1` (decode of the
captured channel/lane/command words against the firmware and our blob, diff
against our 3D job, ranked Linux experiments incl. the compute cut-off,
offline routes to Apple's real frame job). Request 65's result is now in
`research/2026-11-30-request65-pixelflag-result/`; the clean data tables are in
`research/2026-11-30-j81-ipados-3d-capture-findings.md`. Open Linux items:
request 63 (compute CLK_STATUS bit 10 poll op), request 65's event-record
experiments, the Linux fw-layout patch series (request 64). The 19H394 iPad5,3
dyld shared cache download still needs Martin's permission.

### Request 67 result (2026-11-30 18:26): Apple queues its job like ours, but through META's uncached window

Copied to `research/2026-11-30-request67-ipados-result/`. Key points: ring entry word 1 =
the kext translator `(u32)(va+0x40000000) | region` with region 0x40000000
(META segment 2, the uncached window), so "bit 31 cleared" is the window, not a
quirk; word 2 (x2) is the pointer-ring end in words (stamp 2 = first job of a
channel, not a special job); channel head A = 0x40 bytes laid out like
Orchard's `s8003_channel_init` (B control block, C pointer ring, D stamps),
C's first pair = {command 0x432bc000, record 0x43234000}; the lane size
table = per-engine record sizes rounded to 0x40 (TA 0x580, 3D 0x8c0, compute
0x2c0, a fourth engine 0x600). One systematic difference from our job: Apple and
Orchard use the uncached window for root objects, we use the cached window
(0xc...) for everything: cache staleness of the S record (TA PM store -> 3D
start load) is a candidate for the pixel-task blocker (inferred, not proven).
Ranked experiments: 1a compute shot with the uncached window (flag), 1b TA+3D
with it, 2 Apple's head words, 3 compute cut-off (request 63). iPadOS: the
record address from C's pair is kernel VA(A) + 0x33f80 (run 26 numbers),
command A + 0xbbf80, one more cave variant could print the real first record.

### Module h98 and batch UW prepared (2026-11-30, request 67 rank 1)

`kernel/j81-gpu/j81-gpu.c`: `F3_METAU(off)` = `0x40000000 | off` (META segment 2,
the uncached window) and `f3_root(off)` which returns it when blob flag bit 7
(0x80) is set (the researcher proposed bit 6, but h97's g3clkw already uses
bit 6 as its variant switch, so bit 7 here); used for the channel, pointer-ring,
record and PM control addresses in `f3_g1ta`, `f3_g2fr` and the compute shot
`f3_job`; the PM list pointers (`f3_g1pm`) stay cached as in Orchard's split;
`g2pc` accepts either window (`f3_cwin`). Blobs `g2dbgU_spin256prog` and
`g5iU_spin256prog` = g2dbg/g5i with flags 0x80. Batch script
`boot/j81_batch_uw.sh` (MOD default `artifacts/live/gcroot-j81-gpu-h98`): 1 compute
only with the flag (safety), 2 g2dbgU 3D clear, 3 g5iU 3D triangle, 4 g2dbg
without the flag (control). A META fault stops the firmware if segment 2 does not
cover our heap (shot 1 shows it first). Not yet run on the iPad.

Module h98 built: `artifacts/live/gcroot-j81-gpu-h98` (builder log clean, j81-gpu.ko 112 KB).

### Batch UW result (2026-12-01, module h98, log `j81-gpu-run-20261129-multi-uw1`)

Check output `research/2026-12-01-j81-batchUW-check.txt`. No firmware fault, all four
shots completed.
- Shot 1 (compute only, uncached window): compute read-back `0 of 520
  words right, 520 differ from the sentinel`: the compute job ran and wrote all
  520 words (the firmware accepted the 0x4... addresses, so META segment 2
  covers our heap), but none is right; with no padding the cutoff case before
  gave `8 of 520, 256 differ`. A control without the flag in kind c was
  not run, so the difference is not yet interpretable (the g-kind control,
  shot 4, is `8 of 520, 256 differ`).
- Shots 2/3 (3D clear and triangle with the flag) and shot 4 (control, no
  flag): identical 3D evidence: `g2p last 00000001,00000001,...,00000100,...`,
  `g2r` target untouched (dead0001), `g2ev2` no hits. So the uncached window made
  NO difference to the 3D path: the cache-staleness explanation (request 67
  rank 1) is ruled out in this form.
Next: a kind-c control with and without the flag (and with useqpad 0x81) to
interpret shot 1; then request 67 rank 2 (Apple's head words) and the compute
cut-off op (rank 3).

### Module h99 and batch UW2 prepared (2026-12-01)

h99: blob flag bit 8 (0x100) writes Apple's channel-head words in the g1ta and g2fr
channel init (`+0x0c` = 3, `+0x14` = 0x24, `+0x1c` = `+0x24` = `+0x38` = 1; `+0x2c` left 0)
(request 67 rank 2). Blobs: `g2dbgU1` (0x81), `g2dbgH` (0x100), `g5iH`
(0x100), `g2dbgHU` (0x180). Batch `boot/j81_batch_uw2.sh` (MOD default
gcroot-j81-gpu-h99): 1 compute-only control (kind c, no flag), 2 compute-only with
the uncached window + useqpad (0x81), 3 3D clear with Apple's head words, 4 3D
triangle with them, 5 3D clear with head words + window (0x180).
Module h99 built: artifacts/live/gcroot-j81-gpu-h99.

### Batch UW2 result (2026-12-01, module h99, log `j81-gpu-run-20261129-multi-uw2`)

Check output `research/2026-12-01-j81-batchUW2-check.txt`. All five shots completed,
no firmware fault.
- Shot 1 (compute-only control, no flag): `0 of 520 right, 520 differ from the
  sentinel`; shot 2 (compute-only, uncached window + useqpad, flags 0x81): the same.
  So the kind-c baseline of this blob IS `0 of 520, 520 differ`; the uncached
  window changes nothing for compute either (the UW shot 1 result was the baseline,
  not an effect).
- Shot 3/4 (3D clear / triangle with Apple's channel-head words, flag 0x100) and
  shot 5 (head words + window, 0x180): identical 3D evidence to the controls
  (`g2p last 00000001,00000001,...,00000100,...`, target untouched dead0001,
  `g2ev2` no hits).
Conclusion: request 67's rank 1 (uncached META window, tested for compute and both 3D
channels) and rank 2 (Apple's head words) both changed nothing. Next: rank 3
(compute cut-off poll op, request 63) is independent; for the 3D flag-0x8 problem
a new hypothesis is needed (request 68).

Filed request 68 (2026-12-01): `builder-mailbox/to-builder/2026-12-01-j81-research-f3a-userrecord-1`
(rebuild Apple's userland 3D/TA records from AGXMetalA8X in the dyld shared cache, diff against ours, TA to 3D handoff, one new hypothesis).

### Module h100 and batch CW prepared (2026-12-01, request 63 W1 + g3clk)

`kernel/j81-gpu/j81-gpu.c`: blob flag bit 3 (0x8) = `useqwait`: after the useqpad
block `f3_job` inserts the poll op `{0x0008<<12 | 0xa, mask, 0}` (RGX CLK_STATUS
0x0008, (reg & mask) == 0, mask from header +0x3f8, 0 = 0x400 USC_RUNNING) after
the `0x101 0x004a000a 1 1` poll, moves the finish's back-offset by the 3
words, and relocates the sequence when it exceeds 64 words (`nw > 64`);
bit 4 (0x10) = an in-job read-only CLK_STATUS sampler right after the compute
kick (1024 samples, 2 us apart; OR of the register, samples with bit 10 / bit 23,
last sample index of each, TIMER before/after, first sample), reported by the new
read-only step `g3clkr` (m2sel 80, label mCR). Runner: kind `m` (compute-only + g3clkr),
checker label mCR, allow-lists. Header +0x3f8 was free (builder never writes it).
Blobs (g2dbg base): `cw0` (0x10: sampler only), `cwp` (0x11, pad 300), `cww` (0x18: sampler + wait).
`boot/j81_batch_cw.sh` (MOD default gcroot-j81-gpu-h100): 1 cw0 = the cut-off case,
2 cwp = the working baseline (shows when bit 10 clears), 3 cww = the fix. Shot 3
spins without a timeout if bit 10 never clears (watchdog reset; shots 1-2 recorded).
Not run on hardware yet.
Module h100 built: artifacts/live/gcroot-j81-gpu-h100.

### Batch CW attempt 1 (2026-12-01, module h100, log `j81-gpu-run-20261129-multi-cw1`): invalid vehicle

Check output `research/2026-12-01-j81-batchCW-check.txt`: all three shots `0 of 520 words right, 520 differ`,
including cwp (pad 300), which passed in earlier batches. Two causes found offline:
1. The blobs were built on the g2dbg base (a 3D-kind blob); kind c/m runs the lib compute
   sequence, and `0 of 520, 520 differ` is what a compute-only shot gives with that
   base (also in batches UW/UW2, shots of kind c there, so their "compute baseline" lines
   are not meaningful for the compute cut-off; the 3D conclusions of UW/UW2 stand).
2. The `g3clkr` step ran, but its m field was printed by the `f3x=... m=` branch of the status line
   (the earlier `f3sum` step sets the state that branch tests), zeros. Fix: kind m now puts
   `g3clkr` right after the job steps and before `f3j2z`/`f3sum`.
New blobs on the spin256prog lib base: `cw0s` (0x10), `cwps` (0x11, pad 300),
`cwws` (0x18); batch CW script updated. Needs another DFU boot.

### CORRECTION (2026-12-01): every blob flag set since batch CK was patched at the wrong offset

Batch CW attempt 2 (`j81-gpu-run-20261129-multi-cw2`, check `2026-12-01-j81-batchCW2-check.txt`) again gave
`0 of 520` in all three shots and an all-zero `g3clkr`. Comparing with the working pad blob
`spin256prog_pad300` showed that the module's flags word F3_FLAGS = F3_HDR + 0x3f0 with
F3_HDR = 0x100000, i.e. the **blob file offset 0x1003f0** (count at 0x1003f4), and that the pad blobs
also set a word at 0x24000 (STATE+0 = 1). My flag blobs (g2dbgsk, g5isk, g2dbgB, g5iB, g2dbgBsk, then
g2dbgU, g5iU, g2dbgU1, g2dbgH, g5iH, g2dbgHU, cw0, cwp, cww, cw0s, cwps, cwws) were all patched at file offset
0x3f0, so **no flag ever reached the module**. Consequences:
- Invalid (the flag was absent, the shot is a control): batch CK's skip-kick shots (0x20), CK2's variant B
  (bit 6; variant A needs no flag and is valid: the CLK_CTRL hi write is ignored), batch UW (window, 0x80),
  batch UW2 (head words 0x100, window 0x80/0x81), batch CW attempts 1-2 (and their compute
  baselines: the 0/520 results came from the wrong base and the missing STATE+0 = 1 word).
- Still valid: all g3clk register samples (batch CK), the CK2 variant A write result, everything that
  uses no blob flag (batches Z/ZK/Y/W...).
- So request 67's experiments 1 (uncached window) and 2 (Apple's head words), and request 65's skip-kick
  word, are STILL UNTESTED on hardware.
All flag blobs were rebuilt with the flags at 0x1003f0 (and STATE+0 = 1 for the cw blobs). New batch
`boot/j81_batch_f3d.sh` (module h100): g2dbgU, g5iU, g2dbgH, g5iH, g2dbgHU, g5isk; the CW batch is
unchanged (blobs fixed). Two DFU boots: F3D, then CW.

### Request 68 result and the fault census that was already there (2026-12-01)

Result copied to `research/2026-12-01-request68-userrecord-result/` (and the proposal `2026-12-01-j81-proposal-3d-stall-dig`):
the kext's 3D record fill (slot 0x108), start op (21 words, same pointer arguments as ours up to a 0x10
shift in a4/a5/a6/a15) and wait list (0x201 first) are decoded and agree with ours; remaining differences:
C-derived values (need AGXMetalA8X from the dyld shared cache) and the scene record index (Apple and
Orchard's A8 path use S[1], we use S[0]). New rank 1 hypothesis: a pixel-side MMU fault the firmware absorbs
(its event dispatcher source 4 clears bit 9 and its handler 0x1001a264 reads the TEXAS fault bank 0x1430/0x1438
and writes 0x8200), invisible in EVENT_STATUS; test = the read-only census steps f3x1a/c/b after g2p.
**The census was already read at the end of every 3D shot** (g_steps ends with f3x1a f3x1c), only the
checker never printed it: in batches CK, CK2, UW, UW2 and W, f3x1a = {0x130 = 0 or 0x4000, bank0/bank1 request
words 0, BIF_MMU_STATUS 0x12d0 = 0, TEXAS 0x1430 = 0x1438 = 0}, f3x1c all zero. Caveat: the firmware's
handler clears the bank after reading it (the 0x8200 write), so zero does not exclude a fault that was already
handled. Checker now prints f3x1a/c/b for g kinds, `f3x1b` added to the 3D steps.
h101: blob flag bit 9 (0x200) = scene record S[1] (record = PM control + 0x140: g1pm aux pointers and list,
and the record constants of g1ta/g2fr). Batch F3D (flags now at 0x1003f0): g2dbgU, g5iU, g5iH, g5isk,
g2dbgS1, g5iS1.
Module h101 built: artifacts/live/gcroot-j81-gpu-h101.

### Batch F3D attempt (2026-12-01, module h101, log `j81-gpu-run-20261129-multi-f3d1`): the uncached window breaks the TA

Shot 1 (g2dbgU, flag 0x80 now really delivered): the run ended at `g2fr` with
`g2fr-ta-not-done` (`stage=failed-write-g2fr ... mKn=00000001,00000001,...`): with the TA channel,
ring entry, pointer-ring pair, record, stamp and PM control addresses in the uncached window
(0x40000000 | off) our TA job never reached stamp 1 (`F3_TACH + 0x1844 != 1`), so the 3D shot was not
attempted. First real hardware result for request 67 rank 1: **the firmware does not run our TA with the
uncached-window addresses** (either META segment 2 does not cover our heap as decoded, or those addresses
need an other treatment, e.g. only the ring entry word uses them and the rest stays cached). The window
experiment is closed for now. The run ended rc=1 and the iPad reset to iPadOS (the runner's normal
end of a failed step).
Next: `boot/j81_batch_f3d2.sh` = head words, skip-kick, S[1] clear/triangle and two controls, no window flag.

### Batch F3D2 attempt (2026-12-01, module h101, log `j81-gpu-run-20261129-multi-f3d2`): Apple's head words stop the TA too

Shot 1 (g5iH, flag 0x100: `+0x0c` = 3, `+0x14` = 0x24, `+0x1c` = `+0x24` = `+0x38` = 1 in the TA and 3D channel heads)
ended the run at `g2fr` with `g2fr-ta-not-done`, exactly like the window flag: the TA job never
reached stamp 1. First real result for request 67 rank 2: with those head values our TA job does not
complete (one or more of the five words; `+0x0c` = 3 instead of our 4 is the likeliest, in the capture it
was 3 or 0 depending on the job). Not isolated. Both rank 1 and rank 2 are out as 3D fixes
(they break the TA). Remaining untested: skip-kick (0x20), S[1] (0x200). `boot/j81_batch_f3d3.sh`
= g5isk, g2dbgS1, g5iS1, g2dbg, g5i (risky shots first is wrong, none left).

### Batch F3D3 result (2026-12-01, module h101, log `j81-gpu-run-20261129-multi-f3d3`)

Check output `research/2026-12-01-j81-batchF3D3-check.txt`; five shots completed, no fault, flags now really delivered.
- Compute read-back in all shots: `8 of 520, 256 differ` (the usual cut-off of the unpadded kernel).
- Shot 1 (g5isk: triangle + skip-kick word, flag 0x20): the flag reached the module (g2fr and g2p
  word 3 = 1 instead of 0) but the 3D evidence is the same as the controls: target 0xdead0001 untouched,
  `g2ev2` no hits, fault census all zero.
- Shots 2/3 (g2dbgS1 / g5iS1: scene record S[1], flag 0x200): identical to the controls (shots 4/5).
- Fault census (printed now), same in every shot: f3x1a = {EVENT_STATUS 0 (0x4000 in the clear shots), BIF bank0/bank1 request words 0,
  BIF_MMU_STATUS 0x12d0 = 0, TEXAS 0x1430 = 0x1438 = 0}, f3x1c (high words) all zero; f3x1b = {0x1288 = 0, 0x1290 = 2,
  0x13e0 = 0, 0xb50 = 0xc0000000, 0xb54 = 0x7e1, 0x1200 = 0x00e08000, 0x130, 0xb10 = 0x11}. (Caveat from request 68:
  the firmware clears the fault bank after reading it.)
Conclusion: every cheap experiment of requests 65-68 has now run with its flag delivered or been shown harmful:
Apple's pixel words, table bases, skip-kick, S[1], the uncached window (stops the TA), head words (stop the TA):
the 3D still parks on event flag 0x8 with nothing issued on the pixel side. New hypotheses needed (request 69).
Compute cut-off (request 63): batch CW (h100 flags fixed) still to run.

Filed request 69 (2026-12-01): builder-mailbox/to-builder/2026-12-01-j81-research-f3a-nulls-1 (observe a handled MMU fault, which head word breaks the TA, pixel-side prerequisites, mirrored region ring test, one more hypothesis).

### SECOND CORRECTION (2026-12-01): compute-only shots ran no compute job since module h97's commit

Batch CW attempt 3 (`j81-gpu-run-20261129-multi-cw3`, h101, blobs with the flags at 0x1003f0 and
STATE+0 = 1): all three shots `0 of 520`, `g3clkr` zeros. The stage list of the run shows
`f3load` followed directly by 65 `f3j2q`: no `f3j1` / `f3j1p` / ... job steps at all. Cause: `c_steps()`
in `boot/j81_multishot_run.sh` extracts the step list from `j81_lib_run.sh` with
`sed -n 's/^steps="\(.*\)"$/\1/p'`, and the h97 commit (aaece7f, 2026-11-30 08:49) lost the `\1`
(`//p`), so every compute-only kind (c, d and the new m) ran with an EMPTY body: only 65 read-backs
of an untouched buffer. The `0 of 520, 520 differ` of those shots is the unwritten output page, not a compute result.
Affected (invalid): batch UW shot 1, UW2 shots 1-2, CW attempts 1-3. Not affected: every kind g/h/x/...
(3D) shot, including batches CK, CK2 (kinds k/l), Z, ZK, UW, UW2, F3D*, whose compute is built by `g_steps`.
Fixed (`\1` restored, verified: the extracted list starts `f3alloc f3upload f3load w1 w2a ...`). The CW batch
needs one more DFU boot.

### Batch CW result (2026-12-01, module h101, fixed runner, log `j81-gpu-run-20261129-multi-cw4`)

Check output `research/2026-12-01-j81-batchCW4-check.txt`. First valid compute-cut-off data with the in-job CLK_STATUS sampler.
- Shot 1 (cw0s, no padding, sampler): `8 of 520, 256 differ` (the cut-off, as before). g3clkr: OR of CLK_STATUS = 0x00600100,
  bit 10 and bit 23 never seen set (n = 0), TIMER 0x29e61 -> 0x2abb6, first sample 0x00600000.
- Shot 2 (cwps, pad 300, sampler): **PASS 520 of 520**; g3clkr OR = 0x00600100 again, bit 10 never seen set, TIMER 0x2fe94 -> 0x30d17.
  So CLK_STATUS bit 10 does NOT show USC work in the 2.5 ms after the kick, even in a job that computes correctly:
  the premise of the W1 poll (bit 10 = USC_RUNNING) is not confirmed for this window.
- Shot 3 (cwws, useqwait mask 0x400, no padding, sampler): **424 of 520 words right** (from 8): the poll op
  is accepted by the firmware and delays the finish a lot, but does not complete the job. g3clkr: OR = 0xc7f077ff (many unit bits, a
  broad burst), bit 10 and bit 23 each seen set once, both at sample index 0x281 (641, about 1.6 ms after the kick), TIMER 0x364c6 -> 0x373f5.
  (The sampler's first sample is 0x00600000 in all shots.)
Reading: the wait op works as a firmware-side delay and brings the cut-off kernel from 8 to 424 words; bit 10 shows up in
CLK_STATUS only in the run with the wait. Next: batch CW2 (`boot/j81_batch_cw2.sh`): repeat, masks bit 23 and bits 10+23, and wait + pad 20/50/100
to see whether the two combine to 520. Blobs cwwb, cwwc, cwwp20, cwwp50, cwwp100.

### Batch CW2 result (2026-12-01, module h101, log `j81-gpu-run-20261129-multi-cw5`)

Check output `research/2026-12-01-j81-batchCW5-check.txt`; six shots, no hang. spin256prog (needs 255 rounds), unpadded unless stated:
| shot | variant | words right |
|---|---|---|
| 1 | useqwait, mask 0x400 (repeat of CW shot 3) | 424 of 520 (reproducible) |
| 2 | useqwait, mask bit 23 only | 8 of 520 (no effect) |
| 3 | useqwait, mask bits 10+23 | 424 of 520 |
| 4 | useqwait 0x400 + pad 20 | 424 of 520 |
| 5 | useqwait 0x400 + pad 50 | **PASS 520 of 520** |
| 6 | useqwait 0x400 + pad 100 | **PASS 520 of 520** |
(Pad alone: N 20/50/100/150 = 8, N 200 = 392, N 300 = 520, batch h.) The in-job CLK_STATUS sampler saw bit 10 set in
only one of six shots (shot 3: once, sample 253), bit 23 never: CLK_STATUS bit 10 is NOT an indicator of resident USC work in this window; the wait op
behaves as a large firmware-side delay (worth about 150-200 pad ops) rather than as a USC-idle gate. So W1 as proposed
(a USC_RUNNING gate) is not confirmed; as a delay, wait + pad 50 completes spin256prog. Whether it scales to the 4095-round kernel
(spin4096) is untested (no spin4096 blob built yet).

Batch CW3 prepared (2026-12-01): the 4095-round kernel `spin4096` (read_words 264). Blob base built with the recorded
recipe `J81_FWDEBUG=1 J81_FLAGS=0 boot/j81_f3a_build.py $LDR $O 0x8000b3c820000000 1 1 1 0 1 0 0 1 1 1 - lib36/payloads/spin4096.payload`
(LDR `a9tools-j81-19h394/AGXFirmwareKextG4G.__TEXT.__const.bin`), then flags/pad/STATE+0 patched at 0x1003f0..0x1003f8 / 0x24000:
`s4n` (0x10), `s4p300` (0x11 pad 300), `s4w` (0x18), `s4ww50`, `s4ww100`, `s4ww300` (0x19). `boot/j81_batch_cw3.sh`.

### Batch CW3 result (2026-12-01, module h101, log `j81-gpu-run-20261129-multi-cw6`): spin4096

Check output `research/2026-12-01-j81-batchCW6-check.txt`; six shots, no hang, kernel `spin4096` (264 read words), unpadded unless stated:
| shot | variant | result |
|---|---|---|
| 1 | s4n: sampler only | FAIL 8 of 264 (0 words differ from the sentinel: the job wrote nothing) |
| 2 | s4p300: pad 300 | PASS 264 of 264 |
| 3 | s4w: useqwait 0x400, no padding | **PASS 264 of 264** |
| 4 | s4ww50: wait + pad 50 | PASS |
| 5 | s4ww100: wait + pad 100 | PASS |
| 6 | s4ww300: wait + pad 300 | PASS |
So for this kernel the wait op alone lifts the unpadded cut-off to a pass, and padding alone (300) also passes (the
earlier prediction that padding fails for spin4096 did not hold: this kernel is not longer than spin256prog in the sense that matters).
For spin256prog (CW2): wait alone 424 of 520, wait + pad 50 = 520, pad alone needs 300. Working compute recipe for bring-up:
useqwait (mask 0x400, 3 words) + a pad of 50 start-timestamp ops; it passes both kernels with ~250 fewer words than pad 300.
Still open: a kernel that actually runs for thousands of ticks beyond these (the CLK_STATUS sampler shows no USC-busy bit,
so the wait op is a delay, not a gate): a longer-kernel test is needed before this is called the production fix.
Compute side status: cut-off worked around (pad 300 PASS, wait + pad 50 PASS); 3D flag-0x8 stall unchanged; request 69 pending.

### Request 69 result and module h102 (2026-12-01)

Result in `research/2026-12-01-request69-nulls-result/`. Findings: an absorbed fault is now unlikely
(firmware handler details; nothing proves the bank is cleared; the event ring in host RAM would show a type-4 record);
Apple's head `+0x08/+0x0c` are live queue state (TQ, count), not constants: our 4-entry TA queue with 3 there is
one entry short (inferred); the uncached window broke the TA because the firmware converts some META addresses to GPU VAs with
the cached-window rule: Apple uses it only for the channel head, pointer pair, command and record. Ranked: 1 dump the macrotile array
(aux page 0 words 0..63) after the TA and at the stall (the only input that can stall the ISP without a fault; never dumped),
2 read the event ring, 3 check ZK's 0xf38 readback, 4 mirrored region ring (64 KiB, two mappings), 5 window on Apple's four objects only.
Experiment 3 done from the log: g2x in batch ZK reads `0xf18 = 0x00040004` and `0xf38 = 0x0003700f` (Apple's ISP_CTL, PIPE_ENABLE = 7)
in the shots with Apple's words, `0x0003500f` / `0x0003000f` in two others: the hardware took the value.
h102 (building): `g1mt` (aux page 0 words 8 per call x 8, m2sel 81 label mMT), `g2evr` (event ring ctl 0x4c000 / buf 0x4d000:
consumer, producer, non-zero count, first/last non-zero offset and value, ctl+0x14, m2sel 82 label mEV), kind `n` (g shot +
g1mt x8 after the TA, g1mt x8 + g2evr at the stall), checker prints the two 64-word dumps and the event ring. Batch MT
(`boot/j81_batch_mt.sh`): g2dbg (empty), g5i (triangle), g5i again.
Module h102 built: artifacts/live/gcroot-j81-gpu-h102.

### Batch MT result (2026-12-01, module h102, log `j81-gpu-run-20261129-multi-mt1`): the macrotile array and the event ring

Check output `research/2026-12-01-j81-batchMT-check.txt`; three shots (empty g2dbg, g5i triangle, g5i again), no hang, 3D unchanged (target 0xdead0001).
**Macrotile array (aux page 0, words 0..63), identical after the TA and at the stall in every shot**:
```
[00] 00000000 00002100 01000028 00002100 02000050 00002100 03000078 00002100
[08] 04000020 00002101 05000048 00002101 06000070 00002101 07000018 00002102
[16] 08000040 00002102 09000068 00002102 0a000010 00002103 0b000038 00002103
[24] 0c000060 00002103 0d000008 00002104 0e000030 00002104 8f000058 00002104
[32] 0080111b 0080111a 00801119 (empty: then zeros)   | triangle: + 00801108 00801107 00801106 00801101 00801100 0080113f
```
Words 0..31 = 16 pairs {index << 24 | offset, 0x2100 + k}: indices 0x00..0x0f (the last has bit 31 set: 0x8f), offsets step 0x28 modulo 0x80
(0x28 0x50 0x78 0x20 0x48 0x70 0x18 0x40 0x68 0x10 0x38 0x60 0x08 0x30 0x58), second words 0x2100..0x2104 (VA >> 8 of our region
headers at 0x210000 + k * 0x100: all inside the one mapped page). Words 32.. = PM page-table entries `{pfn, 0x80 | valid}`: 3 for the empty
scene, 9 for the triangle. The array is well-formed and unchanged by the 3D; nothing in it looks "incomplete" by itself
(no reference for Apple's/Orchard's values here: the researcher's Orchard A10 note says `0x00400400` pairs).
**Event ring (host RAM, ctl 0x4c000, buf 0x4d000)**: consumer 2, producer 3 (one record not consumed), 17 non-zero words, first at +4 = `80009c14`,
last at +0x80 = `0000000a`, ctl+0x14 = 0; identical in all shots. No evidence of a type-4 (recovery) record is visible from first/last only.

Filed request 70 (2026-12-01): builder-mailbox/to-builder/2026-12-01-j81-research-f3a-macrotile-1 (decode the macrotile array pairs, Orchard comparison, completion state, the event ring layout, next dumps).

### Module h103 and batch RR prepared (2026-12-01, request 69 ranks 4 and 5)

`kernel/j81-gpu/j81-gpu.c`:
- blob flag bit 10 (0x400) = the mirrored region ring (Orchard's A8 form): in `f3_load` the 16 pages `F3_RGN .. +0xffff`
  (zeroed) are mapped at VA 0x210000..0x21ffff and again at 0x220000..0x22ffff (PT0B entries 0x10..0x1f and 0x20..0x2f);
  refused when any PT0B entry 0x11..0x2f is already in use; TA/3D region-header bases unchanged (0x210000 = slice 0).
- blob flag bit 11 (0x800) = the uncached window in Apple's scope only: the lane entry's channel address and the pointer pair's command and record
  (`F3_METAU`) in `g1ta` and `g2fr`; head words, microsequence arguments, PM control, S record and stamps stay cached (flag 0x80, the
  whole-channel window, broke the TA; request 69's reading: the firmware converts some of those addresses with the cached-window rule).
Blobs `g5iR`, `g2dbgR` (0x400), `g5iW`, `g2dbgW` (0x800), `g5iRW` (0xc00). `boot/j81_batch_rr.sh` (MOD gcroot-j81-gpu-h103): g5iR, g2dbgR, g5i (control), then the window shots g5iW, g2dbgW, g5iRW (last: a TA that does not complete ends the run).
Module h103 built: artifacts/live/gcroot-j81-gpu-h103.

### Batch RR result (2026-12-01, module h103, log `j81-gpu-run-20261129-multi-rr1`)

Check output `research/2026-12-01-j81-batchRR-check.txt`; all six shots completed (rc 0, no hang), the TA completed in every shot.
- Shots 1-2 (mirrored region ring, flag 0x400: g5iR triangle, g2dbgR clear), shot 3 (g5i control), shots 4-5 (the uncached window in
  Apple's scope only, flag 0x800: g5iW, g2dbgW), shot 6 (ring + window, g5iRW): **identical 3D evidence in all six**:
  `g2fr ...,00000001,...`, `g2p last 00000001,00000001,...,00000100,...`, target untouched (0xdead0001), `g2ev2` no hits.
- New: the window limited to the lane entry's channel address and the pointer pair's command and record does NOT break the TA (flag 0x80 on
  the whole channel did), so request 69's reading (the firmware converts the other addresses with the cached-window rule) holds. It also changes nothing for the 3D.
So the mirrored region ring and the Apple-scope window are ruled out as the cause of the parked 3D job (request 69 ranks 4 and 5 done).
Eliminated so far for the flag-0x8 stall: Apple's pixel words, table bases, skip-kick, S[1], the whole-channel window (breaks TA), Apple-scope window,
Apple's head words (break the TA), the mirrored region ring, clock gating (CK, CK2), fault banks (zero; handler may clear), the macrotile array
(well-formed, unchanged). Open: request 70 (macrotile array decode / completion state / event ring), C-derived values from AGXMetalA8X.

### Request 70 result and module h104 / batch PF prepared (2026-12-01)

Result in `research/2026-12-01-request70-macrotile-result/`. Key findings: the macrotile array is well-formed (the pairs decode exactly to RGN(i) = 0x210000 + 0x50*i,
a 4 x 4 grid of macrotiles of 4 x 4 tiles = 512 x 512 px; words 32+ are the MList = single u32 PFNs of the PM's page-table pages, not {pfn, flags};
every structure the ISP reaches through the PM is consistent with Orchard's working A10 triangle); the mirrored region ring is not needed (every ISP region
read is inside 0x210000..0x2104ff: 80 BYTES per macrotile, correcting the earlier "80 dwords"); `80009c14` is the alive record's idle PC, consumer 2 < producer 3 is
normal (nothing consumes after f3poll). The visible state is EVENT_STATUS bit 4 ISP_END_MACROTILE (unmasked, latches): it is 0 in every shot, so
the ISP never finishes macrotile 0; with no fault and the MMU idle it is blocked at or before its first fetch of the array entry through 0xf20.
**Leading suspect (rank 1): our PM aux pages are mapped with PM/META protect (bit 62, build line PTFLAGS = 1); Orchard's working A8 path maps the macrotile arrays, MLists, VHEAP, free list and pool with
valid + SLC bypass only (T7000_VM_FLAGS) and its bring-up note says protect flags stop the hardware objects; the ISP (not a PM/META unit) reads the array from a protected page.**
h104: blob flag bit 12 (0x1000) maps the aux PT5 entries with `wfl` (no bit 62); new read-only steps `g2mr` (0xf20 0xf24 0xf28 0xf18 0xc38 0xc40 0x130 0x138, m2sel 83, mMR),
`g2evd` (event ring words, 8 x 5, mED), `g2rgd` (region words 0..23, 8 x 3, mRH); kind p = n + those at the stall. Blobs `g5iP`, `g2dbgP` (0x1000).
Batch PF (`boot/j81_batch_pf.sh`): g5iP, g2dbgP, g5i, g2dbg (all kind p). Expected if the hypothesis holds: EVENT_STATUS bit 4 latches, the 3D job passes 0x201, 3D stamp 1, the triangle target words change from 0xdead0001.
Module h104 built: artifacts/live/gcroot-j81-gpu-h104.

## Batch PF (2026-12-01, module h104, flag 0x1000: PM aux pages mapped without protect bit 62)

Shots g5iP, g2dbgP, g5i, g2dbg (kind p), all four ran to the end. Check output:
`research/2026-12-01-j81-batchPF-check.txt`.

Result: NEGATIVE. In all four shots, including both P (flag 0x1000) shots, the
target stays at the sentinel (g2r: good 0, sentinel 0x400, other 0), the event
ring is identical to the controls (consumer 2, producer 3), and CLK_STATUS reads
are unchanged. The P shots are indistinguishable from their controls. The
protect bit on the PM aux pages is therefore not what keeps PIXELBE_END_RENDER
(event flag 0x8) from being raised. Hypothesis from request 70 eliminated.

## Batch LD (2026-12-01, module h105, request 71 ranks 1-2)

Shots g5i:q, g2dbg:q (kind p + g2sr x6 + g2rr at the stall) and g5iL:e (g5i blob with config +0x254 = 1, gpu_lockup_detection, last shot). Check output: `research/2026-12-01-j81-batchLD-check.txt`. All three ran to the end.

- **Catalogue registers, triangle:** RGX 0x1268 = 0111b001, 0x1270 = 01108001, 0x1280 = 01101001 equal S+0x90, S+0xb0, S+0x110. The 3D-side PM catalogue holds the TA's trees (VCE1/TE1/ALIST). Empty scene: 0x1268 only, others 0, matching the S record. S+0x98 (ALIST1 source) is 0 in all shots. 0x2e0 = 01000080, 0x230 = 0a800040 (g5i) / 0f000040 (g2dbg), 0x218 = c0150000, 0x398 = 0c (g5i) / 0 (g2dbg). The register reads did not hang.
- **0x130 at the stall:** g5i 0, g2dbg 0x4000 (ZLS_FINISHED), as before. g2mr identical to batch PF (0xf20 = 01000000).
- **LOCKUP DETECTOR ON (g5iL): the event ring grows.** Producer 3 -> 4, non-zero words 17 -> 21, a new record starting at word 33 with TYPE 4 (word 33 = 4, word 35 = 1), last non-zero word at +0xa8 = 81810581. Orchard's decode: type 4 = locked 3D from the firmware watchdog. The record's tail (words 40..) was beyond the 40-word dump. The target stays 0xdead0001. Controls (g5i, g2dbg without the flag) have producer 3 as before.
- **Next:** module h106 adds g2evx (event ring words 40..71); batch LD2 = g5iL:e alone (one lockup per boot), to read the whole type-4 record (arm, per-engine-group state bytes).

## Batch LD2 (2026-12-01, module h106): the whole type-4 record

g5iL alone (lockup detector blob, config +0x254 = 1). Ran to the end; check output `research/2026-12-01-j81-batchLD2-check.txt`. Event ring words 33..43 (record 3, producer 4):
`33: 00000004 (type 4)`, `34: 0`, `35: 00000001`, `36..40: 0`, `41: 00000008`, `42: 81810581`, `43..: 0`.
Decode per request 71 / Orchard (inferred, not verified on this firmware): type 4 = locked 3D from the firmware watchdog; record +0x08 (word 35) = 1 = watchdog arm (not the MMU-fault arm); +0x24 (word 42) = one state byte per engine group: bytes 0x81, 0x05, 0x81, 0x81. Only byte 1 has bit 2 set (0x05), so with the TA/3D/CL order the firmware names the 3D engine group as the locked one. +0x20 (word 41) = 8, meaning unknown. No MMU fault arm, consistent with the zero fault census. The target stays 0xdead0001.
So the firmware itself confirms the 3D is stuck with no fault: it waits for something that never completes (PIXELBE_END_RENDER).

## Batch PP (2026-12-01, module h107, request 72 ranks 1-2): poll-as-probe

Six shots, all ran to the end, no hang (the firmware-side read of RGX 0x1040 is safe). g5i control + g5iQ0..Q4: a firmware poll `{0x8238204, 0}` (select group 0) then `{0x1040<<12|0xa, mask, mask}` in front of the 0x201 wait, mask = 1, 2, 4, 8, 0x10. Check output `research/2026-12-01-j81-batchPP-check.txt`.

- **Control:** parks at word 26 = c0144d68 (op index 26, the 0x201 wait), ctx0 awaited mask +0xc = 8.
- **Q1, Q2, Q3, Q4 (bits 1, 2, 3, 4):** parked at c0144d7c (index 31 = the 0x201 wait, five words later), ctx0 awaited mask 8. The polls PASSED: with group 0 selected, bits 1..4 of 0x1040 read SET at the stall.
- **Q0 (bit 0): the job never reaches the wait.** g2ctx word 26 stays c0144d00 (the initial value), 0 of 186 context words changed, ctx0 +0xc = 0, +0x10 = 0x10 (the pre-wait state). The firmware is blocked inside the poll: **bit 0 of RGX 0x1040 (group 0) never becomes 1.** The PC word is only updated when the firmware parks at an event wait, so a blocking poll leaves it at the base.
- **Watchdog state (g2wd, control):** BLK28 words 0..9 all 0 (no lockup flagged without the detector), 3D engine block +0x734 (busy) = 1, +0x738 = c0144000, +0x778 = ffffffff, +0x77c (flag) = 0; TA/CL busy and flag 0; DM contexts 0..3 as in g2ctx (ctx0 awaiting mask 8).
- **Reading:** the firmware's own poll gives a hardware oracle the host cannot read. Of the five bits Apple polls (0x1f/0x1f after END_RENDER), four are set and bit 0 (group 0) is not. Whatever bit 0 reports (unit/stage 0) never completes. Next: which unit is bit 0, probe other groups and 0x1038.

## Request 73 result and batch PP2 (prepared 2026-12-01, not yet run)

Request 73: 0x8238 = ROGUE_CR_RASTERISATION_INDIRECT (unit select, valid 0 and 1), so 0x1040 bit 0 is rasterisation (ISP) unit 0 never finishing. 0x1040 itself is not named upstream. Our post-wait list selects with 0x8388 (BLACKPEARL, wrong for these polls; Apple uses 0x8238); it runs after the stall, so not the cause; to fix later. Apple issues no 0x8238 write before the render. Batch PP2 (same module h107, only new blobs): sanity (unit 0, mask 1 value 0, must pass), unit 1 bit 0, unit 1 mask 0x1f, unit 0 bits 5..31 clear, unit 0 0x1038 all clear. P-pipes (Apple ISP_CTL 0x0003700f + mask 0x1e) needs the batch ZK payload, not in PP2.

## Batch PP2 (2026-12-02, module h107, request 73): unit 1 and sanity

Five poll shots, all ran (check `research/2026-12-02-j81-batchPP2-check.txt`); parked PC c0144d7c = poll passed (0x201 wait), c0144d00 = blocked in the poll.
- **S0 (unit 0, 0x1040 mask 1 value 0): passes.** Sanity ok: the poll compares the value, bit 0 of unit 0 really is clear.
- **U1a / U1b (unit 1, 0x1040 mask 1 and mask 0x1f, value = mask): both pass.** Unit 1 is fully idle/done (no work or finished); it is not stuck. Only unit 0 bit 0 never sets.
- **H0 (unit 0, 0x1040 bits 5..31 all clear): passes.**
- **T0 (unit 0, 0x1038 ISP_STATUS, mask 0xffffffff value 0): blocks.** Some bit of 0x1038 on unit 0 is set (ISP_STATUS: bit 0 EOR, bit 1 ACTIVE upstream). Next: bisect (mask 2 / mask 1 / the rest).
Requests 74..78 (overnight, results in the mailbox): our 3D job equals Orchard's A9 job at the 19H394 offsets; pixel programs decode like Mesa's A8 clear; ZLS_FINISHED only in the empty scene because it skips the per-primitive path; no clock/power field left off; ranked untested lessons: 0x1038 bisect, 0x628 = 0x402, 0x1240 catalogue index poll, A7-form background, zero unused PBE targets, TE_PSG 0x22000.

## Batch PP3 (2026-12-02, module h107): ISP_STATUS bisect

Six poll shots, all ran (`research/2026-12-02-j81-batchPP3-check.txt`). Parked PC passed = c0144d7c (group 0) / c0144d74 (no select), blocked = c0144d00.
- **Triangle, unit 0 RGX 0x1038 (ISP_STATUS):** mask 2 value 0 BLOCKS (ACTIVE bit 1 is SET); mask 1 value 1 passes (EOR bit 0 SET); mask 0xfffffffc value 0 passes (all other bits clear). So ISP_STATUS = 0x3: the ISP is ACTIVE and has hit the end of its input, still waiting on something downstream.
- **0x1240 mask 0x700 value 0x100 passes:** the pixel catalogue index is slot 1, as intended (request 78 rank 3 closed).
- **Empty scene:** 0x1038 ACTIVE is also SET (mask 2 value 0 blocks), and 0x1040 unit 0 bit 0 is SET (passes). So in the empty scene the ISP finishes its unit work (bit 0 set, ZLS_FINISHED latched) and still stays ACTIVE: ACTIVE + EOR = the ISP has produced its output (the background task) and is waiting for the pixel back end to take it, no END_RENDER. Reading B of request 76 (a shared pixel-side blocker) is supported; the triangle additionally misses unit-0 bit 0.
- **Next (request 78 ranks 2, 5, 6, request 74 rank 2):** the ISP waits on a pixel task that cannot be allocated/started: EVENT_PIXEL_PDS_INFO 0x628 = 0x402 (A9/A10 value, we use 0x202), the A7-form background (DOUTU-only kick, BGRND3 = 0, no DOUTD into the common store), the size ladder, zero unused PBE targets.

## Batch PX (2026-12-02, module h107): FIRST 3D RENDER ON THE A8X (empty-scene clear)

Four shots, all ran (`research/2026-12-02-j81-batchPX-check.txt`). EVENT_PIXEL_PDS_INFO (RGX 0x628, record W+0x3bc, blob GFX header +0x7c) varied: ours 0x202 -> 0x402 (the A9/A10 value, usc_sr_size 2) and 0x204.
- **g2dbgF (empty scene, 0x628 = 0x402): THE TARGET IS RENDERED.** g2r: good 0x400 (all 1024 words), sentinel 0, other 0, word0 = last = ff0000ff (the clear colour). First time the 3D pipe completes a render on the J81: the ISP, the pixel task, the end-of-tile store and the 3D wait (PIXELBE_END_RENDER) all work. EVENT_STATUS 0x130 reads 0 (not 0x4000) at the stall: the render completed instead of parking. No other change in the job.
- **g2dbgG (empty, 0x204): stall as before** (sentinel, ZLS_FINISHED 0x4000). **g5iG (triangle, 0x204): stall as before.**
- **g5iF (triangle, 0x402): still stalls** (target 0xdead0001, 0x130 = 0). The clear path works with 0x402; the triangle's per-primitive path still blocks the ISP. So the root cause of the empty-scene stall was the pixel-task size word (the A7's cause, request 78 rank 2), and what remains for the triangle is the per-primitive pixel task (primitive block PDS words: SHADERBASE 0x1000, TEXUNICODEBASE 0x1040, VARYINGBASE 0x1490, UNIFORMDATABASE 0x1440), the TSP/vertex fetch through VCE1, or unit-0 bit 0.
- The compute read-back lines in the checker output for these 3D shots are not meaningful (FAIL 8 of 520).

## Request 80 result and batch PY (prepared 2026-12-02, not yet run)

Request 80: the triangle's per-primitive PDS words and programs (SHADERBASE 0x1000, TEXUNICODEBASE 0x1040, SIZEINFO 0x00800000 x2, VARYINGBASE 0x1490 = HALT, UNIFORMDATABASE 0x1440) decode as the ones that just rendered the clear; the fragment program is not the missing piece. Correction: this core counts EVENT_PIXEL_PDS_INFO's shared size at twice the documented unit (use 2 x ceil(dwords/16) << 9, the A9 rule), while PDS_BGRND3 works undoubled. PP3's ISP_STATUS reads predate the fix (taken with 0x202). Remaining: triangle-only hardware work (ISP primitive through VCE1, tag flush to TSP/TPF, per-primitive pixel task). Batch PY on g5iF (0x628 = 0x402): S (SIZEINFO2 doubled), N (depth NEVER, no tags), U (UNIFORMDATABASE 0x1060), R (OUTPUT_SEL rhw off), A (poll 0x1038 ACTIVE clear?), I (ISP_CTL 0x0003700f); kind q also dumps the primitive block 0x1f000..0x1f0ff (TSP data, request 80 rank 6). Request 79 (compute blit) result is also in the mailbox, not yet read.

## Batch PY (2026-12-02, module h107, request 80): the triangle under 0x628 = 0x402

Six shots on g5iF, all ran (`research/2026-12-02-j81-batchPY-check.txt`). **None completes: all six triangle variants park at the 0x201 wait (PC c0144d68, awaited mask 8), target 0xdead0001.**
- S (SIZEINFO2 doubled, delivered: block word 8 reads 01000000), U (UNIFORMDATABASE 0x1060), R (OUTPUT_SEL rhw off), I (ISP_CTL 0x0003700f): no change.
- **N (ISPA depth NEVER, delivered: 00300f00; no triangle tag can survive): still stalls.** By the request-80 decision table: the blocker is ISP-side primitive processing (control-stream/primitive-block fetch and decode/raster through TE1/VCE1), not the tag flush, TSP/TPF or the per-primitive pixel task.
- **A (firmware poll 0x1038 mask 2 value 0): blocks.** The ISP stays ACTIVE under 0x402 as before (PP3).
- **The primitive block dump (g1pf x8, pool 0x1f000..0x1f0ff):** words 0..0x4b as before: `7f000000 0 1000 1040 00800000 1490 0 1440 | 01000000 (S: SIZEINFO2 edited) 03c40000 003e0f00 0e000000 00200800 00090090 00000200 00424140 | 10180800 10180800 3f000000 00000024`, then **all zero from byte 0x50 to 0xff**: no TSP data (the compression word announces 1 format dword + a 4-byte table; no 3f800000 RHW anywhere) and no further data. The block is complete at the selects word 0x24.
- Reading: the empty scene finishes (the ISP never fetches), the triangle never does even with no tags: something in the ISP's primitive fetch/processing never completes. Candidates: the PM-virtual read of the primitive block through VCE1 (ISP/TE side catalogue), the block's end/size, the missing TSP data, a per-primitive count/state the TA is meant to leave in the TE region header/TPC.

## Request 79 result and batch BL (prepared 2026-12-02, not yet run): compute 2D blit

Request 79 (compute-blit): a compute-only 2D path (fill, copy-rect, premultiplied blend) is feasible with forms proven on J81; missing plumbing = a framebuffer mapping and a constants/row-count patch step; the risk is the compute cut-off (useqwait + pad 50 is a fixed delay). `boot/j81_blit_library.py` (new, built on the request 48 library's encoders) generates six payloads in `artifacts/live/private/lib36/payloads/`: blfill1x64k4, blfill4x64k4, blcopy2x64k2, blblend1x64, blfill4x256, blrows1024. All six match their expected output in the request 41 emulator (emu.py, 0 mismatches over 1024 words); the blend reference reproduces the request's example (0x80402010 over 0xdead0001 = 0xef962010). Blobs `...lib-<name>w` (flags 0x9 + pad 50 + STATE+0 = 1). `boot/j81_batch_bl.sh` runs them in risk order (256 lanes and 1024 groups last).

### Batch BL result (2026-12-02, module h107, log `j81-gpu-run-20261129-multi-bl1`): compute 2D blit, ALL SIX PASS

Check `research/2026-12-02-j81-batchBL-check.txt`; six shots, no hang, useqwait + pad 50:
| shot | kernel | result |
|---|---|---|
| 1 | blfill1x64k4 (1 group, 64 lanes x 4 pixels) | PASS 264/264 |
| 2 | blfill4x64k4 (4 rows, whole output page) | PASS 1024/1024 |
| 3 | blcopy2x64k2 (load + store from the heap input) | PASS 264/264 |
| 4 | blblend1x64 (premultiplied src-over over the sentinel) | PASS 72/72 |
| 5 | blfill4x256 (256 lanes per group, never run before) | PASS 1024/1024 |
| 6 | blrows1024 (1024 workgroups x 1 lane) | PASS 1024/1024 |
Fill, copy and blend kernels work on the A8X exactly as the emulator predicted; 256 lanes per group and 1024 workgroups both run (previous proven limits were 64 lanes and 64 groups). Remaining for a real framebuffer blit: the store-budget/cut-off measurement on larger work and the module h108 framebuffer mapping (request 79 t4 steps 5, 7, 8).

## Request 81 result and batch PZ (prepared 2026-12-02, not yet run)

Request 81 (researcher commit c4e61f5, `research/j81-f3a-isp-prim-1/`): the primitive block is complete: the TSP data are the two words BEFORE the PDS state (`7f000000` = RHW 1.0f with the sign bit dropped, `0` = TSP format word), correcting request 76; ISP EOR = the IPF has walked past tile 0 so the TE1/VCE1 fetches returned (inferred); the leading open step is the end of macrotile 0 (TE pages back to the PM: END_MACROTILE bit 4, PM_3D_MEM_FREE bit 8; 3D-side 0x398 = 12 only with the triangle). Module h108 (= h107 + host patches before the 3D kick under blob flags 0x4000 tile 0 flag 0x90 -> 0xb0, 0x8000 pool+0xc000 <- c0000000, 0x10000 block copy at pool+0x1e000 with PRIMITIVE_BASE 0x409, each followed by an SLC flush; probe write mode (group 0xfffffffe = register write {reg<<12|0x204, value}); step g2pq = pool+0x3f000 and pool+0x5000 words 0..15, label mPQ). Batch PZ (kind f = r + g2pq x4): control, E (EOR poll), H0, H1, H2, D (ISP_RENDER 0xf08 <- 0x20 DISABLE_EOMT).

### Batch PZ result (2026-12-02, module h108, log `j81-gpu-run-20261129-multi-pz1`): the non-empty tile is the blocker

Check `research/2026-12-02-j81-batchPZ-check.txt`; six shots, no hang, triangle g5iF (0x628 = 0x402):
| shot | change | result |
|---|---|---|
| ctl | none (+ dumps) | stalls (PC c0144d68 = the 0x201 wait) |
| E | firmware poll ISP_STATUS EOR (0x1038 mask 1 value 1) | PASSES: EOR is set under 0x402, the ISP has walked past its input (the TE1/VCE1 fetches returned, as request 81 inferred); still stalls |
| **H0** | **tile 0 region flag 0x90 -> 0xb0 (empty tile), host patch + SLC flush** | **RENDERS: all 1024 words = ff0000ff**, the job completes |
| H1 | control stream first word 2c070000 -> c0000000 (tile marked non-empty, no primitive) | **still stalls** |
| H2 | block copied to pool+0x1e000, PRIMITIVE_BASE 0x409 | still stalls |
| D | write ISP_RENDER 0xf08 <- 0x20 (DISABLE_EOMT) | write accepted (wait op moved to index 28 = c0144d70), still stalls |
**Reading:** the blocker does not depend on the primitive at all. Any non-empty tile (flag 0x90 with a control stream, even a terminate-only stream) stalls the render; the same tile marked empty (0xb0) renders. So what blocks is the non-empty-tile path itself: the control-stream fetch through TE1 (which returned, EOR set), the end of macrotile 0 (TE pages back to the PM: END_MACROTILE never latches), the PM page accounting (0x398 = 12, 0x230, ALIST1 = S+0x98 = 0, MList), or something the ISP needs from the PM's 3D side for a macrotile that used TE pages. DISABLE_EOMT does not unblock it. Module h109 (framebuffer mapping, f3fb, f3fbr) built meanwhile; batch FB prepared.

### Batch FB result (2026-12-02, module h109, log `j81-gpu-run-20261129-multi-fb1`): framebuffer fill, no visible effect yet

Check `research/2026-12-02-j81-batchFB-check.txt`. Shot 1 (blfillcs4x256 on the output page): PASS 1024/1024: the stride/colour-from-common-store kernel works. Shots 2 and 3 (f3fb: 256 x 256 square of 0xff3366cc at (64, 64), then a 256 x 1024 band at (512, 256), dashboard stopped): both steps ran without error and the walk passed, but f3fbr reads 0x00000000 at all corners and outside pixels, and the user saw no square (the dashboard stopped refreshing). The fill did not reach the CPU-visible framebuffer, or the mapping is wrong. Module h110 adds f3fbi (mapping facts: phys, size, stride, walk, PTE 0), f3fbw (CPU pattern 0x10008000 + i into the framebuffer) and f3fbc (a GPU READ of that row through the mapping into the output page); batch FB2 runs the read test and the fill again with f3fbi.

### Batch FB2 result (2026-12-02, module h110, log `j81-gpu-run-20261129-multi-fb2`): the GPU reads zeros from the display framebuffer

Check `research/2026-12-02-j81-batchFB2-check.txt`. f3fbi (mFI) facts: framebuffer phys 0x8_7d0de000 (page aligned), size 0xc00000 (12 MiB), stride 0x1800 (6144), 1536 x 2048, walk 0x3f (all bits incl. the fb mapping), PTE 0 = 0x8_7d0de009 (valid + SLC bypass), fb_crumb ok. Shot 1 (GPU READ test): the CPU wrote the pattern 0x10008000 + i (i < 256) at (64, 700) via f3fbw, the blcopy job read it through VA 0x4000_0000 + offset: the output page words are ALL ZERO (8 of 264 right, 256 changed from the sentinel = overwritten with zeros): the GPU read zeros, no fault (fault banks 0). Shot 2: the fill again: f3fbr corners 0 as in FB1. So through the mapping the GPU reads zeros and its writes do not appear (CPU readback 0, no square on the panel): the GPU does not see the CPU-written pattern. Candidates: the display carve-out is protected from GPU masters (reads zero, writes dropped, no fault); the CPU WC write is not visible to the GPU (cache/ordering); wrong physical address; the simple-framebuffer reg is not the scanned buffer.

## Requests 83 and 85 results; batches PA and BU (prepared 2026-12-02, not yet run)

Request 85: a non-empty tile adds the end of macrotile 0 (EOMT, END_MACROTILE bit 4; the PM walks the ALIST through ALIST1 = register 0x1280 = PM+0x110 (= "S+0x90", S = PM+0x80) and pushes macrotile 0's TE pages back on the 3D-side stack, raising PM_3D_MEM_FREE bit 8); never seen latched in any run. Our PM set equals Orchard's A9 form; the free list looks right (inferred from PTEs); A8 page size +0x34 = 0x1000 vs our 0x4000. Ranked: dump the free list/control/block list (g2pm), poll END_MACROTILE on H0, zero ALIST1 on H1 (render = the page return blocks, PM fault = attempted, stall without fault = never starts), zero TE1. Module h111 (h110 + g2pm + host patch flags 0x40000 = ALIST1 zeroed, 0x80000 = TE1 zeroed); batch PA (kind ff). Request 83: firmware tick 24 MHz (24 ticks/us); unpadded job ~27 us, pad op 1.6-2.7 us, pad 50 = 0.11-0.16 ms, pad 300 = 0.5-0.84 ms, useqwait ~0.3-0.7 ms; only the LAST wave must fit for multi-wave jobs under useqwait; the kext adds no drain on the A8X; drain variants D0/D4/D1 proposed (untested). Batch BU = request 83 J3 (blfillrep16/256/2048 under useqwait + pad 50 and pad 300 alone), emulator-verified (16, 256).

### Batch PA result (2026-12-02, module h111, log `j81-gpu-run-20261129-multi-pa1`): the page return is not what blocks

Check `research/2026-12-02-j81-batchPA-check.txt`; six shots, no hang, g5iF (0x628 = 0x402), kind ff (g2pm at the TA end and at the stall):
| shot | change | result |
|---|---|---|
| ctl | none | stalls; PM set (control, block list +0x4000 all zero, free list +0x8000 = 0x00801120.. ascending) IDENTICAL at the TA end and at the stall: no page was returned or taken |
| **M** | tile 0 empty (0xb0) + firmware poll EVENT_STATUS 0x130 bit 4 (END_MACROTILE) | **renders** (all ff0000ff) **and the poll passed: END_MACROTILE DOES latch on the empty-tile path**; the PM control word +0 changes 0 -> 1 across the completed render (and nothing else in the PM set) |
| Z1 | terminate-only stream + ALIST1 zeroed (PM+0x110/0x114) | stalls, no fault |
| Z2 | Z1 + Apple-scope uncached window | stalls, no fault |
| **Z3** | terminate-only stream + TE1 zeroed (PM+0xb0/0xb4) | stalls; **TEXAS 0x1430 = 0x0000d001 (zero in every other shot): the TE1 read happens and faults**, but the 3D still parks (no render) |
| Z4 | triangle + ALIST1 zeroed | stalls, no fault |
**Reading:** zeroing ALIST1 changes nothing and raises no fault: the PM's ALIST walk / page return is not reached in the stalled non-empty case (or ALIST1 is latched earlier); the TE1 read does happen. The PM set is untouched during the stall (no free-list or block-list change); in the completed empty-tile render only PM control word +0 flips to 1. So the stall is between "TE1 control-stream read" and "end of macrotile": something the ISP does for a non-empty tile after reading its stream.

### Batch BU result (2026-12-02, module h111, log `j81-gpu-run-20261129-multi-bu1`): the compute store budget is large; all PASS

Check `research/2026-12-02-j81-batchBU-check.txt`; six shots, no hang. blfillrepR = 4R workgroups x 256 lanes, workgroup g stores g >> 2 into quarter (g & 3) of the output page; every word R - 1 = all workgroups ran to the end:
| R | workgroups | threads | useqwait + pad 50 (0x9) | pad 300 alone (0x1) |
|---|---|---|---|---|
| 16 | 64 | 16 K | PASS 1024/1024 | PASS 1024/1024 |
| 256 | 1024 | 262 K | PASS 1024/1024 | PASS 1024/1024 |
| 2048 | 8192 | 2.1 M | PASS 1024/1024 | PASS 1024/1024 |
Every word equals R - 1 in all six shots (the last workgroups completed): 8192 workgroups of 256 lanes finish inside the existing delay recipes, including pad 300 alone (about 0.5-0.84 ms), as the multi-wave model of request 83 predicts (only the last wave must fit). A full frame (1536 x 2048) is 2048 row-workgroups of 256 lanes x 6 pixels, well inside the tested size. The remaining blocker for on-screen GPU 2D is the display memory access (request 86), not the cut-off.

## Request 86 result and batch FB3 (prepared 2026-12-02, not yet run)

Request 86: the GPU probably cannot access iBoot's display carve-out (memory-side block, not proven; translation, MMU and coherency do not fit: the VA translated, no fault, the job completed, reads zero, writes vanish; our own region works both ways with the same flags and barriers). The node's reg is the scanned buffer (CPU writes show). No public source for pre-M1 per-master carve-outs (PongoOS tz.c TZ0/TZ1 at gIOBase + 0x480, m1n1 mcc.c M1+ only). Workaround W1: the GPU renders into memory we own and the CPU copies damage rectangles to the framebuffer in a separate step (full frame 12 MiB about 3-6 ms from a cacheable source; a 256 x 256 rectangle about 0.1 ms; Orchard's A10 does the same); W2 scanout of a GPU buffer through disp0/ADBE needs eDP board nodes and approval; W3 (lifting TZ/MCC in Pongo) not recommended. Module h112 (h111 + f3fbw CPU readback + blob flags 0x100000/0x200000 replacing PTE 0 of the framebuffer mapping by a test page: a normal kernel page / a second dma_alloc_coherent page) and batch FB3 (kind fc): CPU readback of its own pattern, GPU read of a normal kernel page, GPU read of a second coherent page, framebuffer rows 0 and 2047.

### Batch FB3 result (2026-12-02, module h112, log `j81-gpu-run-20261129-multi-fb3`): the GPU CAN read the framebuffer

Check `research/2026-12-02-j81-batchFB3-check.txt`. f3fbw now reads the CPU's own pattern back (mFB = 10008000, 1000801f, 1000803e, ...: the CPU write lands).
| shot | GPU read test (256 words through VA 0x4000_0000) | result |
|---|---|---|
| 1 blcopyfbw (framebuffer (64, 700), same as FB2 but with the CPU readback) | **PASS 264/264** (FB2: zeros) |
| 2 N (PTE 0 = a normal kernel page, get_zeroed_page + dma_map_single) | PASS |
| 3 C (a second dma_alloc_coherent page) | PASS |
| 4 R0 (framebuffer row 0) | **PASS** |
| 5 R2 (framebuffer row 2047) | FAIL (zeros) |
So (a) the FB2 zeros were the CPU's write-combining writes not yet visible to the GPU: reading the pattern back from the CPU (which drains the write buffer) makes the GPU see it; wmb/DSB alone was not enough for the ioremap_wc mapping; (b) the GPU reaches normal RAM outside our region; (c) the framebuffer is GPU-readable at rows 0 and 700 but row 2047 (offset 0xBFE800, near the top of the 12 MiB buffer, phys 0x8_7dcdc800) reads zeros: a sub-range (the top, near 0x8_7dc00000?) may be protected, or the last row/page mapping is wrong. The FB fills (batch FB) wrote at (64, 64) and (512, 256) but the CPU read zeros and the panel stayed unchanged: whether GPU WRITES reach the framebuffer is not yet established (FB4: GPU fill with the CPU pattern/readback first, then a GPU read of the same area without a CPU pattern, plus rows 1700, 1850, 1950).

### Batch FB4 result (2026-12-02, module h112, log `j81-gpu-run-20261129-multi-fb4`): GPU reads at all rows; the GPU fill writes ZEROS

Check `research/2026-12-02-j81-batchFB4-check.txt`.
- **GPU reads:** rows 1700, 1850, 1950 and 2047 all PASS (264/264): the GPU reads the whole framebuffer. The FB3 row-2047 failure did not reproduce, so the CPU write visibility is flaky: the pattern writes followed by a sparse readback (8 words) can leave the last words of the 1 KiB row in the write-combining buffer. A full drain (readback of the last word, DSB, a short delay) is needed before a GPU job reads CPU-written framebuffer memory.
- **Shot 1 (CPU pattern + readback at (64, 64), then the GPU fill of 256 x 256 with colour 0xff3366cc, then the CPU readback):** the CPU reads ZERO at all eight sample points after the job (corners and outside).
- **Shot 2 (GPU read of (64, 64) without a CPU pattern):** the output page words differ from the sentinel and the CPU view is 0 as well: memory at (64, 64) holds zeros after the fill job. The pattern the CPU wrote there before the job is gone, so **the GPU fill WRITES, but the value written is 0, not 0xff3366cc**: the colour (common dword 2) or its patch (f3fb patches the blob copy at F3_HDR + 0x1248; f3_job copies the image from hdr + 0x1000) does not reach the kernel, or the stride/dst words are patched wrong. A black block at (64, 64) and a black band at (512, 256) may now be on the panel (user: the dashboard looks more readable).
- Next: check how the colour reaches the kernel (the blfillcs output-page test passed with the colour in the image directly; the f3fb path patches it afterwards), and drain the CPU WC writes properly.

### Batch FB5 result (2026-12-02, module h113, log `j81-gpu-run-20261129-multi-fb5`): the GPU can READ but not WRITE the display framebuffer

Check `research/2026-12-02-j81-batchFB5-check.txt`. f3fb (GPU fill through the mapping at VA 0x4000_0000), the CPU reading the target directly:
| shot | target | colour | CPU readback (TL, TR, BL, BR) |
|---|---|---|---|
| T1 | a second dma_alloc_coherent TEST page (PTE 0 replaced) | 0xff3366cc | **ff3366cc x 4** (outside pixel 0) |
| T2 | a normal kernel page (get_zeroed_page + dma_map_single) | 0xff00cc66 | **ff00cc66 x 4** |
| V1 | the REAL framebuffer, 256 x 200 block at (512, 1024) | 0xffff0000 | **0 x 8** (nothing written) |
So the GPU fill and the colour patch work (the FB4 zeros were not the colour parameter), writes into ordinary RAM (our coherent page and a normal kernel page) are visible to the CPU, but **writes into the iBoot display framebuffer through the same mapping and flags never appear**, while GPU READS of it work (FB3/FB4, all rows). The display carve-out is readable but write-protected for the GPU (a memory-side write block; no fault). The dashboard 'sharper' look was not the GPU. Design: W1 (request 86): the GPU renders into memory we own, the CPU copies the damage rectangles to the framebuffer in a separate step. Remaining: the CPU write-visibility drain (a sparse readback is not always enough), the copy speed, and whether the user saw a red block on the panel (the CPU readback says no).

### Request 87 result and batch PB1 (2026-12-02, module h114, log `j81-gpu-run-20261129-multi-pb1`)

Request 87 (researcher): the non-empty tile stalls between "TE1 stream read issued" and "tile retired"; the TE1 read is real (TEXAS 0x1430 = 0xd001 decodes as a read fault on PM catalogue 13 = TE1); our flag 0x90 equals Orchard A10's working last on-screen tile; PM control +0 (0 -> 1) is written by the finalize op (a consequence of completion); ranked tests: EOR on Z3, JONES_IDLE 0x8328 bit polls on H1 (IPP 0x20, PM 0x08, BIF 0x01, MMU 0x800, TILING 0x40), BIF_STATUS_MMU 0x1358, flag-byte variants, all 16 tiles non-empty, macrotile array word 0.
Batch PB1 (six firmware-poll shots, all ran; parked PC c0144d00 = blocked in the poll, c0144d74/c0144d7c = passed):
- **Q1 Z3 (terminate-only + TE1 zeroed) + EOR poll: PASSES**: EOR sets even when tile 0's stream read faulted, so EOR only means the region walk ended; it does not prove the stream read returned in the normal case.
- **Q2 JONES_IDLE 0x8328 sanity {mask 0, value 0}: passes** (the register is readable by the firmware).
- **Q3-Q6 on H1: IPP 0x20, PM 0x08, BIF 0x01, MMU 0x800 all BLOCK**: none of these units reads idle at the stall (if a set bit = idle, the units are busy, including BIF and MMU: a memory request may be outstanding and the PM holds the tile). The polarity needs a control: batch PB3 runs the same bits on the render that completes (H0) plus TILING 0x40 and BIF_STATUS_MMU 0x1358 on H1. Module h114 also adds host patches for PB2 (flag-byte value from header +0x3d8, all-16-tiles flag 0x400000, macrotile word 0 flag 0x800000, PM control +0 flag 0x1000000); batch PB2 prepared.

### Batch PB3 result (2026-12-02, module h114, log `j81-gpu-run-20261129-multi-pb3`): the stall is an idle deadlock, no memory request is outstanding

Check `research/2026-12-02-j81-batchPB3-check.txt`. Firmware poll results (a poll that passes lets the job reach the wait; the job's completion shows in the 3D stamp +0x1844 = 1; PA shot M, which passed its poll, has stamp 1; blocked-in-poll shots keep stamp 0 and PC c0144d00):
- **R3-R6: the JONES_IDLE bits (IPP 0x20, PM 0x08, BIF 0x01, MMU 0x800 == bit) BLOCK on the render that COMPLETES (H0)**: the target is red (hardware finished) but the 3D stamp stays 0 (the firmware never left the poll). So after a finished render these bits read 0, and so they did at the H1 stall in PB1: **the JONES_IDLE bits are 0 in both states: they carry no difference**; the polarity must be "1 = busy" (0 = idle), or the bits are not what upstream names. Under "1 = busy" the H1 stall shows every one of IPP, PM, BIF, MMU and (R7) TILING idle, exactly like a finished render.
- **R8: BIF_STATUS_MMU 0x1358 requests == 0 PASSES at the H1 stall**: no MMU request is outstanding.
So at the stall nothing is working and nothing is waiting on memory: the ISP (ACTIVE) waits for a message/handshake that never comes (an idle deadlock): this points to the tile/macrotile bookkeeping (region flag bits, macrotile array, what marks the macrotile's end), not to a hung fetch. Batch PB2 (flag-byte variants, all 16 tiles non-empty, macrotile word 0, module h114) is the next test.

### Batch PB2 result (2026-12-02, module h114, log `j81-gpu-run-20261129-multi-pb2`): none of the bookkeeping variants unblocks the tile

Check `research/2026-12-02-j81-batchPB2-check.txt`. All six shots stall (target 0xdead0001). Delivery verified at the stall from the region-header (g2rgd) and macrotile (g1mt) dumps: P1 tile 0 flag byte 0x80 (bit 4 cleared), P2 0x10 (bit 7 cleared), P3 0xd0 (bit 6 set), P4 all 16 tiles of macrotile 0 non-empty (flags 0x00 x15, 0x90 last, pointers 0: region words 0..7 all zero), P5 macrotile array aux0 word 0 = 80000000 on the terminate-only stream, P6 the same on the real triangle: every one stalls. So the flag byte value (bits 4, 6, 7), the macrotile's tile set and the macrotile 'last' word do not gate the non-empty path. Together with PB3 (idle deadlock, no outstanding MMU request) the remaining candidates are the A8-vs-A9 differences (TE_PSG 0x22000, PM page size +0x34 = 0x1000, 4 blocks) and the pre-0x402 negatives. Batch PC (prepared): TE_PSG 0x22000, TE_PSG + terminate-only, mirrored ring 0x400, S[1] 0x200, aux no bit 62 0x1000, all together.

### Batch PC result (2026-12-02, module h114, log `j81-gpu-run-20261129-multi-pc1`): the re-flown negatives still stall

Check `research/2026-12-02-j81-batchPC-check.txt`. All six triangle shots under 0x628 = 0x402 stall (TA done in all): G1 TE_PSG 0x22000, G2 TE_PSG 0x22000 + terminate-only stream, G3 flag 0x400 (A8 mirrored region ring), G4 flag 0x200 (S[1]), G5 flag 0x1000 (aux without protect bit 62), G6 all together. The TA output is unchanged by the TE_PSG change (g1pb identical to the controls: pool nz 0x15, rgn diff 0x100), so the firmware does not use W+0x3c0 for the TE layout we see. Eliminated now under the correct pixel-task size: flag-byte bits 4/6/7, the macrotile's tile set, the macrotile 'last' word, TE_PSG, S[1], mirrored ring, aux protect bit, ALIST1/TE1 zeroing, PM page return, DISABLE_EOMT, primitive/TSP/PDS contents, ISP_CTL; at the stall the hardware is idle (JONES_IDLE bits as after completion, no outstanding MMU request).

## Request 88 result and batch PD (prepared 2026-12-02, not yet run)

Request 88 (researcher): no real driver (Orchard A8/A9, Apple's A9 kext) touches the PM, free/block lists, control block or records between the TA and the 3D: it builds the set, the TA carries CMD_PM (tag 6), the 3D sits behind CMD_WAIT on the TA stamp; our TA/3D microsequences match Orchard's A9 word for word; our unchanged PM set across the TA (counters +0x20/+0x24 only saved on a PM-id switch; the firmware rebuilds the free list, ascending) is normal. The one inconsistent field: the 3D's scene load reloads S+0x10/+0x30/+0x90 -> 0x1268/0x1270/0x1280, S+0x50/+0x70/+0x98 -> 0x1418/0x1420/0x1428 (+ S+0x00/+0x08 -> two more registers, S+0xa0/+0xa8); **S+0x70 -> 0x1420 (the TE catalogue's companion) reads 0 in both scenes while its VCE companion S+0x50 = 0xc000**. Ranked: read 0x1400..0x1428 and the feedback page PM+0x4040 at the TA end, the stall and after M; host patch S+0x70 (PM control + 0xf0) <- 0x4000/0xc000; the same for S+0x98 (PM control + 0x118); probe-write 0x1420/0x1428; A8 dependency object (3D W+0x14); no host TA wait; separate PM id. Module h115 (h114 + g2pr + patch flags 0x2000000 S+0x70 <- header +0x3dc, 0x4000000 S+0x98 <- header +0x3d4); batch PD (kind fx).

### Batch PD result (2026-12-02, module h115, log `j81-gpu-run-20261129-multi-pd1`): S+0x70/+0x98 are not it either

Check `research/2026-12-02-j81-batchPD-check.txt`. All five triangle shots stall; only S5 (tile 0 empty) renders. Delivery verified by the host reads (g2pr, RGX 0x1400/0x1408/0x1410/0x1418/0x1420/0x1428, PM+0x4040/0x4044) at the stall: control: 0x1400 = 0xc000 (also at the TA end), 0x1418 = 0xc000 (after the kick, from S+0x50), 0x1420 = 0 (S+0x70), 0x1428 = 0 (S+0x98), 0x1408/0x1410 = 0; S1 (S+0x70 <- 0x4000): 0x1420 = 0x4000; S2 (<- 0xc000): 0x1420 = 0xc000; S3 (S+0x98 <- 0x4000): 0x1428 = 0x4000; S4 (both 0xc000): both 0xc000: the 3D scene load picks up the patches, yet every triangle variant stalls. The host reads of 0x14xx are safe. The PM feedback word PM+0x4040 = 0x00000011 appears only after the render that COMPLETES (S5); it is 0 at the TA end and at every stall (the usage feedback is written at completion, not a missing input).

## Request 89 result and batches PE, PF2 (prepared 2026-12-02, not yet run)

Request 89 (researcher): the firmware's 3D context-store op (coremem 0x800090d0) waits for RGX 0x3f8 & 0xc2 == 0xc2 and saves 0x360/0x370 (the ISP's live position; resume writes them to 0x298/0x1c8 and sets ISP_RENDER bit 4); the signature block 0x5000..0x5120 (IFPU_ISP 0x5068, ISP_TPF 0x5040, ISP_PDS 0x5038, PBE 0x5058 ...) and PERF_* 0x6008.. are the other handles but need mappings beyond core_regs (0x4000). Correction to PB3: JONES_IDLE 0x8328 is most likely not implemented on this core (reads 0 everywhere), so "idle deadlock" is not established; BIF_STATUS_MMU 0 is real only if a busy control ever reads non-zero. An empty tile skips the stream/primitive fetches, rasterisation and probably the ISP -> TSP tag-flush handshake; it still runs background, ZLS, end-of-tile, PBE and END_MACROTILE/END_RENDER. The pixel-output words differ from Apple's A8X kext (0x4070: ours 0x408 vs 0x1fc, 0xfd8: 8 vs 4, 0xe080 per cluster: 0x3c3 vs 0) and were tested only before 0x402 (batch ZK). Possible bug in module h115's g2x call 3 (reads 0x8238/0x8388/0x4070 past core_regs). Module h116 (h115 + g2is: 40 core_regs reads 5 x 8, label mIS); batch PE (read-only dumps at the TA end, stall, end; control, H0, H1, three firmware polls), batch PF2 (Apple's set on the triangle, + terminate-only, Orchard's A8 set, 0xe080 = 0 alone, odd PIPE_NUM, Apple's set on the clear).

### Batch PE result (2026-12-02, module h116, log `j81-gpu-run-20261129-multi-pe1`): the ISP position never leaves 0; PM pages not returned; two SIDEKICK units busy

Check `research/2026-12-02-j81-batchPE-check.txt` (mIS = 5 snapshots x 8 host reads per shot: TA end, stall, end). Shot 1 = triangle stall, 2 = H0 (tile 0 empty, renders), 3 = H1 (terminate-only, stalls). All host reads safe (all offsets < 0x4000).
| register | TA end | stall (triangle) | stall (H1) | H0 after the render |
|---|---|---|---|---|
| 0x1038 ISP_STATUS | 0 | 3 (ACTIVE + EOR) | 3 | 3 |
| **0x360** (ISP live position, per request 89) | 0 | **0** | **0** | **0x0000ffff** |
| 0x370 / 0x298 / 0x1c8 | 0 | 0 | 0 | 0 |
| 0x3f8 (context-store ready bits) | 0xff | 0xff | 0xff | 0xff |
| **0x388** | 1 | **0** | **0** | **1** |
| **0x348 / 0x350** | 0x2a / 0 | **0x2a / 0x2a** | 0x2a / 0x2a | **0x3f / 0x3f** |
| **0x3a0 / 0x3a8** | 0xc / 0 | **0xc / 0xc** | 0xc / 0xc | **0 / 0** |
| **0x2000 / 0x2008** | 9 / 0 | **9 / 9** | 9 / 9 | **0 / 0** |
| 0x218 / 0x230 / 0x398 | 0 | c0150000 / 0a800040 / 0xc | same | same |
| 0x8 CLK_STATUS | 0x600000 | 0x600101 | 0x600100 | 0x600000 |
| **0x1040** (unit 0) | 0x1f | **0x1e** | **0x1f** | 0x1f |
| **0x3c8 SIDEKICK_IDLE** | - | **0x6a** | **0x6a** | **0x7e** (bits 2 and 4 clear at the stall) |
| 0x3898 | - | 0xe3 | 0xff | 0xff |
| 0x1358, 0x12d0, 0x1430/0x1438 | 0 | 0 | 0 | 0 |
Polls: unit 1 0x1038 ACTIVE-clear BLOCKS (ACTIVE set on unit 1 or not banked); 0x3f8 & 0xc2 == 0xc2 passes.
**Reading:** at the stall the ISP position register 0x360 is still 0 (a finished render reads 0xffff): the ISP never moves past the start of tile 0 in the non-empty path; 21 PM pages (0x3f - 0x2a) stay unreturned (0x348/0x350 = 0x2a vs 0x3f after completion, 0x3a0/0x3a8 = 0xc, 0x2000/0x2008 = 9 vs 0); two SIDEKICK_IDLE units (bits 2 and 4) stay busy; 0x388 drops 1 -> 0. The terminate-only tile has unit-0 0x1040 bit 0 set (0x1f) while the triangle does not (0x1e). PF2 (Apple's pixel-output words) still prepared.

### Batch PF2 result (2026-12-02, module h116, log `j81-gpu-run-20261129-multi-pf2`): THE FIRST TRIANGLE RENDERS ON THE A8X

Check `research/2026-12-02-j81-batchPF2-check.txt`. Under 0x628 = 0x402, with **Apple's pixel-output words** (ISP_CTL 0x0003700f, 0x4070 = 0x1fc, 0xfd8 = 4, 0xe080 = 0 for the 8 clusters) the triangle job COMPLETES: g2r good 0x388 (904 words = the clear 0xff0000ff), other 0x78 = **120 words of 0xff00ff00** (the triangle's colour), no sentinel left, the 3D wait passes. The target memory is **Morton-twiddled** (x on even bits, y on odd bits): decoded, the 120 green pixels are exactly the triangle (8,8) (24,8) (8,24) with the top-left rule (15 + 14 + ... + 1 = 120 pixels):
```
row 8:  ........###############.........
row 9:  ........##############..........
  ...
row 22: ........#.......................
```
| shot | words | result |
|---|---|---|
| F1 | Apple's full set (triangle) | **RENDERS the triangle** |
| F2 | Apple's set + terminate-only stream | stalls (no primitive) |
| F3 | Orchard A8 set (0x1fc, 0xfd8 = 0, 0xe080 = 0, ISP_CTL ours) | stalls |
| F4 | 0xe080 = 0 alone | stalls |
| F5 | odd PIPE_NUM ISP_CTL 0x0023100f | stalls |
| F6 | Apple's set on the empty-scene clear | renders (control) |
So the missing piece for the non-empty path was in Apple's A8X pixel words: since F3 (0x4070 = 0x1fc, 0xfd8 = 0, 0xe080 = 0) and F4 (0xe080 = 0) stall, the key is **ISP_CTL = 0x0003700f (eight pipes, PIPE 7) and/or 0xfd8 = 4**. This ran before only under 0x202 (batch ZK), where the end-of-tile size stalled everything. Batch PG (prepared) bisects: ISP_CTL alone, 0xfd8 alone, both, + 0x4070, + 0xe080 repeat.

### Batch PG result (2026-12-02, module h116, log `j81-gpu-run-20261129-multi-pg1`): ONE WORD: RGX 0xfd8 = 4

Check `research/2026-12-02-j81-batchPG-check.txt`. Bisect of Apple's A8X pixel-output words on the triangle (0x628 = 0x402):
| shot | words changed from ours | result |
|---|---|---|
| H1x | ISP_CTL 0x0003700f only | stalls |
| **H2x** | **0xfd8 = 4 only** | **RENDERS the triangle (120 pixels of 0xff00ff00)** |
| **H3x** | ISP_CTL + 0xfd8 = 4 | **renders** |
| H4x | ISP_CTL + 0x4070 = 0x1fc | stalls |
| **H5x** | ISP_CTL + 0xfd8 + 0x4070 (0xe080 left at 0x3c3) | **renders** |
| **H6x** | Apple's full set again | **renders** (repeatable) |
**The single missing piece for non-empty tiles is RGX 0xfd8 = 4 (3D record W+0x3c8, blob GFX header +0x88): ours was 8 (Orchard's A9 value); the A8 uses 0.** ISP_CTL 0x0003700f, 0x4070 = 0x1fc and the per-cluster 0xe080 = 0 words are not needed. So with EVENT_PIXEL_PDS_INFO 0x628 = 0x402 and 0xfd8 = 4 the 3D renders both the clear and a non-empty tile (the first triangle). Batch PF2's F3 (0xfd8 = 0) stalled and F5 (ISP_CTL odd only) stalled, consistent: 4 is the A8X value; 0 and 8 stall.

## Request 91 result and batch PH (prepared 2026-12-02, not yet run)

Request 91 (researcher): RGX 0xfd8 is a per-ISP tile-slot / output-partition count (no open source names it; Apple's kext computes (f + 1 > 3) ? (f + 1) >> 1 : 1 from ISP_CTL's PIPE_NUM f: f = 7 -> 4, the f = 5 flag -> 3, partition mode -> 1, never 0; Orchard's A9 writes the pixel-output partition count 8; so 0 = no slot and 8 > what the A8X implements, the ISP waits on a slot that never frees; keep 4 for one RGBA8 target at 1x, unknown for MRT/MSAA/wider). SIDEKICK bits 2 and 4 are GARTEN and BIF128 (symptoms). **The layout is chosen in PBE word 0 (W+0x158 -> 0x1510): memlayout bits 32-33 (0 linear, 1 twiddle_2d), linestride bits 34-49 in 2-pixel units ((stride_px - 1) >> 1); word 1 (W+0x160 -> 0x1550): maxclip, log2 sizes for twiddled**; our word 0 high dword 0x02000001 has bit 32 set = twiddled (explains the Morton target); linear 1536 x 2048 BGRA8: word 0 = 0x02000bfc60a00000 (RGBA order 0x02000bfc68800000), word 1 = 0x000005ff000007ff. Correction: the Morton bit order is NOT established (the symmetric g5i triangle cannot tell x from y; Orchard's A10 says y bit first): test an asymmetric triangle or use linear. **The researcher also corrects his requests 81-88: the non-empty-tile stall was 0xfd8 = 8; the TA output, PM set, region headers and macrotile array decoded in 76-88 were right.** Roadmap (t3): larger targets follow Orchard's s8003_rt_derive (256 x 256 keeps the 4 x 4 macrotile grid and ISP_RGN 0x14; above 512 px macrotiles become 8 x 8 tiles; 1536 x 2048: mx 12, my 16, ISP_RGN 0xf0, 0xf18 = 0x000c0010, region 15360 B, TPC 32 KiB, terminate 00bc003f, needs a 12 MiB target and a ~98-block pool, more than the 8 MiB region); several triangles/colours/varyings/depth/texture steps; t4 = a ranked Linux driver plan. Batch PH: control, LINEAR 32 x 32 target (PBE word 0 high 0x0200003c, word 1 0x0000001f0000001f), 0xfd8 = 1, 2, 3 (expect render) and 5 (expect stall).

### Batch PH result (2026-12-02, module h116, log `j81-gpu-run-20261129-multi-ph1`): linear target works; 0xfd8 = 1..5 render

Check `research/2026-12-02-j81-batchPH-check.txt`. All six shots rendered the triangle (120 pixels of 0xff00ff00, 904 of the clear):
- **J2: LINEAR 32 x 32 target (PBE word 0 high dword 0x0200003c = memlayout 0 + linestride (32 - 1) >> 1, word 1 = 0x0000001f0000001f):** renders, and the target is ROW-MAJOR: `j81_show_target.py LOGDIR 2 linear` shows the clean triangle (8,8) (24,8) (8,24), first triangle word at index 0x108 = row 8, x 8. The researcher's PBE-word-0 layout rule is confirmed; the Morton/twiddled target is gone with the linear words.
- **J1 (0xfd8 = 4, twiddled) renders** (control). **J3, J4, J5 (0xfd8 = 1, 2, 3) render** as predicted. **J6 (0xfd8 = 5) ALSO renders** (the researcher expected a stall): so 1..5 work; 0 (batch PF2/PX) and 8 (original) stall; the threshold lies at 6, 7 or 8.
Builder: `J81_RT_LINEAR=1` (new) writes the linear PBE words for the payload's rt_w x rt_h (linestride bits 34-49 = ((w - 1) >> 1) << 2 in the high dword, maxclip low = h - 1, high = w - 1); with the defaults 0x628 = 0x402 and 0xfd8 = 4 (`J81_3D_DEFAULTS`). Verified in a fresh g5i blob: PBE words 0x68800000, 0x0200003c, 0x1f, 0x1f; 3D 0x402 / 0x4.

## Batch PD3 prepared (2026-12-02, module h117): the triangle on the panel

Module h117 = h116 + `f3draw3` (HOST WRITE to the display framebuffer, CPU only): the 32 x 32 linear 3D target (F3_TGT, RGBA8 bytes) scaled by an integer factor to the framebuffer at (x0, y0) (blob header +0x3c0/+0x3c4/+0x3c8; default (64, 64) x8); runner kind `fd` = a 3D shot (level 16) + f3draw3 as the last step. Blobs `g5iLIN` (x8 at (64, 64)) and `g5iLIN2` (x12 at (400, 400)) are g5i with the builder defaults (0x628 = 0x402, 0xfd8 = 4) and `J81_RT_LINEAR=1`. The GPU renders into our own memory and the CPU copies (the GPU cannot write the display framebuffer: batch FB5). `boot/j81_batch_pd3.sh`: dashboard stopped, photograph the panel.

### Batch PD3 result (2026-12-02, module h117, log `j81-gpu-run-20261129-multi-pd31`): the 3D triangle drawn to the panel

Check `research/2026-12-02-j81-batchPD3-check.txt`. Both shots rendered on the GPU (g2r: 0x388 clear words + 0x78 = 120 triangle words 0xff00ff00, first triangle word at index 0x108 = row 8, x 8: the LINEAR target) and the CPU step f3draw3 reported ok = 1: shot 1 wrote 0x10000 pixels (256 x 256, x8) at (64, 64), shot 2 wrote 0x24000 pixels (384 x 384, x12) at (400, 400) in the 1536 x 2048 framebuffer (first target word 0xff0000ff, the red clear). The GPU renders into our own memory, the CPU copies (the GPU cannot write the display). The panel should show a red square with a green right triangle at both places (photograph).

### THE FIRST GPU-RENDERED IMAGE ON THE PANEL (2026-12-02, user-confirmed)

After batch PD3 the user saw only the dashboard: f3draw3 (CPU write to the PHYSICAL framebuffer) flashed for an instant and the console layer (simpledrm fbdev shadow buffer) redrew over it. Drawing the same GPU render through /dev/fb0 with `python3 boot/gpu_show.py artifacts/live/private/j81-gpu-run-20261129-multi-pd31 --scale 8` (writes with dd through /dev/fb0, below the dashboard at y = 1152, plus the module's debug-mark band) **made the images stay: the user sees them ("now I see them!")**: two labelled 256 x 256 red squares with a white border and the green right triangle, rendered by the A8X 3D pipe (TA bins the triangle, 3D draws it into our linear 32 x 32 target, the CPU copies it through the console layer). Recipe for any 3D shot: build the blob with the builder defaults (0x628 = 0x402, 0xfd8 = 4) and `J81_RT_LINEAR=1`, run a kind with g2tgt steps (level >= 3), then `boot/gpu_show.py LOGDIR --scale N`. The module's own f3draw3 should not be used while the console is running (it is overwritten); the GPU cannot write the display framebuffer (FB5), so GPU -> own memory -> CPU copy through /dev/fb0 is the path.

Photo of the panel (user, 2026-12-02 14:11): `research/images/2026-12-02-j81-first-gpu-triangle-on-panel.jpg`: the dashboard text with two red 256 x 256 squares with white borders, each with the green right triangle (right angle at the top-left, wide top edge narrowing to a point at the bottom-left, stair-stepped hypotenuse = the 32 x 32 target pixels scaled x8), exactly the geometry decoded from the target (rows 8..22, 15 pixels down to 1).

## Larger render target: batch T256 prepared (2026-12-02, module h118)

Following request 91's roadmap a1 (256 x 256): `boot/j81_gfx_resize.py IN.gfx OUT.gfx NAME [SIZE] [--rgb]` edits the g5i payload: rt_w/rt_h, tiles, TA block W+0x3ac = 0x00ff00ff and W+0x3b0 = 0x00007007, the VDM/PPP page TERMINATE0 (+0x100) = 0x001c0007, REGION_CLIP0/1 (+0x174/+0x178) = 0x80000007 / 7, the four viewport words = 128.0 (0x43000000), and with `--rgb` swaps R and B of the clear colour so the raw target bytes (R, G, B, A) read as the display's B, G, R, X. Built with `J81_RT_LINEAR=1` (PBE word 0 high 0x020001fc: linestride (256 - 1) >> 1 = 127, word 1 = 0xff / 0xff) and the A8X defaults (0x628 = 0x402, 0xfd8 = 4); blob flag bit 27 = a 256 KiB target (module h118: `f3_tgt_off` = F3_TGTBIG 0x480000, PT0B entries 0x40..0x7f at VA 0x240000..0x27ffff, sentinel 0x40000 bytes, g2r/g2tgt bounds 65536 words) and a read-only binary sysfs attribute `/sys/devices/j81-gpu/f3_tgt` with the target bytes. The triangle now spans (64, 64) (192, 64) (64, 192) = 4 x 4 tiles of the 8 x 8 tile target. `boot/j81_show_big.py` copies the target to the panel through /dev/fb0 after the run. Risk noted by the researcher: 0xfd8 may be size-dependent (A10 ISP_ZLS_PIXELS formula (w-1) | (h-1) << 15 = 0x007f80ff would be the second try).

### Batch T256 first attempt (2026-12-02, module h118, log `j81-gpu-run-20261129-multi-t256a`): the TA does not complete on 256 x 256

The first 256 x 256 run failed at g2fr with `g2fr-ta-not-done`: the TA job's lane entry was consumed (consumer 1 == producer 1) but the TA stamp stayed 0 over 12 polls (a failed step ends the run, the iPad resets). Suspect: the PM pool: 2 slices x 8 x 16 KiB = 64 frames; the 32 x 32 triangle used 33 of 64 frames and 64 tiles of a triangle covering 4 x 4 tiles overflow it (PM out-of-memory, event bit 7: the TA cannot finish). Module h119 (h118 + blob flag bit 28 = 4 slices: 128 frames, slices 2 and 3 at F3_PMPOOL2 0x500000; control +0x1c/+0x20/+0x24/+0x54/+0x58 scale with the slice count); batch T256 now uses blob `g5i256LIN4` (flags 27 + 28).

### Batch T256 second attempt (2026-12-02, module h119, log `j81-gpu-run-20261129-multi-t256b`): still `g2fr-ta-not-done` with 128 PM frames

The 4-slice PM pool (PM +0x20 now reads 0x80 = 128 frames) did not help: the TA lane entry is consumed (cons = prod = 1) and the TA stamp stays 0 over the 12 polls; the run ends at g2fr. So the PM pool size was not the cause (or not the only one). Batch LADDER (prepared): 64 x 64 (2 x 2 tiles), 128 x 128 (4 x 4 tiles), 256 x 256 (8 x 8 tiles), each a full TA + 3D run, to find the size at which the TA stops completing. `boot/j81_gfx_resize.py` guesses (TERMINATE0 (tx - 1) << 18 | (ty - 1), REGION_CLIP0/1 low bits = tx - 1 / ty - 1, viewport size/2) come from request 91's a1 row for 256; the 32 x 32 payload's own TERMINATE0 was 0x001c0000 (clip_right 7 with one tile), so these clip words are the first suspects.

## Batch LD1 (2026-12-02): size ladder 64, 128, 256 (module h119, blobs g5i64LIN4 / g5i128LIN4 / g5i256LIN4)

Check output: `research/2026-12-02-j81-batchld1-check.txt`. All three shots ran g1ta and g2fr (no `g2fr-ta-not-done` this time; earlier 256 runs had it).
- 64 and 128: identical firmware behaviour. Event ring producer 3, firmware context words change (pc c0144d00 -> c0144d68, the poll passed), the result buffer still holds the sentinel (compute read-back FAIL is expected for this kind).
- 256: event ring producer 4 (21 non-zero words, last word 81810581), and **0 of 186 context words change** between 5 ms and the stall, so the firmware context never advances.
- So the break is between 128x128 and 256x256, and the 256 case differs at the firmware-context level, not only in the TA output. Next: 192 (and 160/224) to pin the threshold, and compare the clip/tiling words (TERMINATE0, REGION_CLIP) at 256.

## Batch LD2 (2026-12-02): 160 / 192 / 224 (module h119)

Check output: `research/2026-12-02-j81-batchld2-check.txt`. Only shot 1 (160x160) appears in the log (1 of 3 shots seen, run ended rc=0 afterwards); the 192 and 224 shots did not run.
- **160x160 already shows the 256 pattern**: event ring producer 4 (21 non-zero words, last 81810581) and 0 of 186 firmware context words changed. 64 and 128 showed producer 3 and context changes.
- The tile size is 32 px, so 129..160 px are all 5x5 tiles. The break is therefore between **4x4 tiles (128) and 5x5 tiles (160)**, not a byte-size or pool limit (160x160x4 = 100 KiB).
- Hypothesis (untested): the per-ISP tile-slot count RGX 0xfd8 = 4 (blob header +0x88) that fixed the 32x32 case; with more than 4 tiles per axis the value 4 may be too small. Earlier: 1-5 render, 0 and 8 stall (threshold 6-8) on the 1-tile case, so it needs re-testing with 5x5 tiles.
- Next: 160x160 with 0xfd8 = 5, 6, 8 (one boot, three shots), and a 128 control.

## Batch LD3 (2026-12-02) and the 128 vs 160 comparison

LD3 (160x160, 0xfd8 = 5/6/8, then a 128 control): shot 1 (0xfd8 = 5) failed at g2fr with `g2fr-ta-not-done` (the TA stamp never came) and the run ended; 0xfd8 = 6 and 8 did not run. So 0xfd8 = 5 does not help at 160 and makes the TA fail earlier than the plain 160 run (which reached the 3D stall). The tile-slot hypothesis is not ruled out for 6/8 but looks unlikely.

Blob diff 128 -> 160 (21 words): only the size-dependent words changed, all as the resize formulas predict: rt_w/h (0x80 -> 0xa0), size 0x4000 -> 0x6400, scale floats, clip (0x7f -> 0x9f), PBE linestride (0xfc -> 0x13c), TA tiling 0x3003 -> 0x4004, TERMINATE0 0xc0003 -> 0x100004, REGION_CLIP 3 -> 4, viewport 64.0 -> 80.0. The macrotile grid (0xf18 = 0x00040004), region headers, TPC and ISP_RGN are identical by design.

TA output comparison (LD1 shot 2 = 128, LD2 shot 1 = 160, from the check files):
- 128: tile-0 flag byte 0xb0, pool pages used 0, S record +0x80 region differs; event ring producer 3, firmware context advances.
- 160: tile-0 flag 0x90, 21 pool words, producer 4 (extra ring entry, last word 0x81810581), firmware context frozen. This TA output equals the 32x32 working fingerprint (0x90 / 0x15 / producer 3) except for the extra ring entry.
- 64 (LD1 shot 1) shows the normal 0x90 fingerprint too.
- So 128 is NOT a clean control for a normal non-empty tile 0: its TA output differs (0xb0, no pool use), probably because the scaled triangle covers tile 0 differently. 64 is the real working case.
- Conclusion: the break is between 64 (2x2 tiles) and 160 (5x5), and the first ladder's "128 works" is weaker than it looked. Untested: 96 (3x3 tiles) and a 128 with the triangle kept at the 64x64 size.

## Batch LD4 (2026-12-02): 128 target with the 64x64 triangle, then 96 (module h119)

Check output: `research/2026-12-02-j81-batchld4-check.txt`. Shot 1 (g5i128vp64LIN4: 128x128 target, tiling 0x3003, viewport 32.0, i.e. the working 64x64 triangle) **failed at g2fr with `g2fr-ta-not-done`** (TA stamp never came); the run ended, so the 96 shot did not run.
- Same failure as LD3 shot 1 (160 with 0xfd8 = 5) and as the first 256 runs. In both failing shots the g1pb line reads PM+0x20 = 0x80, PM+0x24 = 0x7f, pool pages used 0 (the TA consumed nothing). In the passing LD1/LD2 shots the same line read 0x40 / 0x3f (after the TA).
- Compared with LD1 shot 2 (128x128, viewport 64.0, TA completes): the only blob difference is the four viewport words (64.0 -> 32.0) and the name. So **with the same 128 target, the smaller triangle (tile 0 non-empty, flag 0x90 case) fails in the TA, and the larger triangle (tile 0 flag 0xb0) completes**. The target size alone is not the limit.
- Together with the earlier ladder: 64x64 target + 64x64 triangle works; 128 target + big triangle completes the TA with an odd (empty-looking) tile 0; 128 target + small triangle: TA never completes; 160 + big triangle: TA completes, 3D context frozen; 160 + 0xfd8 = 5: TA never completes.
- Working hypothesis: a non-empty tile 0 on a target with more than 2x2 tiles breaks the TA/3D handoff; what differs from 64x64 is the tiling words (TA W+0x3ac/0x3b0, TERMINATE0, REGION_CLIP) or the PBE clip/stride. Untested: 96 alone, and 64 with the viewport words of other sizes.

### Blob diff 64 -> 128vp64 -> 128 (hardware-free, after LD4)

- 64 -> 128vp64 (TA never completes): size words, clip, PBE stride, TA tiling 0x1001 -> 0x3003, TERMINATE0 0x40001 -> 0xc0003, REGION_CLIP 1 -> 3, flags 0x10000000 -> 0x18000000. All expected.
- 128vp64 -> 128 (TA completes): **only the four viewport words** (32.0 -> 64.0).
- So with identical tiling/clip/PBE words, the TA completes or not purely on the triangle's screen extent. Pattern so far: the TA completes when the triangle spans the whole target (64/vp32, 128/vp64, 160/vp80, 32/vp16) and not when it spans a quarter of a 128 target (128/vp32); 160 + 0xfd8 = 5 is a separate failure. g1pb PM+0x20 reads 0x80 in the failing shots and 0x40 in the passing ones, so it reads as a "TA ran" indicator, not a pool-size setting (the flag is the same in both).
- Hypothesis: a prebuilt structure (region headers / TPC / macrotile array, 'identical by design' across sizes) assumes the triangle covers the whole render area; a triangle covering only part of a larger target touches tiles the structure does not describe, so the TA stalls. Decisive cheap test: 64 target with vp 16 (same tiling as the working 64 case, only the triangle shrinks).

## Batch LD5 (2026-12-02): 64 target with a 32x32 triangle (viewport 16.0)

Shot 1 failed at g2fr with `g2fr-ta-not-done` (run ended rc=1; shots 2 and 3 did not run). The 64 target with the full-size triangle (viewport 32.0) completes. So the TA failure follows the triangle's extent on the same target and tiling: the hypothesis (prebuilt region/TPC/macrotile structures assume the geometry covers the whole render area) is supported, not proven. Request 94 filed with the researcher (`to-builder/2026-12-02-j81-research-ta-region-structs-1`): what a real driver writes for a part-covering triangle, and the cheapest decisive test.

### Batch POOL (request 94 follow-up, prepared 2026-12-03, not run)

Flags check (blob word at 0x1003f0): g5i64LIN4 / g5i64vp16LIN4 / g5i64vp24LIN4 = 0x10000000 (bit 28 set); g5i96..256LIN4 and g5i128vp64LIN4 = 0x18000000; g5i256LIN = 0x8000000. So the blobs on disk match the log, and the 64 control carries bit 28, which conflicts with its 0x40 (2-slice) g1pb dump in LD1 (the reviewer's point; unresolved offline). Decisive test (request 94 rank 1): `boot/j81_batch_pool.sh`, shot 1 = g5i64vp16P2 (LD5 blob, flags 0), shot 2 = g5i64P2 (64 control, flags 0), shot 3 = g5i32P4 (32 x 32 g5i blob with flags 0x10000000). Pool is the cause if 1 completes and 3 fails.

**Batch POOL result (2026-12-03).** Shot 1 (64 target, viewport 16.0, flags 0 = 2-slice pool, g1pb PM+0x20 = 0x40) still failed at g2fr with `g2fr-ta-not-done`; the run ended, shots 2 and 3 never ran. So the 4-slice pool is **not** the cause: the same blob that fails with 4 slices fails with 2. What remains is the part-covering triangle (or the viewport change) itself. Check file: `research/2026-12-03-j81-batchpool-check.txt`.

**Blob diff vp16 vs 64 control (2026-12-03):** g5i64vp16LIN4 and g5i64LIN4 differ in exactly 4 words, blob 0x10317c/0x103180/0x103184/0x103188 (VDM/PPP viewport words), 0x42000000 (32.0) -> 0x41800000 (16.0). Everything else is identical, so the viewport value alone decides pass vs `g2fr-ta-not-done`. Open observation: all four words are written as the same value, so scale and offset may only agree at 32.0 by coincidence. Filed request 95 (`to-builder/2026-12-03-j81-research-viewport-ta-hang-1`).

### Request 95 result and batch VIEWPORT (prepared 2026-12-03, not run)

Researcher: the viewport words are Mesa's order (+0x17c x offset, +0x180 x scale, +0x184 y offset, +0x188 y scale; offset = scale = size/2 at origin, so no coincidence) and feed only the vertex transform; vp16 is a legal viewport. No run with a live multi-tile TE screen has ever completed the TA: every "passing" ladder shot (LD1 64/128/256, LD2 160) dumps the 32x32 scene (lanes 8/24 px, one-tile screen) although the 64/160/256 blobs were rebuilt at 15:36 and LD1 ran at ~21:36. So "64 works" is unestablished. Rank 1: re-run g5i64LIN4 unchanged with the dumps. If it hangs, bisect W+0x3b0 / 0x3ac / TERMINATE0 / REGION_CLIP one word at a time from the 32x32 words. Batch `boot/j81_batch_viewport.sh`: g5i64LIN4 unchanged, g5i64o32s16 (offset 32, scale 16), g5i64o44s16 (offset 44, scale 16).

### Batch VP1 result and batch BISECT (2026-12-03)

VP1 shot 1 = the on-disk g5i64LIN4 unchanged (flags 0x10000000, viewport 32/32): **failed g2fr-ta-not-done**; g1pb `mK~=00000080,0000007f,c014c0ec,00000009,...` (4 slices, 9 pool pages used; LD5 had 0, the 32x32 pass has 21). The run ended, shots 2 and 3 (offset/scale variants) never ran. So the 64 control never worked: no multi-tile TA run has ever completed (request 95 rank 1 outcome "hangs"). Check file `research/2026-12-03-j81-batchvp1-check.txt`. Next (request 95 rank 2): `boot/j81_batch_bisect.sh`: baseline g5i64b0 (64 target, the four 32x32 words, vp16) then one word flipped to its 64 value per blob (bt tiling 0x1001, bc render clip 0x3f003f, be TERMINATE0 0x40001, br REGION_CLIP 0x80000001/1). Not run yet.

**Batch BISECT result (BS1, 2026-12-03).** Shots 1-3 passed the TA (g2fr completed, g1pb PM+0x20 0x80, **21 pool pages**, the working fingerprint): baseline g5i64b0 (64 target, 32x32 words, vp16), bt (TA tiling 0x1001), bc (render clip 0x3f003f). Shot 4, **be (TERMINATE0 0x1c0000 -> 0x40001), failed g2fr-ta-not-done with 0 pool pages**; shot 5 (br, REGION_CLIP 0x80000001/1) never ran. So on the 64 target the TA tiling and render clip words are fine; TERMINATE0 0x40001 (the value derived for 64) is what stops the TA. Check file: `research/2026-12-03-j81-batchbs1-check.txt`. Open: REGION_CLIP untested; TERMINATE0 may need a matching value in another word (researcher: 64x64 expected 0x00040001, so this is unexpected, or the 32x32 TERMINATE0 0x1c0000 field layout differs).

Filed request 96 (`to-builder/2026-12-03-j81-research-terminate0-1`): the TERMINATE0 field layout, Orchard's formula for 32/64/128/256, coupling to other words, ranked tests (REGION_CLIP alone, plausible TERMINATE0 values).

### Batch TERM (prepared 2026-12-03, while request 96 is open)
Baseline g5i64b0 with: shot 1 REGION_CLIP 0x80000001/1 (g5i64br), 2 TERMINATE0 0x00040000 (g5i64e40), 3 0x001c0001 (g5i64e1c1), 4 0x00000001 (g5i64e1). `boot/j81_batch_term.sh`.

**Batch TERM result (TM1, 2026-12-03).** Shot 1 REGION_CLIP 0x80000001/1 on the baseline: **passes** (21 pool pages), so REGION_CLIP is not a problem. Shot 2 TERMINATE0 0x00040000: **fails** g2fr-ta-not-done (0 pool pages); shots 3 (0x001c0001) and 4 (0x00000001) never ran. With BS1 (0x00040001 fails): both TERMINATE0 values with bits 18-20 = 1 instead of 7 hang, 0x001c0000 (bits 18-20 = 7) works. Open: whether bits 19/20 (or the whole 3-bit field = 7) are required, i.e. TERMINATE0 may encode something that must stay 7 on the 64 target. Check: `research/2026-12-03-j81-batchtm1-check.txt`.

### Batch TERMBITS (prepared 2026-12-03, not run)
TERMINATE0 bit isolation on the BS1 baseline: 0x001c0001 (bit 0), 0x00180000 (bit 18 cleared), 0x00140000 (bit 19 cleared), 0x000c0000 (bit 20 cleared); `boot/j81_batch_termbits.sh`. Known: 0x001c0000 passes, 0x00040000 and 0x00040001 hang.

**Batch TERMBITS result (TB1, 2026-12-03).** Shot 1 TERMINATE0 0x001c0001 **fails** g2fr-ta-not-done (0 pool pages); shots 2-4 (bits 18/19/20 cleared) never ran. So **setting bit 0 alone hangs the TA** (0x001c0000 passes, 0x001c0001 hangs). TERMINATE0 values seen: 0x001c0000 pass; 0x001c0001, 0x00040000, 0x00040001 hang. So bit 0 must be 0, and bits 18-20 = 1 (with bit 0 clear) also hang, i.e. more than one field matters; or any change from 0x001c0000 hangs because the word must match another word (the 32x32 TE screen words, which this baseline keeps). Open for request 96. Check: `research/2026-12-03-j81-batchtb1-check.txt`.

### Request 96 result: the resize tool wrote TERMINATE0 to the wrong word (2026-12-03)

VDM page +0x100 is the PPP varying-state header `0x001c0000` (pres_varying_word0|1|2; the stream's first PPP_STATE {0x00000400, 0x00231100} points at it), not TERMINATE0. The real terminate state is the last PPP_STATE {0x00000300, 0x00231800}: +0x800 header 0x02000000, **+0x804 TERMINATE0** (clip_right 26:18, clip_top 17:9, clip_bottom 8:0, tile units, inclusive; 0 for 32x32), +0x808 TERMINATE1. `j81_gfx_resize.py` line 38 wrote (tx-1)<<18|(ty-1) to +0x100 for every size above 32, leaving a malformed block (header 0x00040001 = pres_ispctl + pres_varying_word0 announcing 2 words in a 4-word block). That explains every failing resized blob (T256a/b, LD3, LD4, LD5, VP1, POOL1, BS1 shot 4, TM1 shot 2, TB1 shot 1) and why LD1/LD2 "passed" (they ran unresized words). The pool, partial-coverage and viewport theories are all retired. 0x001c0000 was never a TERMINATE0; request 91's roadmap named the word without an offset.

Correct TERMINATE0 at +0x804: 64 0x00040001, 128 0x000c0003, 160 0x00100004, 256 0x001c0007 (Mesa formula; the A10 capture for 64x64 is 02000000 00040001 00000000).

**Tool fixed** (boot/j81_gfx_resize.py): +0x100 left untouched, +0x804 written, asserts for the 0x02000000 header at +0x800 and TERMINATE0 = 0 in the source. New gfx files in `artifacts/live/private/gfx256f/`, blobs `f3a-blob-20261128lib-g5i{64,128,160,256}FIX_spin256prog` (verified: blob 0x103100 = 0x1c0000, 0x103804 = the values above). Batch `boot/j81_batch_fix.sh` (64, 128, 160, 256). Not run yet. Earlier blobs/gfx built with the old tool (gfx256/, f3a-blob-...g5i*LIN4) are kept as the record, not to be reused for sizes above 32.

### Batch FIX result (FX1, 2026-12-03, module h119): **the TA completes and the 3D renders at 64, 128, 160 and 256**

run rc=0, 4 of 4 shots, no failed step, the iPad stayed up. Request 96's diagnosis is confirmed: with TERMINATE0 at +0x804 (and +0x100 left as the varying header) every resized TA completes. g1pb (PM+0x20 0x80, 4 slices): pool pages 0x1e / 0x24 / 0x2a / 0x3f for 64 / 128 / 160 / 256 (the TA binned a growing scene); the macrotile array non-zero 40/64 for 64. 3D readback g2r (good, sentinel, other, ...): 64: 0xe10 / 0 / 0x1f0 (4096 words, no sentinel left); 128: 0x3820 / 0 / 0x7e0 (16384); 160: 0x57a8 / 0 / 0xc58 (25600); 256: 0xe040 / 0 / 0x1fc0 (65536). So every target word was written, none left at the sentinel. (The compute read-back lines print FAIL as in earlier runs of this blob kind; they are not the 3D check.) Open: confirm on the panel with `boot/j81_show_big.py` (the targets are in `/sys/devices/j81-gpu/f3_tgt` only while the iPad is up after the run), and push to larger targets / the actual display size. Check file: `research/2026-12-03-j81-batchfx1-check.txt`.

**FX1 on the panel (2026-12-03, photo by Martin):** `boot/j81_show_big.py` copied the 256 x 256 target (shot 4, g5i256FIX) to /dev/fb0 at (64, 1152). The panel shows a **green triangle on a blue square**: a right triangle with the right angle at the top-left spanning ~25%..75% of the square, exactly (64,64) (192,64) (64,192) of the 256 target. The blue (expected red) is the display's B,G,R byte order: the blobs were built without `--rgb` (the resize tool's option that swaps the clear colour's R and B); use `--rgb` for display shots. **First correct, full-size 3D render shown on the panel, 8x8 tiles, 256 x 256.** The earlier hangs were all the resize tool's TERMINATE0 mistake (request 96).

### Batch BIG prepared (2026-12-03, module h120, not run)

The 256 KiB target window caps the 3D target at 256 x 256, so 512 needed a module change: **h120** (`kernel/j81-gpu/j81-gpu.c`, commit 6ff7160, `artifacts/live/gcroot-j81-gpu-h120`): blob flag bit 29 (0x20000000) = a 1 MiB target (512 x 512 x 4) at DMA offset 0x600000 (free), VM VA 0x240000..0x33ffff (PT0B entries 0x40..0x13f, clear of the 0x380000/0x390000 scratch pages), sentinel loops and the f3_tgt sysfs attribute sized 1 MiB, g2r/g2tgt word cap 262144. Blobs (fixed resize tool, `--rgb`, flags 0x38000000 = bits 27+28+29): `g5i{256,384,512}RGB_spin256prog` (TERMINATE0 +0x804 = 0x1c0007 / 0x2c000b / 0x3c000f, TA tiling 0x7007 / 0xb00b / 0xf00f). `boot/j81_batch_big.sh`: 256 (control, colour check), 384 (12 x 12 tiles), 512 (16 x 16 tiles). Risk: the 4-slice PM pool is 128 frames; the 256 triangle used 63 pages, so 384 (about 2.25x) is borderline and 512 (about 4x) may overflow the pool (PM out-of-memory stalls the TA); a failing step ends the run and the shot that failed is the answer.

### Batch BIG result (BG1, 2026-12-03, module h120): **256, 384 and 512 all render**

run rc=0, 3 of 3 shots, no failed step, the iPad stayed up. g1pb pool pages 0x3f / 0x66 / 0x99 for 256 / 384 / 512 (so the 4-slice 128-frame pool did not overflow; the "pages" count is non-zero words, not frames); macrotile/TA completed in all three. 3D readback g2r (good, sentinel, other): 256: 0xe040 / 0 / 0x1fc0 (65536); 384: 0x1f860 / 0 / 0x47a0 (147456); 512: 0x38080 / 0 / 0x7f80 (262144). Every target word written, none left at the sentinel. word0 now reads ffff0000 (blue channel set = red on the BGR display: `--rgb` works). The 512 x 512 target was copied to the panel with `boot/j81_show_big.py 64 1152 512` (1 MiB through /sys/devices/j81-gpu/f3_tgt); Martin to confirm the picture. Check file: `research/2026-12-03-j81-batchbg1-check.txt`.

**BG1 on the panel (2026-12-03, photo by Martin):** the 512 x 512 target (1 MiB, `boot/j81_show_big.py 64 1152 512`) shows a **red background with a green triangle**, right angle at the top-left, ~25%..75% of the square: correct geometry and correct colours (`--rgb`). Martin: "Looks fine."

Filed request 97 (`to-builder/2026-12-03-j81-research-fullpanel-1`): what changes for a full 1536 x 2048 panel frame (48 x 64 tiles): the macrotile grid beyond 4 x 4 x 4 x 4 (0xf18, ISP_RGN, TE_MTILE, region/TPC/macrotile/PM-pool sizes), the words that need W and H separately (the tool is square-only), the 12 MiB target vs our 8 MiB DMA region, rendering straight into the display framebuffer mapping (GPU VA 0x4000_0000, stride 6144), and a ranked non-square ladder.

### Non-square support and batch NS (prepared 2026-12-03, not run)

`boot/j81_gfx_resize.py` now takes `WxH` (both multiples of 32, up to 512 per side; `--wide-grid` lifts the limit to 2048 but writes none of the grid-dependent words, unverified). Square output is byte-identical to the previous tool (256/384/512 compared). Per-axis words: rt_w/rt_h, tiles, render clip W+0x3ac = (h-1)<<16|(w-1), TA tiling W+0x3b0 = (ty-1)<<12|(tx-1), REGION_CLIP0/1 = 0x80000000|(tx-1) / ty-1, TERMINATE0 (+0x804) = (tx-1)<<18|(ty-1), viewport (+0x17c x offset, +0x180 x scale, +0x184 y offset, +0x188 y scale) = w/2, w/2, h/2, h/2; the builder already derives per-axis scale words, the PBE line stride from the width and maxclip. `boot/j81_show_big.py` accepts `SIZE` or `WxH`. Blobs `g5i{512x128,128x512,512x256}NS_spin256prog` (flags 0x38000000; PBE word0 high 0x20003fc / 0x20000fc / 0x20003fc, maxclip checked) and `boot/j81_batch_ns.sh` (module h120). Unverified for non-square: the TE_MTILE-like words W+0x3b4/0x3b8, 0xc20, ISP_RGN, 0xf18 (left at the 32 x 32 / 4x4x4x4 values); request 97 asks.

### Batch NS result (NS1, 2026-12-03, module h120): **non-square 512x128, 128x512 and 512x256 all render**

run rc=0, 3 of 3 shots, no failed step, the iPad stayed up. g1pb pool pages 0x3f / 0x3f / 0x5d. g2r (good, sentinel, other): 512x128: 0xe000 / 0 / 0x2000 (65536 words); 128x512: 0xe000 / 0 / 0x2000 (65536); 512x256: 0x1c000 / 0 / 0x4000 (131072). Every target word written, none left at the sentinel; word0 ffff0000 (red with --rgb). So with the grid-dependent words (TE_MTILE-like W+0x3b4/0x3b8, 0xc20, ISP_RGN, 0xf18) left at the 32 x 32 values, a 16 x 4, 4 x 16 and 16 x 8 tile screen all complete the TA and the 3D: those words did not need to change within the 4 x 4 x 4 x 4 grid. The 512 x 256 target was copied to the panel (`boot/j81_show_big.py 64 1152 512x256`). Check file: `research/2026-12-03-j81-batchns1-check.txt`. Next: what changes beyond 16 tiles per side (request 97, pending).

**NS1 on the panel (2026-12-03, photo by Martin):** the 512 x 256 target shows a wide red rectangle with a flattened green triangle (legs 256 x 128 px, right angle at the top-left): correct for viewport scale W/2, H/2.

### Request 97 result (full 1536 x 2048 panel), 2026-12-03

`from-builder/2026-12-03-j81-fullpanel-1-result`. Orchard's `s8003_rt_derive` rule: tx = ceil(W/32), ty = ceil(H/32); tiles per macrotile mx = round_up(ceil(tx/4), 4), my likewise; always 4 x 4 macrotiles. For 1536 x 2048: 0xf18 = 0x000c0010, ISP_RGN (3D W+0xa8) = 0xf0, 3D W+0x38 = 960, TA W+0x3ac = 0x07ff05ff, W+0x3b0 = 0x0003f02f, **W+0x3b4 (TE_MTILE1) = 0x00303024, W+0x3b8 (TE_MTILE2) = 0x00404030, W+0x3bc (0xc20) = 0xc0**, region headers 5*px*py = 15360 B (4 pages), TPC 8*next_pow2(max(px,py))^2 = 32 KiB, TERMINATE0 0x00bc003f (Apple's own capture). No field overflows at 48 x 64 tiles. Our tool left W+0x3b4/0x3b8/0x3bc, 0xf18 and ISP_RGN at the 32 x 32 values, correct only inside the 16 x 16 tile grid. The earlier "pool pages 0x3f/0x66/0x99" are non-zero WORDS, not pages: the 33 pool frames used were identical at 64..512 (the 2-slice pool was enough); one triangle at the panel needs ~43 frames, a full-coverage quad ~125 (4 slices borderline, 8 recommended). 1536 x 2048 does not fit the 1 MiB target window (PT0B ends 0x3fffff): the target must live outside the 8 MiB DMA region (12 MiB), mapped at GPU VA 0x40000000 via the h109 PC[1] tables; PBE word0 for stride 6144 = 0x02000bfc60a00000 (0x02000bfc68800000 with --rgb), word1 = 0x000005ff000007ff. **Direct rendering into the display framebuffer is not possible today** (GPU writes never land, FB5; simpledrm's fbdev shadow overdraws CPU writes, PD3): render into the host buffer and copy rows through /dev/fb0. Ranked ladder (t4): 0 tool regression, 1 plumbing at 512 with the TPC moved, 2 per-axis, 3 544 x 480 (first macrotile jump, ISP_RGN 0x14 control expected to stall), 4 all panel grid words with a 512 x 512 clip into the 1 MiB target, 5 512x1024 / 1024x1024 (first dynamic TE page), 6 the full panel + CPU copy, 7 full-coverage quad 4 vs 8 slices.

### Resize tool v2, module h121 and batch EXT (prepared 2026-12-03, not run)

Following request 97. **Tool v2** (`boot/j81_gfx_resize.py`, commit 8f0bfec) writes the grid words that scale with the size per Orchard `s8003_rt_derive` (mx = round_up(ceil(tx/4), 4), my likewise): TA W+0x3b4 / 0x3b8 (TE_MTILE1/2 = m << 18 | 2m << 9 | 3m), W+0x3bc (mx*my), td_block32 word 0 (0xf18 = mx << 16 | my), td_block64 word 10 (ISP_RGN = mx*my*5/4), plus an `ext_sizes` line (3D W+0x38 = mx*my*5, TPC bytes = 8*next_pow2(max(px,py))^2, region-header bytes = 5*px*py, target bytes). Regression: the 256/384/512 gfx are identical to the v1 output apart from the ext line. At 1536 x 2048 the tool gives exactly request 97's table (W+0x3ac 0x07ff05ff, 0x3b0 0x0003f02f, 0x3b4 0x00303024, 0x3b8 0x00404030, 0xc20 0xc0, 0xf18 0x000c0010, ISP_RGN 0xf0, TERMINATE0 0x00bc003f, ext 960 / 32768 / 15360 / 12 MiB); sizes above 512 need `--wide-grid`. **Builder:** the ext block goes to the blob header page + 0x300 ('EXT1', +4 W+0x38, +8 TPC bytes, +0xc region bytes, +0x10 target bytes). **Module h121** (`artifacts/live/gcroot-j81-gpu-h121`): with the ext block it maps ceil(region bytes / 4096) region-header pages (PT0B 0x10..0x1e), moves the TPC to a window of its own at GPU VA 0x220000 (PT0B 0x20..0x27, DMA 0x700000, zeroed), and takes W+0x38 and the TPC size from the block (TA ch +0x30/+0x444 = the TPC VA, +0x44c = bytes); blobs without the block behave as in h120. **Batch EXT** (`boot/j81_batch_ext.sh`, blobs g5i512EXT, g5i544x480EXT, g5i544x480R14, flags 0x38000000): 512 x 512 (plumbing, TPC moved; must pass), 544 x 480 (first macrotile jump: 0xf18 0x00080004, ISP_RGN 0x28, 8 KiB TPC, 2560 B headers), 544 x 480 with ISP_RGN left at 0x14 (control, expected to stall, last). Not yet built: the 12 MiB target outside the DMA region and its GPU mapping (ranks 4-6).

### Batch EXT result (EX1, 2026-12-03, module h121): **ISP_RGN matters; 544 x 480 renders**

run rc=0, 3 of 3 shots, no failed step, the iPad stayed up. Shot 1 (512 x 512, TPC moved to its own window at VA 0x220000, region headers 2 pages): **passes**, g2r 0x38080 / 0 / 0x7f80 (262144 words), the plumbing check of request 97 rank 1 holds. Shot 2 (544 x 480, mx 8, 0xf18 0x00080004, ISP_RGN 0x28, 8 KiB TPC, 2560 B headers): **passes**, g2r 0x37c88 / 0 / 0x7f78 (261120 words, no sentinel left): the first size above 16 tiles per side renders. Shot 3 (the same 544 x 480 with ISP_RGN left at 0x14, the control): the 3D did **not** stall the run but wrote only 0x4000 words (a 128 x 128 corner: good 0x4000, sentinel 0x3bc00, other 0), exactly the request-97 prediction that a fixed ISP_RGN breaks the 3D above 16 tiles. g1pb pool words 0x99 / 0xa5 / 0xa5; macrotile array 40/64 non-zero in all three. So the Orchard rule (mx*my*5/4) for ISP_RGN is right on this hardware. Last target (the control) copied to the panel. Check file: `research/2026-12-03-j81-batchex1-check.txt`. Next (request 97 rank 4+): all 1536 x 2048 grid words with a 512 x 512 clip window; then the 12 MiB target outside the DMA region.

### Batch WIN prepared (2026-12-03, module h121, not run): the large-screen grid with a 512 x 512 window (request 97 rank 4)

Tool: `j81_gfx_resize.py ... --wide-grid --window 512x512` writes every grid/TA/TE/clip word for the full screen (render size in rt_w/rt_h, TERMINATE0, REGION_CLIP, W+0x3ac..0x3bc, 0xf18, ISP_RGN, ext sizes) but centres the viewport in the window (offset = scale = 256, the triangle spans 128..384) and adds `win_w/win_h` lines; the builder (`j81_f3a_build.py`) uses the window for the PBE stride (word0 high 0x020003fc, 2048 B) and maxclip (511/511) and for the checked word count (+0x14 = 0x40000), and the full render size for the scale words. Regression: 256 and 512 gfx unchanged. Blobs `g5i1024win` (1024 x 1024 screen: TERMINATE0 0x007c001f, 0xf18 0x00080008, ISP_RGN 0x50, headers 0x1400, TPC 0x2000) and `g5ipanelwin` (1536 x 2048: TERMINATE0 0x00bc003f, 0xf18 0x000c0010, ISP_RGN 0xf0, headers 0x3c00, TPC 0x8000, W+0x3ac 0x07ff05ff, W+0x3b0 0x0003f02f, TE_MTILE 0x00303024 / 0x00404030, 0xc20 0xc0), flags 0x38000000. `boot/j81_batch_win.sh`: shot 1 = 1024, shot 2 = panel. Pass = TA completes and the 512 x 512 window fills (g2r 262144 words, none left at the sentinel). Risk (researcher): the PBE may write tiles outside maxclip: a fault above VA 0x33ffff or an iPad reset; the control for that is the 1024 shot (fewer outside tiles) before the panel.

## Batch WIN1 result (2026-12-03): PASS, both shots

Module h121, flags 0x38000000. Shot 1 (1024x1024 grid, 512x512 window) and shot 2 (1536x2048 panel grid, same window): TA completed, no `g2fr-ta-not-done`, no reset, no fault. g2r good 0x38080, sentinel 0, other 0x7f80 (=32640, the triangle area 256x256/2; first non-clear word at idx 0x10080 = row 128 col 128, value ff00ff00), i.e. all 262144 window words written, none left at sentinel. g2mr 0xf18 = 0x00080008 / 0x000c0010, ISP_RGN 0x50 / 0xf0 as built. So the full panel grid words (TERMINATE0 0xbc003f, 15 KiB region headers, 32 KiB TPC) are accepted by TA and 3D, and PBE maxclip drops the tiles outside the window. Output: research/2026-12-03-j81-batchwin-check.txt, run dir artifacts/live/private/j81-gpu-run-20261129-multi-WIN1.

## Batch HOST prepared (2026-12-03): the 12 MiB host target (module h122)

WIN1 showed the TA/3D accept the full panel grid. h122 (commit after 8f0bfec/ed03b65; `artifacts/live/gcroot-j81-gpu-h122`) removes the 1 MiB window limit: blob flag bit 30 (0x40000000) makes `f3_load` allocate np = target bytes / 4096 ordinary pages (ext block +0x10, up to 4096 pages = 16 MiB; `alloc_page` + `dma_map_page`, outside the 8 MiB DMA region; batch FB4 T2 showed GPU writes into normal kernel pages are visible to the CPU), builds PC[1] -> F3_FBPD -> up to 8 PT pages (the h109 slot) so the target sits at GPU VA 0x40000000, and keeps a vmap CPU view (`f3_host`). The sentinel fill, g2r (cap raised to the host size), g2tgt and the `f3_tgt` sysfs attribute (now 16 MiB, read in pages, dma_sync_single_for_cpu at offset 0) all go through `f3_trd()` / the host view. The walk check accepts the host PTE.
Where the render target's GPU VA lives: a u64 at +0x100 of the blob's programs page (0x240000 in g5i; found by scanning the blob for the value); `j81_gfx_resize.py --target-va 0x40000000` rewrites it (asserts the old value). PBE words are unchanged (stride from the render width: word0 high 0x02000bfc for 1536).
Blobs (`f3a-blob-20261128lib-g5i{512x1024,1024x1024,1536x2048}H_spin256prog`, flags 0x50000000, --rgb --wide-grid --target-va): nw 0x80000 / 0x100000 / 0x300000, ext target bytes 2 / 4 / 12 MiB, PBE word0 high 0x020003fc / 0x02000 7fc / 0x2000bfc with low 0x68800000, VA 0x40000000 in the programs page. Batch `boot/j81_batch_host.sh` (HOST1): ladder 512x1024, 1024x1024, 1536x2048; a failing step ends the run. Show with `boot/j81_show_big.py 0 0 1536x2048` right afterwards. Risks: the first shots with dynamic PM page need above 16x16 tiles; PM pool of 4 slices might run dry for the full-coverage case (the triangle covers only part of the screen).

## Batch HOST1 result (2026-12-03, module h122): PASS, all three shots; full panel frame rendered

Log `j81-gpu-run-20261129-multi-HOST1`, check file `research/2026-12-03-j81-batchhost-check.txt`. No reset, TA completed every shot, g2r (good, sentinel, other): 512x1024 0x70000 / 0 / 0x10000 (sum 0x80000), 1024x1024 0xe0100 / 0 / 0x1ff00 (sum 0x100000), 1536x2048 0x2a0000 / 0 / 0x60000 (sum 0x300000 = 3145728 words, the 12 MiB target; other = 393216 = the 768x1024 half-screen triangle exactly). So the host target at GPU VA 0x40000000 works, the dynamic PM allocation at 1024x1024 and the panel size is fine with the 4-slice pool for this triangle, and the CPU sees every word. The "compute read-back FAIL" lines are the unrelated 520-word compute check, unchanged. The frame was copied to /dev/fb0 with `boot/j81_show_big.py 0 0 1536x2048` (rows of 6144 B).

### HOST1 on the panel (2026-12-03, photo by Martin): confirmed
The full 1536 x 2048 render fills the whole panel (red clear, green triangle, correct colours and placement). The first attempt was partly hidden because the dashboard script was still repainting the top and the row-by-row copy was slow; `boot/j81_show_big.py 0 0 1536x2048` now stops the dashboard and copies the 12 MiB in one pass (fb0 stride 6144 = target stride). Memory bytes were exact (clear 00 00 ff ff, triangle 00 ff 00 ff). Next: the full-coverage quad (PM pool 4 vs 8 slices).

## Batch COVER prepared (2026-12-03): full-coverage triangle, 4 PM slices
The g5i triangle spans NDC -0.5..0.5, i.e. the middle quarter of the viewport (that is the 0.25..0.75 triangle on the panel). `j81_gfx_resize.py --cover` sets the viewport offset = 1.25 x size, scale = 3 x size (right-angle corner at -0.25 x size, hypotenuse past the far corner), so every pixel is covered and every tile needs region/PM pages. Blobs g5i{512x1024,1024x1024,1536x2048}HC (flags 0x50000000, same words as the H blobs apart from the viewport), batch `boot/j81_batch_cover.sh` (COVER1 ladder). Pass = TA done, g2r good 0 / other = all words. Failure = pool dry (researcher: ~125 frames at the panel, 8 slices recommended; the module has 4); the next step would then be an 8-slice flag.
Correction to an earlier statement of mine: with --rgb the clear is red and the triangle green (the "green on blue" was the non---rgb render); the red panel background was correct.

## Batch COVER1 result (2026-12-03, module h122, 4 PM slices): 512x1024 and 1024x1024 PASS, the full panel FAILS (pool dry)
Log `j81-gpu-run-20261129-multi-COVER1`, check file `research/2026-12-03-j81-batchcover-check.txt`. Shot 1 (512x1024) and shot 2 (1024x1024) with a triangle covering every pixel: TA done, g2r good 0 / sentinel 0 / other = ALL words (0x80000, 0x100000), all ff00ff00 (green): full coverage at 4 MiB works with 4 slices. Shot 3 (1536x2048, 3072 tiles' worth of coverage): `g2fr-ta-not-done` (TA never finished; the firmware then reset the iPad). At the stall the macrotile array was populated (rows 0x2100.. up to 0x2138: first 16 macrotiles filled, entries 32.. = 0x0080111b..0x00801100 and 0x0080113f) and the PM free list had 0x80 entries (PM +0x20 = 0x80, +0x24 = 0x7f; g1pb: pool nz 0x262): consistent with the researcher's estimate that the full panel needs ~125+ frames plus blocks, i.e. the 4-slice pool (128 frames) is dry. Next: an 8-slice (or larger) PM pool flag in the module, then rerun shot 3 alone.

## Batch COVER8 result (2026-12-03, module h123, 8 PM slices): PASS, full-coverage frame at the whole panel
Log `j81-gpu-run-20261129-multi-COVER8`, check `research/2026-12-03-j81-batchcover8-check.txt`. The 1536 x 2048 full-coverage shot that stalled with 4 slices (128 frames) completes with 8 slices (256 frames, blob flags 0xd0000000, slices 4..7 at DMA 0x600000): TA done, no reset, g2r good 0 / sentinel 0 / other 0x300000 = all 3145728 words ff00ff00 (green); PM free list 0x100/0xff at the stall (the pool was sized 256, confirming the dry-pool diagnosis). The frame was copied to /dev/fb0 (one pass, dashboard stopped). So the whole path now works for the panel: host target at VA 0x40000000, panel grid words, full-coverage rendering with 8 PM slices.
