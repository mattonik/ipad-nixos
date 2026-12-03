# Request 99 result: patches 5-10 are close, but the GPU node's power-domains makes genpd power GFX before probe, so stage B cannot pass; drop the domain (the A8 model), gate the A8 perf-record check, guard jobs; the m1n1 patch is right (bridges 9 and 10 are the GFX record's selectors)

Offline only. No hardware, nothing downloaded or run from the web. Two m1n1 source files were read on GitHub, read-only (Hoolock d5a10ac `src/kboot.c`, `src/kboot_gpu.c`). No Apple bytes. Scratch copies were used and then deleted.

## Sources

- **Short names used below:**
  - **T** = request 92's patch-1 tree with `context/series/0002-0010` applied. The `pvr_apple*.c/.h` hunks applied cleanly; the hunks for Kconfig, the binding, `pvr_drv.c`, `pvr_device.c` and the dts were reviewed from the patch text.
  - **S** = the request-92 tree itself.
  - **M** = `to-builder/2026-12-03-j81-research-fullpanel-1/j81-gpu.c`.
- **Context:** `context/series/README.md`, `NOTES-2026-12-03-open-items.md`, `context/m1n1/0003-*.patch`, `m1n1-from-source.md`.
- **Research on the bridges:**
  - `research/2026-11-04-j81-gpu-offline-trace.md` (the GFX record, bridge windows);
  - `2026-11-07-j81-bridge-entry-semantics-audit.md`;
  - `2026-11-08-j81-ios15-clock-gate-to-pmgr-state.md`;
  - `2026-11-10-j81-ios-allwriters-result.md`;
  - `j81-orchard-a8-gpu/t2-fwif-map.tsv` (the border table).

## Tags

- **code:** module and series.
- **orchard.**
- **m1n1:** GitHub, read-only.
- **fwdis:** earlier kext and ADT decodes.
- **capture.**
- **inferred.**

## Short answers

### 1. Review of 0005-0010 and the m1n1 patch (t1; fixes in `diff-series-fixes-2.patch.txt`)

**(a) Something does power `ps_gfx` before `prepare`: the genpd attach** (inferred; the kernel base code is not in the context).
- The dts and binding give the node `power-domains = <&ps_gfx>` (0010 patch:51, 0005 patch:86/111).
- The platform bus attaches a single PM domain before the driver's probe, and genpd powers it on at attach.
- So when `t7001_pmgr_prepare()` runs at the end of `pvr_apple_s8003_init` (T:3344), the actual state is 0xf, and it always refuses: "the GPU is powered already", -EBUSY (T:4694-4696).
- It also inverts the module's proven order: the PMGR stores first, then the domain (M:8-12, 186-212).
- **Not the cause:** `pvr_apple_opp_init` only reads an OPP table (pvr_apple.c:234-249) and runs after `chip->init`; this node has no OPP table.
- **Fix:** the A8's model. Remove the node's power-domains and make the binding `power-domains: false` for t7001. With `ps_domain` false, which 0008 already leaves, the driver owns PS_GFX: `prepare`, then `t7000_boot` → `t7000_ps_set`, which also sets bit 28 (T:4631).

**Related bugs** (code):
- **Dead code:** 0008's `auto_pm` block lives in `t7000_boot_domain` (T:4751-4770), which never runs for the A8X. Its commit message says "genpd, as the A7's".
- **Perf-record check:** on the A8 path `t7000_boot` requires the A8 perf records at PMGR 0x1c000 (T:4817-4822). They are unknown on the A8X. Fix: gate the check on `a8_globals`, and set that false for the A8X.
- **Jobs:** the A8X would submit the A8's record forms to a 19H394 firmware. Fix: refuse jobs (`no_jobs`) until patch 12.

**What 0008 gets right:** the PMGR stores and their guards equal the module's: PLL1, PLL4, MCC ×5 bit 31 (mask 0xbfffffff), MISC_ACG, TVM + 0x2d100, DWI 0xff (T:4220-4230, 4683-4735 against M:59-75, 150-212).

**(b) 0xc1000 and region-relative rows are consistent** (code/orchard/fwdis).
- **Orchard's A8** treats its 0x81000 `bridges` region the same way: offsets from the first bridge's base, with the second bridge's 32 words at +0x80000 (S:4243-4251).
- **On the J81** the ADT gives two 0x81000 windows at 0x201f00000 and 0x201f80000, and each bridge's rows are +0x18 and +0x40000..+0x4007c. The highest row is therefore +0xc007c, inside a single 0xc1000 region.
- **One bug (0006):** the check uses the constant (T:6998), not the mapped size. Check against the resource instead (diff part 1).

**(c) `dt_set_gpu_bridges()` placement and space are fine** (m1n1).
- `dt_set_gpu` returns 0 for an unsupported chip_id before it looks at the gpu alias (kboot_gpu.c), so it never touches this node.
- `fdt_pack` runs last. The FDT buffer has 6 × 16 KiB of headroom (`dt_bufsize += 6 * SZ_16K`) for a 528-byte property.
- The ADT bytes are read one at a time as little-endian, and the cells are written big-endian.
- **Only change:** `bail()` on a failed `fdt_setprop` aborts the boot; print and return 0 instead (diff part 3).

### 2. Which bridge settings belong to the GPU (t2)

**Apple's rule, ApplePMGR in 19H394** (fwdis):
- The GFX device record in `/arm-io/pmgr` `devices` has ID 0x7c, the sgx node's power-gates/clock-gates value.
- It holds the bridge count at +0x18 (2) and the selectors at +0x1c/+0x1d (9, 10).
- The kext:
  - loads every `bridge-settings-N` (0xfffffff006bbf7a4);
  - loops over the record's selectors (0xfffffff006bd90a8);
  - stores each pair (0xfffffff006bd3dc8);
  - does this on the GFX transition to state 0xf (0xfffffff006bd81a8).

