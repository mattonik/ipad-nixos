# Research request 64 result: build the A8X driver as a firmware-layout table on Orchard's A8 path, not a new driver

Offline only. Nothing touched the hardware, and no fetched code was run.

## Sources

- **The context:**
  - `source/j81-gpu.c` (module h93, 4437 lines), `j81_f3a_build.py` and `j81_multishot_run.sh`;
  - `notes/` (the research log, requests 49–60).
- **Orchard Linux `9d08503bd9`:** `pvr_apple_s8003.c` (the A9 path and the A8 `t7000_*` path), `pvr_apple.c`, `pvr_apple_chip.h` and `pvr_apple_t8010.c`.
- **Orchard GPU notes:** `a8/n102/` (BRINGUP, A8X, README) and the `a8/` J96 notes.

## Tags

- **code**.
- **orchard**.
- **capture** (our run results).
- **inferred**.

## Short answer

1. **Orchard already has the A8 path our module re-implements.** It does PMGR (MISC_ACG, SOC_TVM), PS_GFX, the bridges, Fender wake, the ID read, the boot stream, the alive wait, rings, device control, slots, the compute/TA/3D kicks, the PM and power-off. Its `struct t7000_soc` already separates the A8 from the A7, and it renders on the A8 (N102, iOS 12.4 firmware).
   - **Every stage of h93 maps onto an existing Orchard hook** (t1).
   - **New for the A8X:**
     - 66 bridge stores, re-applied after every power-on;
     - core revision 7.5;
     - `dwi` kept on;
     - a 64-bit SLC word;
     - core memory in the firmware image;
     - possibly the PLL4/MCC stores and the extra GFX power cycle (never ablated on the J81);
     - and the firmware layout.
