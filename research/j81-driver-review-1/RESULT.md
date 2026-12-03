# Request 98 result: patches 1-4 are sound; harden 0004's walker; the PM pool is already big enough; the ring lane needs a read-only f3chg probe; a two-stage first boot after patches 5-9

Offline only. No hardware, nothing downloaded, nothing fetched was run, no Apple bytes. Scratch copies were used and then deleted.

## Sources

- **Short names used below:**
  - **T** = the series tree: request 92's `context/orchard-driver/` (the patch-1 tree) with `context/series/0002-0004` applied. All three applied cleanly except 0002's Kconfig hunk; that tree has no Kconfig, so the hunk was reviewed from the patch text.
  - **M** = `to-builder/2026-12-03-j81-research-fullpanel-1/j81-gpu.c` (module, 5160 lines).
  - **B** = `j81_f3a_build.py` (request 92 context).
  - **U** = upstream `pvr_fw_meta.c` (2026-11-22 context).
- **Notes:** `context/research-notes-2026-12-03.md` (WIN1, HOST1, COVER1, COVER8).
- **Earlier results:** requests 92 and 93 (`out96/`, `out97/`).

## Tags

- **code:** module and builder.
- **orchard.**
- **capture:** the 2026-12-03 runs.
- **fwdis:** earlier kext decodes.
- **inferred.**

## Short answers

### 1. Review of 0001-0004 (t1; fixes in `diff-series-fixes.patch.txt` part 1)

**The design is right** (orchard).
- **Hash selection.** `t7000_fw_select()` runs right after `pvr_apple_fw_load()` and before `t7000_ldr_layout()` and the image allocation (T:3282-3300). The A8/A7 keep their fallback (T:4093-4099). The A8X entry has none, so any other file gets -ENODEV after a dev_err naming the hash (T:4100-4101).
- **Conflict resolution.** In 0003/0004 the variants use the `fws` lists (T:6901, 6947, 7000). `fwlay` feeds both PLATFORM writers (T:4254, 4344). The A9 never touches `fwlay`.
- **Kconfig.** `select CRYPTO_LIB_SHA256` is the normal way to get `sha256()` (0002).
- **Endianness.** The walker uses `get_unaligned_le16/32`, which is correct on any host.

**Six walker bugs in 0004** (code). None is reachable while the hash pins the only accepted file; each becomes reachable once a second build is listed. The diff fixes all six:
1. The size guard checks 16 bytes while the loop reads 24-byte L1 blocks (T:3686-3693).
2. An L2 length below 6 is accepted, and so is payload past the end of the file (T:3702-3707).
3. A core-memory extent past the 0x17f << 7 window is accepted (T:3711-3715).
4. seg2's payload is not checked against the boot configuration at +0x200 (T:3730-3732). The kext does check this.
5. An empty segment 0/1/3 gives LIMIT 0xffffffff (T:3808).
6. The image size has no cap below `S8003_SHARED_VA`.

**Cleanup in the same diff:** the bool `.ldr_layout` becomes an `.image_layout` hook, which drops both forward declarations (T:3237-3238).

**Nits, no diff:**
- 0001/0002 have no Signed-off-by. 0003/0004 sign off as `@example.invalid` while From: is your real address.
- The patch numbering is "1/2", "2/2", "3/4", "4/4".
- 0004's message credits "the firmware's own loader"; it is the kext's.
- Member names: `fwlay`/`fws` versus `s->fw`, and `t7000_fw_g4g_19h394` versus `t7001_*`.

**Things that block the first hardware boot but are not bugs in 1-4** (the A8X variant is unreachable today, T:7046-7053):
- `t7000_rev_ok()` refuses 0x00070500 (T:4732-4740). Sketch in diff part 2.
- `t7000_bridges()` would write the A8's bridge store and table on the J81 (T:4595-4602).
- `t7000_boot()` assumes the A8's power model and perf records (T:4648-4673).

