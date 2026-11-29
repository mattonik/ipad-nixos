# Patch series outline: A8X (T7001, J81) on Orchard's powervr Apple driver

**Base:** Orchard Linux `9d08503bd9`, `drivers/gpu/drm/imagination/pvr_apple_s8003.c` (the A8 "t7000" variant).

**Constraints:**
- Author: `Martin Puskac <martin@example.invalid>`.
- No Apple firmware and no Apple-derived data tables in any patch. The firmware and the bridge values stay on the user's machine.
- Offsets and small constants are the only firmware-derived content.

**Upstream target:** Orchard's tree first; mainline only after Orchard's A8 path is upstream.

**Order:** each patch builds and leaves the A8 (N102 / N61) behaviour unchanged. Patches 1–4 are pure refactors or new code behind the T7001 compatible.

## The firmware-version blocker

Orchard's A8 path hard-codes the layout of one firmware: `g4p_b0` from the iPod touch 6 iOS 12.4 kernelcache (AGXG4P 133.6). The J81 runs the `g4g` firmware of 19H394.

**Differences that are not size-only** (t2-fw-layout-diff.tsv):
- **Core memory:** present on the A8X, and the A8 loader rejects it.
- **Segment table:** seg0 is larger than `0x1e000`.
- **INIT:** the object list and tail are at −0x24.
- **PLATFORM:**
  - the PIO table and border table are at +0x30;
  - the thread entry is at `+0x2f0` (was `+0x4a0`);
  - the perf table is at `+0x29c` (was `+0x30c`);
  - the image VA is at `+0x300` (was `+0x4b0`);
  - the fence pointer is at `+0x2f8` (was `+0x4a8`).
- **CONTROL:** the tag pointers moved by +0x336, and the temperature limit by −0x10.
- **POLICY:** the size is `0x938` (was `0x1058`).
- **Record and PM-control layouts:** the A9 form (proven on the J81), not the A8 12.4 "+8 / +4" forms.

**What stays equal:** the rings, events, DC entries, slots, MMU, kicks and heap bases.

So the minimal compatibility layer is **one table of offsets keyed on the firmware build**, used by `t7000_init_build()`, the loader and the record writers. It adds no new code paths except core memory and the 64-bit SLC word.

## Version table (sketch, our own code)

```c
/* drivers/gpu/drm/imagination/pvr_apple_s8003.c */
enum t7000_rec { T7000_REC_A8,		/* records with the zero u64 early (TA 0x568, 3D 0x8b0, CU 0x298) */
		 T7000_REC_A9 };	/* the A9's (TA 0x560, CU 0x290); 3D: open on T7001 */
enum t7000_pm { T7000_PM_A8, T7000_PM_A9 };

struct t7000_fw_layout {
	const char *build;		/* a short build label, for messages only */
	u8 sha256[32];			/* of the LDR file the user extracted; the key */
	u32 image_size;
	bool coremem;			/* the image has META core memory (G4G) */
	u32 init_objects, init_tail, init_coremem;
	u32 plat_pio, plat_border, plat_fence, plat_thread, plat_image_va;
	u32 plat_perf_hi, plat_perf_count, plat_mhz, plat_mv;	/* 0: absent */
	u32 plat_chip_info, plat_irq;				/* 0: unknown, not written */
	const u32 (*plat_flags)[2]; unsigned int nr_plat_flags;	/* small constants only */
	u32 ctl_temp, ctl_power, ctl_tags;
	u32 policy_size, policy_stamp;
	u64 slc_ctrl_misc;		/* 0x200001 (A8) or the A8X 64-bit word */
	enum t7000_rec rec;
	enum t7000_pm pm;
	bool frag_ok;			/* fragment jobs allowed */
};
```

- **The key is the LDR hash.** The hash is computed in `pvr_apple_s8003_init()` after `request_firmware()`.
- **An unknown hash refuses the probe** with `-ENODEV` and a message naming the hash. The table has two entries:
  - today's A8 constants, unchanged;
  - J81 19H394, with `frag_ok = false`.
