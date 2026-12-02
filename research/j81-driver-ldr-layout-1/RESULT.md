# Request 93 result: the A8X image layout can be derived from the LDR at runtime, as Apple's kext does; only the ring-lane size and a few code constants cannot

Offline only. No hardware, nothing downloaded, nothing fetched was run. No firmware bytes appear here, only numbers, offsets and field names. Scratch copies were used and then deleted.

## Sources

- **Short names used below:**
  - **S** = request 92's `context/orchard-driver/pvr_apple_s8003.c`, the patch-1 tree.
  - **W** = S with `context/series/WIP-optb-j81-on-a9-writers-compiles.patch` applied (reconstructed; it applies cleanly).
  - **B** = `j81_f3a_build.py` (request 92 context).
  - **U** = the upstream `pvr_fw_meta.c` / `pvr_fw.c` / `pvr_rogue_meta.h` (the 2026-11-22 meta-mtp219 context).
  - **L** = `research/j81-ldr-tool-fwif/`: `tables-19h394/` (ldr-records.tsv, buffer-layout.tsv, boot-list.tsv, manifest.json) and `tool/j81_meta_ldr_layout.py`, which reproduces the 19H394 kext's loader.
- **The LDR itself:**
  - The private 19H394 LDR was extracted from `scratchpad/in/kernel` at `__PRELINK_TEXT` file offset 0xe579c8, size 0x1cbb4.
  - Its sha256 `55018c7e…092c2f` matches L's source image.
  - L's tool was re-run on it: ldr-records.tsv is identical, and buffer-layout.tsv has the same values.
  - The walker rule of the diff was re-run in Python with the same result.
  - The extracted file was kept only in a private scratch folder (mode 0700), since deleted.
- **Missing:** `scratchpad/mtool/` is empty; `disassemble-ldr.py` and `minim.py` do not exist there.

## Tags

- **code:** our tool, builder and module.
- **orchard.**
- **upstream.**
- **fwdis:** kext addresses as decoded in L.
- **capture.**
- **inferred.**

## Short answers

### 1. Which LDR fields give the image size, core memory and segments

**No header field does** (upstream/code).
- The LDR header is 16 bytes: dev_id +0x0, sl_code +0x4, sl_data +0x8, pc_ctrl +0xc, crc +0xe (U `pvr_rogue_meta.h:139-145`). 19H394: 0x1aa5500 / 0x10 / 0x1190 / 0 / 0xcaf.
- There is no upstream layout trailer either: upstream reads one from a 4 KiB trailer (U `pvr_fw.c:89-165`), and this file is a bare 0x1cbb4-byte LDR.

**Everything comes from the load records** (code/fwdis):
- **The record chain:** L1 blocks are chained from sl_data. Each has cmd u16 at +0, length +2, next +4 (0xffffffff ends the chain) and cmd_data at +8.
- **LOADMEM** (cmd 0): +8 is the META address and +0xc the L2 offset; the size is L2 length − 6 (U `pvr_fw_meta.c:113-123`).
- **ZEROMEM** (cmd 4): +8 is the address and +0xc the byte count (U `pvr_fw_meta.c:159-160`).
- **The rule:** the segment is address bits 29-30. Each segment's size is align_up(max end − min, 0x1000). Segments are laid out in the order 2, 0, 1, 3, then core memory, which is the LOADMEM extent from 0x80000080. Core-memory ZEROMEMs are skipped. Kext addresses: 0x668fc0c, 0x668fd58, 0x6690040; tool:231-262.

**Worked example, 19H394** (t1):