### 2. What the next patches need for the 1536x2048 frame (t2)

**PM pool: Orchard's A8 path does not size it from the render** (orchard).
- It allocates `a8_pm_blocks` = 32 blocks of 32 pages (1024 pages, 4 MiB) per VM (T:5329-5331, 5587-5588).
- It doubles that floor for new VMs after an out-of-memory hang (T:6384-6390).
- It grows from feedback only with `a8_pm_grow` (default off, T:5339).
- The cap is 61 blocks (T:5326).

**The A9 path does size it from the render:** max(free-list pages / 32, (50 + tiles) / 32) (T:2751-2757). For 1536x2048 (3072 tiles) that is 98 blocks.

**Our full-coverage panel needed 8 slices (256 pages)** (capture). A module slice is the same 128 KiB / 32-page block (M:753). So the A8 default of 1024 pages is 4 times enough (inferred): pool sizing needs no change.

**What is missing for the J81 is the A9 forms** (patch 12):
- the PM control offsets: Orchard writes the A8 ones (T:5429-5440), the J81 uses the A9 ones; the S records already match (T:5441-5448);
- the TA, 3D and compute records;
- the 3D words 0x628 = 0x402 and 0xfd8 = 4 (B:245-248);
- the PBE at +0x158;
- the two-raster-unit wait list.

**Pool memory** comes from `t7000_pm_obj()`, a GEM object that is vmapped but not GPU-mapped (T:5477-5498). Its page numbers go into the stack (T:5410-5416). This is the module's model.

**Render target: nothing special is needed** (orchard).
- It is a userspace GEM BO mapped through DRM_PVR VM_MAP at a VA Mesa picks in the general heap (T:7099-: base 0x1_00000000).
- Mesa supplies the PBE words, and `t7000_fill_3d()` copies them (T:5751-5752).
- The module's VA 0x40000000 is its own choice and is not needed.

**Grid and size words** come from `s8003_rt_derive()` (T:2221-2262), the same values WIN1 proved. For 1536x2048: header 15360 B, TPC 32 KiB.

**Scanout** (PRIME import) is outside the context: unknown.

### 3. Ring-lane size (t3)

**It cannot be derived offline** (code/inferred).
- The A9's 0x20 (T:199) and the A8's 0x30 (T:3586) are each other builds' values.
- The LDR has no such field.
- The kext and firmware disassembly files are gone from the scratch dir.

**The cheapest probe is read-only and needs no new code** (code).
1. Do a normal module boot and run the usual jobs.
2. Repeat `f3chg` (M:1305-1327) until it wraps. It lists every heap word that changed since load.
3. Look at offsets 0x50000..0x500ff, the LOG control page (B:34).

**Reading it:**
- Lane 0's producer is at 0x50010.
- A stride of 0x20 puts lanes 1/2 at 0x50030/0x50050.
- A stride of 0x30 puts them at 0x50040/0x500a0.
- 0x50070 is ambiguous (lane 3 at 0x20 or lane 2 at 0x30).
- Cross-check the changed entries at 0x51000 + k × 0x2c00.

**If only lane 0 ever posts:** keep 0x30. The 0xc0-byte object then covers both strides.

### 4. `t7000_soc_a8x` (t4)

**Known from the module and captures:**
- `ps_gfx` 0x20320 (M:63);
- PLL lock 0x5004 bit 30 (M:61, 494);
- TVM 0x2d000 + status 0x2d100, MISC_ACG 0x32000, VM 0x23000 (M:64-68, 174-210);
- the PLL4 and MCC words (M:59-75, 186-212);
- bridges: 2 × 33 pairs at 0x201f00000 / 0x201f80000 (M:77, 252-256), to come from DT;
- MHz table, `perf_states` 4, `perf_count` 16 (B:138-141);
- fence (B:151);
- the SLC word 0x00035500_00300001 (fender-configram.tsv);
- revision 0x00070500 and cores 8 from CORE_ID 0x011b0803;
- `settle_ms` 100;
- AIC 138;
- `pbe_3d` 0x158, valid for the A9-form record only (B:258);
- core memory, from the LDR (0004).