2. **The firmware-version blocker:** Orchard's A8 path hard-codes the layout of one firmware, `g4p_b0` from iOS 12.4. Against 19H394 `g4g` (t2):
   - **Image:**
     - core memory is present, and the A8 loader rejects it;
     - seg0 is larger than the A8's `0x1e000` (thread 0 PCs were sampled at `0x100228d0`);
     - the image size differs.
   - **INIT:** the object list and tail are at −0x24.
   - **PLATFORM:**
     - the PIO and border tables are at +0x30;
     - the thread entry is at `+0x2f0` (A8: `+0x4a0`);
     - the perf table is at `+0x29c` with 16 entries (A8: `+0x30c`);
     - the image VA is at `+0x300` (A8: `+0x4b0`; that offset is the A8's chip-info);
     - the fence is at `+0x2f8` (A8: `+0x4a8`).
   - **CONTROL:** the tag pointers are at `+0x1044`/`+0x1048` (A8: `+0xd0e`/`+0xd12`), and the power words moved by about +0x3c2.
   - **POLICY:** `0x938` bytes (A8: `0x1058`).
   - **Records and PM control:** the J81 runs the **A9 forms**: compute `0x290`, TA `0x560`, PM control at the A9 offsets. The A8 12.4 forms (`0x298`, `0x568`, PM +4) are not what we ran.

   **Equal:** the rings (0x30 lanes, 44-byte events, 20-byte entries), slots (8, from 1), the BIF MMU, kick values, heap bases, channel object sizes and the 27 LDR config writes.
3. **The minimal compatibility layer** is one `struct t7000_fw_layout` table (t4):
   - **Keyed on the SHA-256 of the user-extracted LDR file**, because the label is the same across builds (inferred).
   - **Two entries:** today's A8 constants (a pure refactor) and J81 19H394.
   - **Read by** `t7000_init_build()`, the loader and the record writers.
   - **Only two new code paths:** core memory in the A8 loader and the 64-bit SLC word.
   - **Unknown 19H394 fields stay unwritten.** That applies to the PLATFORM IRQ word and chip-info. Jobs are then polled, which is Orchard's existing fallback.
   - **Render jobs are refused on T7001** (`frag_ok = false`) until 3D works.
4. **Patch series:** 14 small patches (t4), about 400–450 new or changed lines.
   - **Refactor first:**
     - the layout table;
     - the hash key;
     - LDR-derived segments;
     - core memory.
   - **Then the T7001 additions:**
     - the binding;
     - bridge settings from DT (**no Apple table in the kernel**);
     - the A8X SoC entry;
     - the A8X power-up;
     - the SLC word;
     - the 19H394 entry;
     - A9-form compute and PM;
     - the render refusal;
     - the TEXAS fault report;
     - the dts.
   - **None of them changes the A8's behaviour.** Patch 1 is proven byte-identical by a kunit test.
5. **Experiment-only** (t3): about 2700 of h93's 4437 lines.
   - **Not upstreamed:**
     - the sysfs step machine;
     - every dump step;
     - META slave-port reads;
     - breadcrumbs;
     - the blob builder and payload parsing;
     - `useqpad`;
     - the markers;
     - the exact-word prechecks.
   - **Production logic** is about 600 lines, most of which Orchard already has.
6. **DT** (t5):
   - `gpu@201000000` with reg-names `rgx`/`fender`/`pmgr`/`bridges`;
   - AIC 134–138, the fifth being the firmware's;
   - **no `iommus`:** the Rogue MMU translates directly, with no DART in front;
   - `firmware-name`;
   - an OPP table at 365/450/500/550 MHz;
   - `ps_dwi` always-on.

   **Unknown:** voltages (fused per device), interrupt trigger types, the exact compatible strings (Orchard's `pvr_drv.c` isn't in the context) and the PS_GFX owner (driver or genpd; recommend the driver, as the A8 path does).
7. **Test plan** (t6):
   - **kunit:** layout identity, object overlap, hash lookup and LDR segments, all with our own synthetic data.
   - **On the iPad, per patch:** ID only, alive, DC/slot, the compute battery, a 10 000-job soak and runtime suspend ×10.
   - **The ablation boots for patch 8.**
   - **An A8 regression** through Orchard's tester kit.

## What is still a decision for Martin (or Orchard)

| Item | Why it matters |
|---|---|
| **PS_GFX owner on the J81** | Our runs used genpd. Orchard's A8 path writes PS_GFX itself. Mixing the two is a bug. |
| **PLL4, MCC bank bits and the extra GFX power cycle** | Runs 12–39 were voided by the Fender mapping bug (run 44), and these stores were never removed one at a time since. Four ablation boots settle it (t6 row 8). |
| **Bridge settings from DT** | It keeps Apple data out of the kernel. It needs our boot chain to copy the ADT values into the DT; whether pongo/our loader can do that is **unknown**. The fallback is a private overlay. |
| **The record and PM layout for 19H394** | The A9 form is proven for compute, TA and PM. **Whether 19H394 also takes Orchard's A8 forms is unknown;** we never ran them. |

## Not resolved

- **19H394 PLATFORM names:** we have values, not names, for the flag words, chip-info and the IRQ word/bit (t2).
- **19H394 image facts:** the handover location and the segment sizes are in the private layout table, not in this context.
- **3D on the A8X:** open (requests 61/62).

  **Pointer for those requests (outside this request's scope):** Orchard's working A8 3D path uses its own forms, not the A9 form our module runs:
  - a `0x8b0` record;
  - start op `0x25` with 23 arguments;
  - a barrier command before the record;
  - a 24-word 3D wait list (`t7000_3d_wait`) between start and finish.

  Our module runs the A9 form: an `0x8c0` record, the A9 start op and an 84-word microsequence.
- **The compute time limit:** request 63.

## Next file, if needed

- **Orchard's `drivers/gpu/drm/imagination/pvr_drv.c`** (the `of_device_id` table): for the exact compatible strings.
- **Orchard's `arch/arm64/boot/dts/apple/t7000*.dtsi`:** for the A8 GPU node, interrupt types and OPPs.

## Files

- `t1-stage-map.tsv`: each module stage → Orchard hook → A8X difference → upstream status.
- `t2-fw-layout-diff.tsv`: Orchard's A8 12.4 layout against our 19H394 layout, field by field.
- `t3-production-split.tsv`: production versus experiment-only, with line counts.
- `t4-patch-series.md`: the version-table sketch and the 14 patches.
- `t5-t7001-gpu.dtsi`: the draft DT node.
- `t6-test-plan.tsv`: per-patch tests with negative controls.
- `SHA256SUMS`.