**Bridge windows:** PMGR `reg[bridge-reg-index + selector]`, with index 2, gives reg[11] = 0x201f00000 and reg[12] = 0x201f80000, each 0x81000.
- **So 9 → 0x201f00000 and 10 → 0x201f80000 is right** (fwdis). The module's boots used the same bases (M:77, 252-256; capture).

**Bridge-settings-11** (3 pairs) is the USB record's (device 6). The iOS writer hook saw it during the GFX window together with 6 (ISP) and 7 (DISP0); those were not GFX's (capture).

**The A8 and A8X indices do not relate:** selector numbers index each SoC's own `#bridges` list (inferred).
- The A8 splits the work: one store to its "bridge 10" at +0x18, and 32 words to "bridge 11" at +0..+0x7c (S:4232-4251).
- The A8X gives each of its two bridges the store at +0x18 and the 32 words at +0x40000.
- Whether the A8's second bridge is the A8X's +0x40000 block is unknown.
- Only the first J81 value, 0x007c7c01, is known to equal the A8 table's first value.

### 3. Stage A/B plan (t3)

**Payload:** PongoOS → our m1n1 with 0003 (`nix build .#m1n1`, `boot/load_m1n1.py`), the series' Image and `t7001-j81.dtb`, and our initramfs with `powervr.ko` and its dependencies. Load the module by hand with `modprobe powervr exp_hw_support=1`.
- Orchard's `minimal-boot` loader lacks 0003, so with it the probe stops at "bad or missing apple,bridge-settings" (inferred).

**The stages, all after diff parts 1-2:**
- **A0 (optional):** m1n1 without 0003. Expect "bad or missing apple,bridge-settings" (T:6989); nothing is written.
- **A1:** m1n1 with 0003. The property must exist and be 528 bytes (read the size only).
  - Needs a border file and any `gfx-t7001.bin` whose hash differs.
  - Expect "unknown GFX firmware sha256 …" and -ENODEV (T:4100, 3288). Nothing is written.
- **B:** the real 19H394 LDR (0x1cbb4 bytes, sha256 55018c7e…) at `/lib/firmware/apple/gfx-t7001.bin`, plus the border file.
  - **Expect:** the CORE_REVISION 0x00070500 / CORE_ID 0x011b0803 line, the alive event within 3 s, the first command, and renderD128.

**The border file:**
- **Name:** the series requests `apple/gfx-t7000-border.bin`, the A8's file (T:4235). With the diff it is `apple/gfx-t7001-border.bin`.
- **Content:** AGXG4G's own 0x800 bytes, copied by the 19H394 kext from 0xfffffff007a4c4f0 (fwif-map). Orchard's A8 file comes the same way from the A8 kext (S:6463-6466).
- **For stage B,** a 0x800-byte zero file should do: our blob rendered with a zero table (capture; inferred to be enough).

**If `ps_gfx` is already on:** `prepare` (T:4694-4696) and `t7000_boot` (T:4813-4815) both refuse with -EBUSY, and nothing is written.
- **DWI must be on:** it is checked at T:4691-4693, and our boot keeps it on.
- **So stage B needs a fresh boot without `j81-gpu.ko`,** whose `activate` holds the GFX domain until reboot (M:10).

### 4. What else to change before stage B (t4)

**Already right:**
- `of_device_id` (0007, pvr_drv.c).
- The EXPERIMENTAL BVNC; it needs `exp_hw_support=1`.
- **AIC:** interrupt index 4 = AIC 138 (T:3205-3215) gives PLATFORM 0x10/0x400, the builder's values. SW_CLR is mapped at T:3240-3256.

**Check in the j81 .config:** `CONFIG_DRM_POWERVR=m`, `CONFIG_DRM_POWERVR_APPLE=y` (depends on `APPLE_RTKIT && ARCH_APPLE`, selects `CRYPTO_LIB_SHA256`) and the firmware loader. A build that links `powervr.ko` suggests they hold (inferred).

**Power order after the diff:** stores at the end of probe → runtime resume → `t7000_boot` → PS on (+bit 28) → bridges → Fender wake. That is the module's order. The one addition is Orchard's K3 store (T:4836-4838), which the module never made (effect unknown).

**Also run** `dt_binding_check` and `dtbs_check` once.

## Not verified / unknown

- **Nothing was compiled or run.**
- **The genpd power-on at attach** is inferred from upstream Linux behaviour; the kernel base code and `pvr_drv.c`'s probe order are not in any context.
- **The alternative** (keep genpd and do the stores in the loader) is untested.
- **Unknown on the A8X:**
  - the A8 perf records;
  - the effect of the K3 store;
  - the content of AGXG4G's border table;
  - the relation of the A8 and A8X bridge blocks;
  - which Mesa or other client would submit jobs.
- **Orchard's minimal-boot loader chain** is not in the context.
- **The j81 kernel config** is not in the context.

## Files

- `RESULT.md`: this note.
- `t1-series-review-5-10.tsv`: patch:file:line / finding / kind / fix.
- `t2-gpu-bridges.tsv`: the selection rule, windows, contents, other selectors, A8 against A8X.
- `t3-stage-ab-plan.tsv`: stages A0, A1 and B, the border file, firmware loading, `ps_gfx` already on, minimal-boot.
- `t4-before-stage-b.tsv`: what to change or check before stage B.
- `diff-series-fixes-2.patch.txt`: part 1 driver (against T; applies cleanly), part 2 the 0005/0010 patch files (no power-domains), part 3 the m1n1 patch file (no `bail`).