| region | records (file offset: address + size) | base | size | image offset |
|---|---|---|---|---|
| seg2 | 0x2ad8: 0xc0000000 + 0x38 | 0x40000000 | 0x1000 | 0 |
| seg0 | 0x2b54 .. 0x2fa4 (ends 0x10017970) | 0x10000000 | 0x18000 | 0x1000 |
| seg1 | 0x1500 .. 0x1578 (ends 0x20001448) | 0x20000000 | 0x2000 | 0x19000 |
| seg3 | 0x11e8 .. 0x1200 (ends 0x60002000) | 0x60001000 | 0x1000 | 0x1b000 |
| core memory | 0x2fb8 .. 0x301c (0x80000080..0x80005334) | 0x80000080 | 0x52b4 | 0x1c000 |

- **Core memory** gets fwaddr 0x4001c000 and VA 0xe1c001c000.
- **Skipped records:** three core-memory ZEROMEMs, the stacks (0x14b8, 0x158c, 0x3030).
- **The image** is 0x212b4 bytes, mapped as 0x22000.
- **Handover:** +0xff8, which is seg2 size − 8.
- **Boot configuration:** at +0x200, 0x144 bytes.
- **These are exactly the values our working blob uses** (L buffer-layout.tsv, read by B:65-75; capture).

**Correction to request 64's t2 and my request 92 t1:** "seg0 is larger than 0x1e000" is wrong.
- The records end seg0 at 0x10017970, and its MMU limit is 0x17fff (boot-list.tsv index 1).
- So the J81's seg0 is smaller than the A8's.
- The 0x100228d0 PC sample cannot have been a seg0 address (inferred).

### 2. Can the driver derive them at runtime?

**Yes for every placeholder except the ring-lane size** (code; t2):
- the image size, all four segments (base, size, offset), the core-memory offset and size, and the handover offset are pure functions of the records;
- the thread entry and config writes already come from the records (S:3590-3604, S:752-763).

**A small walker is enough.** `diff-ldr-derive.patch.txt` adds one on W: `t7000_ldr_layout()`, about 60 lines, plus about 50 changed lines. It applies cleanly but was not compiled.
- **It replaces** `t7000_segments[]`, `T7000_IMAGE_SIZE` and `v->coremem*` with values per probe, for the A8X variant only.
- **A9, A8 and A7 keep their tables.**
- **It refuses** a file whose seg2 is not one page at 0x40000000, so +0x200 and +0xff8 stay valid.

**What stays a per-layout or code constant** (not in the records):
- **Core-memory base 0x80000080:** a kext constant (0x6690040). It equals the first core-memory LOADMEM in 19H394, but the 8.1 image starts at 0x80000000 (L RESULT T1).
- **Alignment 0x1000:** a kext global, inferred to be the GPU page size.
- **Segment order 2, 0, 1, 3:** kext code.
- **Data master 7 in OUTA1:** S:3468.
- **Image VA 0xe1c0000000.**
- **Boot-configuration offset 0x200:** S:159.

**What cannot be derived:**
- **Handover contents:** the INIT and CONTROL fwaddrs are chosen by the host from its own object plan (S:3643-3645). They are never in the LDR, and need not be.
- **The ring-control lane size (0x20 or 0x30):** firmware ABI, the stride at which the firmware reads LOG lanes 1-3. It is code, not load metadata, so it stays unknown (M:1116 in request 92).
  - **Probe:** dump heap 0x50000..0x500ff (fwaddr 0xc0050000) after jobs with STATE +0 = 3. A producer at +0x30 means a 0x20 stride; one at +0x40 means 0x30 (inferred; inconclusive if those lanes stay idle).
- **Object sizes and the PLATFORM/INIT/CONTROL/POLICY offsets:** ABI. They stay in `t7000_fw_layout` and `s8003_objects_a8x`.

**Simplest route:** derive for the J81 only. Orchard's A8 and A9 tables are contiguous in the same order and are consistent with the same rule (A8 at 4 KiB, A9 at 16 KiB; t3). With no A8 or A9 LDR here, I cannot prove that derivation would reproduce them (inferred).

### 3. How Orchard gets these values today (t3)

