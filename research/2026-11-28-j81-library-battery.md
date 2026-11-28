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