**Wrong in 0003** (harmless only because the variant is unreachable):
- `border_fw`, `bridge_reg`/`bridge_val`, `ps_domain` (the module uses genpd, so the A7 model);
- the SLC value (T:4902).

**Unknown:**
- mV (fused per device);
- chip classes {3, 2} (unused, `plat_chip_info` = 0);
- the A8 perf-record check at 0x1c000 on the A8X;
- `te_psg`, `word_3d4`;
- the border table's content;
- whether the PLL4/MCC stores are needed (never ablated).

### 5. Patch order and the first hardware boot (t5)

**Order:**
- **5:** binding.
- **6:** bridges from DT.
- **7:** the T7001 chip, including `rev_ok`.
- **8:** A8X power-up.
- **9:** the SLC word.
- **10:** the dts, moved up from 14.
- **11:** the ring lane.
- **12:** the A9-form records, PM control and 3D words.
- **13:** TEXAS.
- **Dropped:** the old "refuse render" patch.

**The first hardware boot comes after 1-10, in two stages:**
- **Stage A, a firmware file with a different hash.** The probe maps pmgr and bridges, loads the border file and the LDR, then stops with "unknown GFX firmware sha256 …" (-ENODEV). No GPU or PMGR register is written before that point (T:3269-3289, 6827-6840): a truly read-only check of the DT, binding and files.
- **Stage B, the real file.** It prints "A8X GPU: CORE_REVISION 0x00070500 CORE_ID 0x011b0803" (T:4782), then reaches the alive event within 3 s (T:211) and the first DC command.
  - **Success:** no "no alive event" and no "did not take its first command"; renderD128 appears.
  - **Expect** to need `powervr.exp_hw_support=1` for BVNC 7.5.8.3 (inferred).

## Not verified / unknown

- **Nothing was compiled.** The fix diff was checked with `patch --dry-run` on T only.
- **`pvr_meta_ldr_process()`, `pvr_drv.c` (the of_device_id table) and powervr's device-info table** are outside every context.
- **The ring-lane stride** is unknown until the probe; lanes 1-3 may never post.
- **For the A8X power-up, unknown:**
  - the perf-record check at 0x1c000;
  - whether PS_GFX bit 28 is needed;
  - whether the PLL4/MCC stores are needed;
  - the content of the border table.
- **Patch 12** is not run anywhere; the A9-form job path in Orchard's t7000 submitters is not designed here.
- **PRIME import and scanout.**
- **That the A8 default pool (1024 pages) is enough** relies on the module's slice being the same 32-page unit (M:753, inferred) and on one triangle.

## Files

- `RESULT.md`: this note.
- `t1-series-review.tsv`: patch:file:line / finding / kind / fix.
- `t2-next-patch-needs.tsv`: PM pool, set form, memory, aux, region/TPC, grid, target/PBE, 3D words, scanout, timeout.
- `t3-ring-lane.tsv`: each source, the probe step and how to read it.
- `t4-soc-a8x-fields.tsv`: every `t7000_soc` field for the A8X: the 0003 value, our value, source, status.
- `t5-patch-order.tsv`: patches 5+ and the two-stage first boot.
- `diff-series-fixes.patch.txt`: part 1 is the walker hardening and the `.image_layout` hook, against T (applies cleanly; not compiled); part 2 is a text-only patch-7 sketch (`rev_ok`, chip info, chip, BVNC).

## Reviewer note (2026-12-03)

- **The sign-off address is deliberate.** `martin@example.invalid` is what this work uses so that your real address stays out of shared material. Decide for yourself whether a real sign-off identity goes into the patches before anything is sent upstream.
- **What was changed here.** This result names no real address. The places that quoted the patches' `From:` line now say "your real From: address".
