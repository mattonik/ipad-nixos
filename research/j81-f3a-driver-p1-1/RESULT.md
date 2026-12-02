# Request 92 result: patch 1 is behaviour-identical; build the J81 on the A9's INIT/CONTROL/POLICY writers with an A8-shaped PLATFORM hook (option B)

Offline only. Nothing touched the hardware, nothing fetched was run, and the context was not modified. Scratch copies were used and then deleted.

## Sources

- **Short names used below:**
  - **S** = `context/orchard-driver/pvr_apple_s8003.c`, the patch-1 tree.
  - **P** = `context/patches/0001-drm-imagination-apple-t7000-move-the-firmware-layout.patch`.
  - **B** = `context/source/j81_f3a_build.py`.
  - **M** = `context/source/j81-gpu.c`.
  - **A** = `context/orchard-driver/pvr_apple.c`.
- **The context's S is already patched.**
  - `patch --dry-run` says "Reversed (or previously applied)".
  - `patch -R` applies all 11 hunks at their stated base lines with no offset.
  - The file's git blob id is `f1cc341`, which is P's post-image index.
  - So every S line number below is a patch-1-tree line.
- **Earlier results used:**
  - `research/j81-orchard-a8-gpu/t2-fwif-map.tsv` ("fwif-map");
  - `research/j81-f3a-orchard-reference-1/t1, t3` (perf fields, the +0x104c search);
  - `research/j81-f3a-first-command-2`;
  - request 64 (`context/notes/RESULT.md`, `t2-fw-layout-diff.tsv`, `t4-patch-series.md`);
  - request 91's `t4-driver-plan.tsv`.

## Tags

- **code:** our builder and module.
- **orchard:** Orchard's driver.
- **fwdis:** earlier decodes of Apple's 19H394 kext and firmware; only addresses and offsets are quoted.
- **capture:** run results.
- **inferred.**

## Short answers

### 1. Patch 1 review

**It is byte-identical for the A8 and the A7** (code/orchard).
- **The check:** I substituted every `fw->X` and `fw->X + N` in `t7000_init_build()` (S:3899-4047) with the entry's value (S:3777-3800). The result is textually identical to the reconstructed base function, comments and whitespace aside.
- **Widths are unchanged:**
  - put32 for INIT objects, tail, core memory +0 (S:3943-3947), PIO META/size (S:3971-3973), chip info, perf, MHz, mV, IRQ, thread (S:3990-4003) and every CONTROL word (S:4021-4028);
  - put64 for core memory +4, PIO phys, image VA, vm_ptr, border and fence (S:3949, 3971, 4004-4005, 4041, 4044).
- **Both variants get `.fw`:** the A8 at S:6545 and the A7 at S:6590.
- **The A9 is unaffected:** it has no `.fw` and runs `s8003_init_build` (S:6523).

**No real bugs. Nits** (t1):
- **Missing Signed-off-by:** P:1-22 has only Co-Authored-By.
- **Name clash:** `fw` (the layout, S:3927) versus `struct pvr_apple_s8003::fw`, the image memory (S:553, used at S:3681 and S:3307).
- **Long lines:** S:3947 (104 columns, continuation misaligned) and S:4044 (102 columns).
- **Comment:** S:284 calls the entry "the A8's", but the A7, whose firmware is AGXG3 16H88 (S:6788), shares it.
- **Commit message:** P:10 says "same rings"; the 19H394 ring-lane size is unsettled (M:1116).

**Literals still in `t7000_init_build()` that the J81 must override** (t1 rows "j81field").

PLATFORM:
- the CSC block (S:3966-3967);
- the flags (S:3975-3987), where the A8's +0x29c, +0x2b4 and +0x2dc fall inside the J81's perf table;
- the agf_*_ks words at +0x4c8..+0x4d0 (S:4006-4008), which are beyond the J81's 0x318-byte PLATFORM;
- the literal 3 for perf_hi (S:3992);
- the MHz loop bound of 7 (S:3994);
- the mV and chip-info writes, which are unconditional (S:3989-3996).

INIT and channels:
- core memory without a size word (S:3946-3949);
- no CHANNEL+1 +0x778 (S:3950-3956).

POLICY:
- +0x04, +0x10, +0x28 and +0x3c (S:4010-4013);
- `t7000_policy_40` and `t7000_policy_gov` (S:3738-3757, S:4014-4017);
- the +0x1008 stamp (S:4018), which is beyond a 0x938-byte POLICY.

CONTROL:
- +0x28 (S:4020), +0x4a (S:4022) and +0xd16 (S:4029);
- the power literal 1867 (S:4023);
- floor and ceiling with the A8's meaning (S:4024-4026).

