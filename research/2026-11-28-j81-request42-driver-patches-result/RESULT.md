# Research request 42 result: Orchard pvr driver patches for the T7001 (J81)

Offline only; nothing touched the hardware, nothing fetched was run, and nothing was compiled (there is no kernel tree here).

## Sources

- The context's OrchardLinux/linux `9d08503bd9` files (the patch base).
- Our module `j81-gpu.c` (h76) and the blob builder `j81_f3a_build.py`: every register value.
- Results 38 and 39, the research log (runs 85–117), and `gpu-node.dtsi`.

## Tags

- **code**: our module, the builder and Orchard's driver.
- **capture**: our runs.
- **orchard**.
- **inferred**.

## The series (`patches/`)

Apply in order on `9d08503bd9` with `git am` or `patch -p1`.

| # | Patch | Plan step | Testable alone |
|---|---|---|---|
| 0001 | `dt-bindings: gpu: apple,s8003-gpu: Add the T7001 (A8X) GPU` | P1 | yes |
| 0002 | `arm64: dts: apple: t7001: Add the GPU node, enable it on J81` | P1 | yes |
| 0003 | `drm/imagination: apple: Add the T7001 (A8X) chip: power-up and identity` | P1 | yes: it stops after the identity read |
| 0004 | `drm/imagination: apple: The A8X's firmware variant: objects, init data, boot` | P2 | needs 0003 |
| 0005 | `drm/imagination: apple: Device control and compute jobs on the A8X` | P3, P4 | needs 0004 |

### How it was checked

- 0001, 0002 and 0003 each pass `patch -p1 --dry-run` against the context files alone. 0004 and 0005 apply after the earlier patches.
- The whole series, applied in order to a fresh copy of the context, reproduces the edited tree byte for byte.
- **Every hunk touches a file that is in the context.** The touched files are the binding, `t7001.dtsi`, `t7001-j81.dts`, `pvr_apple.h`, `pvr_apple_s8003.c`, `pvr_drv.c` and `pvr_device.c`.
- Kconfig and the Makefile need nothing: the A8X code goes into `pvr_apple_s8003.c`, which is already built.
- **Not compiled.** The first build on a full tree is the first check.

## What each patch does

### 0001: the binding

- adds `apple,t7001-gpu` to the enum;
- the A8's rule (four `reg` ranges, no power domain) now covers t7000 and t7001.

### 0002: the device-tree node

In `t7001.dtsi`, `gpu@201000000`, disabled. `t7001-j81.dts` enables it with `firmware-name = "apple/gfx-t7001.bin"`.