- **The firmware file name is per SoC:** `apple/gfx-t7001.bin`, or `firmware-name` in DT. The extraction recipe on the user's machine writes it, as Orchard's A8 recipe does.
- **Why a hash and not a label:** the label (`METAFW_G4G g4g_a0`) is the same across iOS builds (inferred from Orchard's A8X note comparing 12.x), so it cannot select a layout.

## Patches

| # | Subject | What | Size (est.) | Risk to A8 |
|---|---|---|---|---|
| 1 | `drm/imagination: apple: t7000: move the firmware layout into a table` | Pure refactor: every PLATFORM/INIT/CONTROL/POLICY offset used by `t7000_init_build()` and the A8 loader constants go into `struct t7000_fw_layout`, with one entry equal to today's constants. No behaviour change. | 120 | none (binary-identical init data; checked by the kunit test in t6) |
| 2 | `… t7000: select the layout by the firmware's hash` | Hash the LDR file; look it up; refuse unknown builds. The A8's pinned hash comes from Orchard's recipe. | 40 | low (A8 users must have the pinned file, as today) |
| 3 | `… t7000: take the segment table from the LDR image` | Derive the segments from the LDR load records, the way `s8003_ldr_mem` does for the A9, instead of `t7000_segments[]`. Keep a sanity check against the table entry. | 40 | low |
| 4 | `… t7000: META core memory in the A8 loader` | Accept the core-memory section when `layout->coremem` is set (reuse the A9 path: `S8003_IMAGE_COREMEM`-style range in the image). Write INIT's core-memory words at `layout->init_coremem`. | 40 | none (A8 entry: `coremem = false`) |
| 5 | `dt-bindings: gpu: apple: add the T7001 (A8X) GPU` | Compatible, reg-names `rgx`/`fender`/`pmgr`/`bridges`, 5 interrupts, `power-domains`, `firmware-name`, and a `bridge-settings` property with {offset, value} pairs filled from the ADT by the bootloader (not a kernel table). | 30 | none |
| 6 | `… t7000: read the bridge settings from the device tree` | If the node has the property, `t7000_bridges()` writes those pairs, after every power-on (the J81 proved the re-apply is required: run 30). The A8's built-in table stays as the fallback, so A8 DTs keep working. | 30 | none |
| 7 | `… t7000: add the A8X (T7001) SoC` | `struct t7000_soc t7000_soc_a8x`: `ps_gfx` `0x20320`, PLL page 5 `+4` bit 30, `rev_major` 7 (`CORE_REVISION` `0x00070500`), `chip_info` {3, 2, 8} (Orchard KC; unproven on our side). Perf states 365/450/500/550 (the half-clock set 182/225/250/275). mV unknown (fused per device): from DT OPPs, not a table. `t7000_rev_ok()` accepts 7.5. `pvr_apple_chip_t7001` with `fw_name = "apple/gfx-t7001.bin"`. | 60 | none |
| 8 | `… t7000: A8X power-up` | Before `PS_GFX`, behind `soc->a8x_pmgr`: the PLL4 `+8` bits and the MCC bank bit 31 (five words, read-modify-write of named bits) and the SOC_TVM status poll. **Keep or drop these per the ablation (t6).** If ablation shows them needed: also the GFX power cycle after the first wake. | 40 | none |
| 9 | `… t7000: the A8X boot stream's SLC word` | `t7000_release()` writes `layout->slc_ctrl_misc` 64-bit (A8X `0x00035500_00300001`), the A8 keeps `0x200001`. | 10 | none |
| 10 | `… t7000: the 19H394 layout entry` | The second table entry, offsets from t2. Unknown fields (PLATFORM chip info, IRQ word) are left 0, so the firmware interrupt is not named and jobs are polled (Orchard's existing fallback). | 50 | none |
| 11 | `… t7000: A9-form compute records and PM control for layouts that take them` | `layout->rec == T7000_REC_A9`: the compute record at the A9 offsets (`0x290`, the A8 terminate word `0x00900004`, the cluster mask word for 8 clusters); `layout->pm == T7000_PM_A9`: the A9 PM control offsets. | 60 | none (A8 entry keeps `T7000_REC_A8`) |
| 12 | `… t7000: refuse render jobs where the layout has no fragment support` | `t7000_prepare_job()` returns `-EOPNOTSUPP` for geometry/fragment when `!layout->frag_ok`; compute runs. Mesa can advertise compute-only on T7001 (Mesa side separate). | 15 | none |
| 13 | `… t7000: the TEXAS fault group in the fault report` | One gated read of `0x1430`/`0x1438`/`0x143c` with the BIF banks when `EVENT_STATUS` bit 9 is set: on the J81 a USC store fault latched only there (run 100). | 15 | low (one more register read in an existing gated path; test on the A8) |
| 14 | `arm64: dts: apple: t7001: add the GPU node` | t5 sketch; J81/J82 enable; `ps_dwi` always-on (our patch 0125 equivalent). | 40 | none |
| later | TA/3D on T7001, firmware IRQ, long compute | After requests 61–63: the 3D record and wait list, the PLATFORM IRQ word for 19H394, the compute time limit. | – | – |

## Not upstreamed (experiment-only)

- **The sysfs step machine** (`step_store`/`status_show`, the h/f/g/z/w/peek/meta steps), META slave-port reads and the breadcrumbs.
- **Every g1*/g2*/f3 dump step**, `useqpad` and the markers.
- **The blob builder, payload parsing and the exact-word prechecks.**

t3-production-split.tsv has the line counts. About 2700 of h93's 4437 lines are experiment-only. About 600 are production logic, and they become roughly 400–450 changed or new lines in Orchard's files, because most hooks exist already.