**Fixed tables on both META paths; no header parse in `pvr_apple*.c`.**
- **A9:**
  - `S8003_IMAGE_SIZE` 0x30000 (S:118);
  - the `s8003_ldr_mem` sections table, including core memory {0x80000080, 0x55dc, @0x24000}, with the core-memory zero fill returning NULL (S:724-750, 738-741);
  - the `s8003_image_configure` segments (S:785-792);
  - the handover 0x3ff8 (S:160);
  - the core-memory constants (S:161-162).
- **A8/A7:**
  - `T7000_IMAGE_SIZE` 0x24000 and handover 0xff8 (S:3465-3466);
  - `t7000_segments[]` (S:3564-3571), used by `t7000_ldr_mem` (S:3574-3588) and `t7000_image_configure` (S:3617-3646);
  - core memory refused with the same 0x17f window constant as 19H394 (S:3580).
- **A10:** no LDR; the RTKit image is copied as is (`pvr_apple_t8010.c:185-188`).
- **The LDR walk itself** is in `pvr_meta_ldr_process()` (called S:3248), whose source is in no context (unknown).
- **Upstream** reads sl_data (U `pvr_fw_meta.c:261-264`), takes segments from the file's trailer table (`pvr_fw.c:89-165`) and core-memory size from the feature `meta_coremem_size` (`pvr_fw_meta.c:271-273`).
- **Only Apple's kext computes the layout,** in two passes (fwdis, reproduced by L's tool).

### 4. What in option B I could only check statically (t4)

These need one A9 boot each, ideally old and new kernel side by side:
1. **The A9 init data is byte-identical.** Log sha256 of root/shared at the end of `s8003_init_build`, with POLICY +0x8f8 and MMU_ROOT slot 0 masked (W:936-996).
2. **The hook runs on the A9** without an oops (W:995, W:6695).
3. **The individual words:**
   - CONTROL +0x104c = 1 (W:927);
   - top = 400 at CONTROL +0x1030/+0x1038 and POLICY +0x688/+0x68c (W:851, W:6698);
   - PLATFORM +0x710.. = 4, 5, {0, 340, 474, 550, 723} (W:922-925);
   - INIT +0x480/+0x484/+0x48c = 0x40024000 / 0xe1c0024000 / 0x55dc (W:976-979).
4. **A start state above 1,** if Orchard allows it: the q > 1 POLICY overrides still land last (W:867-871, called at W:994).
5. **A normal render and compute run.**
6. **With `diff-ldr-derive` applied:** boot, and probe once without the firmware file (the allocation moved after the load).

An A8/A7 tester should run the same hash check for `t7000_platform_build` and the flags table (row 11).

## Not verified / unknown

- **Nothing was compiled;** the derivation diff is checked only with `patch --dry-run`, a brace count and the Python re-run of its rule.
- **Orchard's `pvr_meta_ldr_process()` is in no context:** I could not check its `.mem` call semantics (address masking, NULL `write_addr` for LOADMEM) or how it handles the header.
- **The alignment global** (GOT 0x6f2a698) is unresolved; 0x1000 is inferred.
- **The core-memory base rule for builds other than 19H394** is unknown (the 8.1 image differs).
- **The ring-lane stride** is unknown; the probe above is proposed, not run.
- **Whether derivation reproduces Orchard's A8/A9 tables** is unverified (no A8 or A9 LDR here).
- **Tools:** `scratchpad/mtool/` (`disassemble-ldr.py`, `minim.py`) was empty; L's tool was used instead.

## Files

- `RESULT.md`: this note.
- `t1-ldr-fields.tsv`: field / LDR offset or record / meaning / 19H394 value / source.
- `t2-derivable.tsv`: each layout field: derivable? / how / else.
- `t3-orchard-paths.tsv`: the A9, A8/A7, A10, upstream and Apple paths with function:line.
- `t4-a9-tester-checks.tsv`: the static-only items of option B and the tester's pass criteria.
- `diff-ldr-derive.patch.txt`: the runtime derivation for the A8X, against W (applies cleanly; not compiled).