**Writers outside `t7000_init_build()`:**
- the handover 0xff8 (S:3466, 3643-3645);
- `t7000_segments[]` (S:3564-3571, read at 3582-3585 and 3622-3637);
- the core-memory refusal (S:3580);
- `t7000_map` using `T7000_IMAGE_SIZE`, not `v->image_size` (S:3681);
- the render-channel header with the CONTROL+0xc knob (S:4084-4114);
- `t7000_publish`'s A8 watermark and entry +12 (S:4772, 4781-4784);
- the A8 record sizes and fillers (S:4793, 5307-5308, 5321, 5363, 5463, 5500);
- the PM control (S:5077-5090);
- the hang report's TA-object offsets (S:6007-6018; a nit).

**Fine as they are:**
- the heap bases (S:3960-3965) and +0x30 (S:4040), which the J81 shares;
- the hardware-object VAs (S:3510-3516);
- the OUTA1 data master 7 (S:3468), which is the J81's +0x30c;
- `max_power_state` (S:3383): the A9 chip only, S:6667.

### 2. Should the J81 reuse the A9 writers? Yes: option B

**Every A9 fact checks out except one word** (orchard/code; t2):
- INIT list +0x64 (S:912 = B:106-107);
- tail +0x44c (S:914 = B:108-112);
- core memory +0x480/+0x484/+0x48c (S:924-927 = B:113-115; the values are J81's own);
- CHANNEL+1 +0x778 (S:922 = B:167);
- CONTROL +0x24 = 0x78 (S:966 = B:118);
- CONTROL +0x30 = 1 (S:967 = B:119);
- tags +0x1044/+0x1048 (S:968-969 = B:120-121);
- POLICY +0x08 u64, +0x10, +0x28, +0x38 = 100 (S:960-963 = B:143-145, 157);
- the timestamp +0x8f8 (S:964; M:1097-1101 writes it as 32-bit; the same clock is inferred);
- the governor pins CONTROL +0x1028..+0x1040 and POLICY +0x688..+0x6f4 (S:846-854 = B:158-162; top = 400 on both).

**The exceptions and additions:**
- **CONTROL +0x104c = 1** (S:970): the 19H394 kext has no such store (orchard-reference-1 t1, fwdis), and the builder writes none.
- **POLICY +0x6fc/+0x7cc = 400:** J81 only (B:146-147; kext 0x6689e68).
- **PLATFORM:** the J81 is A8-shaped, shifted (B:123-153 against S:3959-4008), not the A9's (S:929-957).

**Why B:**
- **The J81's non-PLATFORM interface is the A9's, word for word.** Option A would re-encode the A9's INIT, CONTROL, POLICY and pin words as data inside the A8 writer: about 15 new fields and conditionals in a function the A8 and A7 depend on, plus a duplicate of `s8003_init_pins`.
- **The job path points the same way.** The J81 already runs the A9 channel form (M:2624-2643 = `s8003_channel_init`, S:1471-1487), the A9 publish form (M:2375-2376) and the A9 records and PM control (request 64 t2).
- **B touches the A9, but only by moving code,** checked statically: every write statement is preserved, and only the planned renames differ, each equal to the old value.
- **Diff size:** B measures +338/−140, about 120 of those lines moved. A is estimated at about +300/−30 (not written).
- **Cost of B:** one A9 boot and one A8 boot to confirm. Patch 1's INIT and CONTROL fields become g4p_b0-only; drop them from patch 1, or keep them unused.

### 3. The J81 entry (patch 10) and the structural deltas

The full table with sources is t3; the C is in `diff-j81-entry.patch.txt` (option B).

**The PLATFORM fields:**
- `plat_border` 0x1b8 (B:150);
- `plat_pio` 0x1c0 (B:129-134);
- `plat_chip_info` absent (B:127; a candidate at +0x290 is unresolved);
- `plat_perf_hi` 0x29c = 4 (B:138);
- `plat_perf_count` 0x2a0 = 16 (B:139);
- `plat_mhz` 0x2a4, 9 rows (B:140-141);
- `plat_mv` absent;
- `plat_irq` 0x2e4;
- `plat_thread` 0x2f0;
- `plat_fence` 0x2f8 (B:151);
- `plat_image_va` 0x300 (B:127);
- `plat_vm_ptr` 0x308;
- the flags list {0x250, 0x258, 0x26c, 0x270, 0x274, 0x288} = 1 (B:125).

**INIT and CONTROL go through `s8003_init_build`.** If the fields are kept, they would be:
- `init_objects` 0x64, `init_tail` 0x44c, `init_coremem` 0x480;
- `ctl_temp` 0x24, `ctl_power` 0x1028 (3348 is the A9's value; the J81's own is unknown);
- `ctl_floor` 0x102c;
- `ctl_tag_host` 0x1044, `ctl_mmu_root` 0x1048.

`ctl_ceiling` has no A8-meaning word on the J81: it has four pin words instead (B:161-162).

**Corrections to the question's delta list:**
- **The IRQ word is not absent** (code/fwdis). B:125's +0x2e4/+0x2e8/+0x2ec = 0x10/0x400/0x20. That is exactly S:3999-4001's formula for AIC 138 (S:3152) with `AIC_TIME` 0x1020 (S:104), as the fwif-map decode says. The existing field covers it.
- **The thread word needs no new code.** A little-endian u64 `sp << 32 | pc` at +0x2f0 is the same 8 bytes as put32(pc) at +0x2f0 and put32(sp) at +0x2f4 (S:4002-4003).
- **+0x30c = 7 is `plat_vm_ptr`'s high word** (u64 0x7_00000000 at +0x308, fwif-map; inferred).
- **The 16-entry perf table has the A8's own shape.** The A8 also writes count 16 (S:3813) with 16 MHz rows at +0x314.. and mV after them. It needs two SoC fields, `perf_states` and `nr_mhz`, not a new mechanism.
- **mV, chip info and the CSC block** take a "0/NULL = none" guard.

**What a field cannot express, and how the diff does it:**
- **Governor pins:** `s8003_init_pins()` (A9 code, with `v->perf_states`).
- **POLICY +0x6fc/+0x7cc:** `t7001_init_chip()`.
- **CONTROL +0x104c:** moved into the A9 hook.
- **Object sizes:** `s8003_objects_a8x`.
- **Channels:** `.channels_init = s8003_channels_init`.

### 4. Patches 2-4

**Where to hash** (orchard):
- In `pvr_apple_s8003_init()` between S:3247 (after `pvr_apple_fw_load`) and S:3248 (`pvr_meta_ldr_process`), on `apple->fw_image`/`fw_size`.
- Not in `pvr_apple_fw_load` (A:325-346), which the A10 shares.
- It needs `<crypto/sha2.h>`. Whether CRYPTO_LIB_SHA256 is selected in the Kconfig is unknown (the Kconfig is not in the context).

**Where the A8 segments are used:**
- `t7000_segments[]` (S:3564-3571) is read only by `t7000_ldr_mem` (S:3577-3585) and `t7000_image_configure` (S:3622-3637).
- The image size is used at S:3465, S:3681, S:3947-3949 and S:6547/6592.
- The handover is at S:3466 and S:3643-3645.
- The core-memory refusal is S:3580.

**What is wrong in the outline** (t4 rows "outline:"):
- **A hash cannot select the layout.** `s8003_layout_plan(v)` and `kvzalloc(v->image_size)` run before the firmware is loaded (S:3235-3244). Let the compatible pick the variant and its layout, and let the hash only verify.
- **Pinning the A8/A7 entry is not low-risk.** The A7's AGXG3 file shares the entry (S:6590, S:6788), and S:268-271 cites 12.5.8 kexts as well as 12.4. Pin only the J81.
- **Patch 3's premise is false.** `s8003_ldr_mem` and `s8003_image_configure` use fixed tables too (S:726-734, S:781-792). Put a segment table, the image size and the handover in the layout (about 15 lines) instead of deriving them.
- **There is no kunit test** in patch 1 (outline row 1).
- **Patch 10 can name the IRQ.**
- **Patch 12 (refusing render jobs) is obsolete,** because the A8X renders (B:245-248).
- **`policy_size`, `rec` and `pm` belong in the variant,** not in the offset table.

## Not verified / unknown

- **Nothing was compiled;** the diff lists its own gaps.
- **Undefined or unused symbols:** `t7000_soc_a8x` (patch 7); `s8003_variant_a8x` is unused until `s8003_variant_of` (S:6632) returns it.
- **Unknown values:**
  - the J81 image size, core-memory offset and size, segments and handover (the private layout table);
  - the ring-lane size (0x20 or 0x30, M:1116);
  - the J81 power envelope (B:160);
  - CONTROL +0x4a;
  - POLICY +0x20;
  - whether +0x254 lockup detection should be on in production;
  - the chip-info location (+0x290 is a guess).
- **The J81 LDR's start-threads record form against `t7000_ldr_start_threads`** (S:3590-3604) needs an in-kernel boot. `thread_pc` should be 0x20000000 and `thread_sp` 0x8000b3c8.
- **Whether AIC 138 is delivered** when the firmware raises its interrupt is untested (we poll).
- **The parser:** `pvr_meta_ldr_process` and the Kconfig are outside the context.

## Files

- `RESULT.md`: this note.
- `t1-patch1-review.tsv`: file:line / finding / kind (ok, nit, bug, j81field) / fix.
- `t2-option-a-vs-b.tsv`: each A9 and J81 fact with its lines, then size, risk, duplication and the recommendation.
- `t3-j81-layout-entry.tsv`: every layout field and extra word for 19H394: value / source / status / how it is expressed.
- `t4-loader-hash-points.tsv`: the hash point, where the segments, image size and handover are used, and the outline corrections.
- `diff-j81-entry.patch.txt`: the option-B diff against the patch-1 tree (`patch -p1 --dry-run` clean; not compiled).