| Property | Value | Status |
|---|---|---|
| rgx | `0x2_01000000`, size `0x100000` | base tested, size inferred (the A8/A9 nodes') |
| fender | `0x2_01e00000`, size `0x100000` | same |
| pmgr | `0x2_0e000000`, size `0x40000` | tested |
| bridges | `0x2_01f00000`, size `0x101000`, covering both (`+0x80000` the second) | bases tested, size inferred |
| interrupts | AIC 134–138, level-high | 138 tested (the firmware's software interrupt, `SW_SET 0x20e104010` bit 10); 134–137 from the J81 ADT (research 2026-11-04), untested |
| power domains | none | the driver writes PS_GFX itself, as on the A8 |

### 0003: the chip, the SoC entry and the identity read (P1)

- **`pvr_apple_chip_t7001`**, `pvr_device_data_apple_t7001` and the `apple,t7001-gpu` match in `pvr_drv.c`.
- **`t7000_soc_t7001`:**
  - PS_GFX `0x20320`;
  - PLL5 `0x5004` bit 30;
  - SOC_TVM status at `0x2d100`;
  - revision `0x00070500`;
  - `t7001_prereq()`, the module's PMGR steps as guarded read-check-write stores:
    - PLL1 `0x1008`;
    - PLL4 `0x4008`;
    - the MCC bank bit 31 in five words;
  - the A8's perf-record check is skipped (`no_perf_records`).
- **The bridge settings come from a firmware file, `apple/gfx-t7001-bridges.bin`, not from the patch.**
  - The format is up to 256 `{u32 offset, u32 value}` pairs.
  - The driver checks each offset against the bridges range.
  - The A8's built-in table is unchanged.
- **BVNC 7.5.8.3** is marked `PVR_GPU_EXPERIMENTAL` in `pvr_device.c`, so the probe needs `pvr.exp_hw_support=1`.
- **The patch's variant is identity-only.** The probe:
  1. powers up;
  2. reads CORE_REVISION and CORE_ID;
  3. powers down;
  4. ends with `-ENODEV` and an info line.

  The firmware is never loaded, so P1 is safe to run alone.

### 0004: the firmware variant (P2)

- **`s8003_variant_a8x`:** the hybrid from request 39.
  - From the A9: the object sizes, the INIT pointer layout and the compute record.
  - Its own: PLATFORM `0x318`.
  - From the A8: 8 slots from 1, 1 VM slot, the A8's boot, release and map.
  - `t7000_map` and `t7000_release` now take the object sizes and SLC values from the variant, so the A8's own path is unchanged.
- **`t7001_init_build`** writes the INIT, CONTROL and PLATFORM fields the blob builder writes and the runs proved, plus `MMU_ROOT[0]` = the kernel VM's catalogue.
- **`t7001_init_perf`:** the governor pins and the POLICY minimum. It doesn't write the A9's PLATFORM `+0x710` table, which J81's PLATFORM has no room for.
- **The ring drain runs from the first poll with no change.** `s8003_wait_alive` polls `s8003_drain` (log, stats and trace rings) until the firmware is alive, and `drain_work` keeps draining afterwards. That is Orchard's code and request 38's fix.
- **Object packing:** Orchard's own layout plan. The builder's 4 KiB-aligned pages are not needed, because the firmware follows the INIT pointers (inferred from the runs: every object was found through its pointer).
- **13 FIXME(unknown) markers.** The biggest is the LDR target.

### 0005: device control and compute (P3, P4)

- **The A8X variant gets:**
  - the A8's VM map/put/unmap and first command;
  - the s8003 engine-done, prepare-job and hang report;
  - compute submit.
- **`s8003_submit_compute`** gains three variant fields, all proven in runs 91–117:
  - `cu_cluster_mask`: `W+0x18` = `0xff`;
  - `cu_terminate1`: the descriptor `0x00900004`;
  - `cu_dm2`: the A8's DM2 publish around the kick.
- **The per-cluster array at `W+0x78`** is left as the A9 path fills it. The module only ever wrote it zero.
- **Render submit refuses** on the A8X.

## Apple-derived data: kept out of the patches

| Data | Where it lives instead |
|---|---|
| The firmware (the 19H394 LDR) | the user's own `apple/gfx-t7001.bin`, as Orchard does for the A8/A9 |
| The 66 bridge stores | `apple/gfx-t7001-bridges.bin`, made on the user's machine from the module's `gfx-bridge-plan.h` (itself generated from the device's ADT) with `make_bridge_fw.py` |
| The SLC values of the boot stream | not in the patch (FIXME): they are the LDR's ConfigRAM list |
| The border colour table | not touched |

The patches carry only register addresses, field offsets and the small constants the module proved: power words, PLL and MCC bits, sizes, the revision and the descriptor.

## Verification on the iPad (t1)

One run per boot, as now.

| Step | Boot with | Expect | Risk |
|---|---|---|---|
| 0001–0002 | `dt_binding_check`/`dtbs_check` on the host; boot and check `/proc/device-tree/soc/gpu@201000000` | no warnings; the node is there | none |
| 0003 (P1, read-only past power-up) | `pvr.exp_hw_support=1`, the bridges file installed | `A8X GPU: CORE_REVISION 0x00070500 CORE_ID 0x011b0803`, `Running on unsupported hardware; you may encounter bugs!`, then `A8X: identity read only, the firmware is not started`; Fender back to state 0; the iPad stays up | **medium**: the power-up order. Runs 12–44 hung the bus on a wrong order, and PS_GFX's automatic-PM write is new on J81 |
| 0004 (P2) | `dyndbg` for `pvr_apple_s8003` | `GFX firmware is up`, then `GFX firmware takes commands`, with no BIF/TEXAS fault | **high**: with the A9 LDR target as written, expect `not the A8X's GFX firmware image` until the 19H394 target exists |
| 0005 (P3/P4) | a compute job through the powervr UAPI (below) | the job's fence signals; the stamps equal the sequence number | **medium**: the generic path (VM attach, PM, events) is A9-tested only |

## The raw-job test interface: proposed, not written

The request asks for a raw CDM stream, PDS, kernel and output buffer to go through the driver. A debugfs entry inside the kernel would need `pvr_job`, `pvr_vm` and `pvr_queue` internals that are not in the context, and it would duplicate the UAPI.

**Proposal: a small userspace tool on the existing powervr UAPI**, the way Orchard's `pvr-compute-test` does it:
1. create a VM context;
2. create and map BOs for the stream, PDS, kernel image and output;
3. fill them from our `.payload` file;
4. submit one compute job;
5. wait on its fence;
6. compare the output with the `.expect` file.

It needs no kernel change. The open part is what userspace puts in the record's `config[0]`/`[1]` (`W+0x10`/`+0x14`): the module leaves them 0. **Unknown** whether the UAPI path leaves them 0 too.

## What the module does that the driver must not (t3)

These have no place in a driver:
- **the step protocol:** the sysfs `step` interface, the step names, the status line and its 480-byte cap, the supervisor handshake;
- **debugging aids:** the framebuffer crumbs and `f3draw`;
- **one-shot guards:** the `*_attempted` atomics, the `skip_pll*` parameters and the irq-off batches;
- **firmware staging:** the host-built F3 blob, its header and the J1/J2 payload blocks;
- **inspection steps:** the `f3*` readbacks of firmware memory and PCs, and the slave-port META reads. At most, these become a read-only debugfs entry.
- **single host writes:** the doorbell experiments, and halting or starting threads by hand;
- **test readback:** the sentinel-filled output page and its readback.

What does belong in the driver, and is now in it, is the bring-up's results: the PMGR prerequisites, the bridges, the boot stream, the init data, the slot loads, the compute record and the ring drain.

## Open questions

- **The 19H394 LDR target.** Our layout tool (`tools/j81_meta_ldr_layout.py`) knows the segments, image size and core memory, but it is not in the context. The patch keeps `&s8003_ldr_target` and a FIXME. **This blocks P2.**
- **The ring-control size:** `0x20` or `0x30`. Only log lanes 1–3 depend on it.
- **The PLATFORM heaps** (`+0x00`–`+0x2f`): the builder's values are marked GUESS.
- **The perf table and the hardware objects.**
- **The SLC boot-stream values.**
- **The A8X `chip_info`** for readChipInfo.
- **The event record size:** 44 bytes as on the A9, unverified on J81.
- **`pvr_apple_device_info_init`** sets `num_clusters` = 6 for every Apple GPU. The A8X has 8 (FIXME).
- **Mesa's device info for 7.5.8.3** (P5): not in the context.
- **To fetch for the next round:**
  - `pvr_fw_meta.c` and the LDR loader, to write the 19H394 target;
  - `pvr_job.c`, `pvr_vm.c` and `pvr_queue.c`, if a kernel-side raw interface is still wanted;
  - our `tools/j81_meta_ldr_layout.py`.

## Files

- `patches/0001…0005-*.patch`: the series.
- `make_bridge_fw.py`: writes the bridges file from the module's plan header. Its output is device data: keep it out of every repository.
- `t1-patches.tsv`: per patch, the files, what's tested, inferred and unknown, the verification and the risk.
- `t2-values.tsv`: every value in the patches, with its source and status.
- `t3-module-only.tsv`: the module's parts, and whether each belongs in a driver.
- `SHA256SUMS`.
