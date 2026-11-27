# J2 morning battery (prepared overnight, 2026-11-28; nothing here has run)

Cause found by request 35 (and confirmed by reading my generator): in J2c the binding PDS data had the DOUT control words at dwords 4 and 5, but the A8 DOUT code `f0040000 f4060100` names dwords **4 and 6** (bits 16-23). The second DMA read dword 6 = 0, common dword 2 (threads per group, `0x00010001`) was never filled, the kernel's prologue disabled its only lane, and the store never issued (no store, no fault: runs 96-98). Fix: data = `{entry, entry+8, 0x10000002, 0, 0x90004001, 0}` (module-independent, payload only).

## Common to every boot
Module **h73** `artifacts/live/gcroot-j81-gpu-h73/j81-gpu.ko` (sha256 7890163dccddec54885fe31eedb9c67196aba9054cbe97aa49a8b76c143269ad; same layout as h71/h72; adds read-only `f3fltA`/`f3fltB`). Supervisor `artifacts/live/gcroot-gpu-watchdog-supervisor-j81/bin/gpu-watchdog-supervisor`. One boot each: DFU, Pongo, load_m1n1, ssh, preflight GO, Martin's go, then
`W=(); for s in <steps>; do W+=(--write $s); done` and `/opt/homebrew/bin/python3 boot/j81_gpu_run.py artifacts/live/private/j81-gpu-run-20261128-<name> --module artifacts/live/gcroot-j81-gpu-h73/j81-gpu.ko --supervisor ... --f3a-blob <blob> "${W[@]}"`.
Steps (zsh array): `f3alloc f3upload f3load w1 w2a h0 h1 h2 h3pb h4 h5 h6 h7f2 h8 h9 h10 h11 f3poll x4 f3sum f3ctl f3dcE f3dcp f3dcp f3dcS f3dcp x4 f3ctl f3x1a f3j1 f3j1p x12 f3j2r f3j2z f3x1a f3x1c f3ctl f3bif f3pch f3pc f3meta f3t1 f3sum f3chg x4` and, **last** (new, plain reads of registers not read before, so they go at the end), `f3fltA f3fltB`.
Readouts: `mJ1` = consumer, producer, stamp0, stamp1, wm+0x100, wm+0x140, 0x130, 0x12b0; `mKc` (f3j2r) = out+0, out+4, out+8, out+0xc, 0x3898, stamp, 0x130, 0x12b0; `mKd` (f3j2z) = zero page 0..3, entry lo/hi/word2, stream0; `mFA` = 0x12b0 0x12b8 0x12bc 0x12c0 0x12c8 0x12cc 0x12d0 0x13e0; `mFB` = 0x130 0x1430 0x1438 0x143c. A non-consumed entry (mJ1[0] = 0) is boot variance: retry the boot.

## Boots, in this order (blobs `artifacts/live/private/f3a-blob-20261128<name>/j81-f3a.blob`; all heap checksum bdd9e737)
1. **j2cfix** (the fix, store kernel, target 0x203000). Success = `mKc` out+0 `cafe0001` (sentinel was dead0001). Confirms the control-word index bug. If out+0 stays dead0001: run 4 and 3.
2. **j2cfixneg** (same, target unmapped 0x7_00000000). If the store executes: a bank fault with address 0x7_00000000 (mFA 0x12b0/0x12b8, maybe 0x13e0) and probably a stall. Proves the store reaches the MMU.
3. **j2F** (store through an address built from immediates, 0x203000; the binding is still needed for the lane check). Separates the address path from the lane path. **j2Fneg** (immediate address 0x7_00000000) as its fault twin.
4. **j2L** (kernel = jump-to-self, request 35 t3a): the job must NEVER finish (stamps stay 0, consumer moves). Proves our USC code runs. Risk: wedged GPU until the supervisor resets (about 20 s), mildly higher; run it last.

Old blobs (j2c, j2cneg, j2c-shared, j2c-common, j2c-both, j2a*, j2b) have the old binding layout: do not reuse (j2b is still valid as an empty-kernel test). `artifacts/live/private/obsolete-misbuilt-20261128/` holds four blobs from a shell mistake (all plain j2cfix): ignore.

## Next after a successful store
Integers into memory from several threads, 2 workgroups, then buffers and a vector-add: needs more kernel encodings (ask the researcher: request 36 draft topics: loads, adds, thread IDs, 2D dispatch).
