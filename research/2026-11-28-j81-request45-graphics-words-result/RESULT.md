# Research request 45 result: the packed words for the A8X clear and triangle

Offline only; nothing touched the hardware. The packer reads Mesa's XML as data and runs nothing from it.

## Sources

- **OrchardLinux/mesa `7df85604e5`:**
  - the csbgen XML (`rogue/*.xml`) and `gen_pack_header.py`;
  - the g5p and render-job files.
- **OrchardLinux/linux `9d08503bd9`:** the `pvr_apple*` files, `pvr_job`, and `pvr_rogue_fwif.h`.
- **Our 19H394 firmware decode:** core memory, tag fwdis.
- **Our compute PDS and CDM words**, hardware-tested in runs 99–125.

## Tags

- **code**.
- **fwdis**.
- **orchard**.
- **orchard-mesa**.
- **capture**.
- **inferred**.

## What is now known

1. **The `rogue` XML generation fits the A8X.** Our hardware-tested compute words decode field for field with Mesa's `rogue` XML:
   - K0 `0x2106`/`0x44106`: USC unified size 2/4, common 0/1;
   - K8: `workgroup_size_x` 31;
   - the DOUTD controls `0x10000002`/`0x9000c001`: common-store destinations 0/6, sizes 2/1, last;
   - DOUTU: exe offset `0x300`, temps 4.

   So do Apple's captured A8 graphics words:
   - PBE `REG_WORD0/1` `0x0200000168800000`/`0x6000003f6000003f`;
   - `EVENT_PIXEL_PDS_INFO` `0x202`;
   - `PPP_CTRL` `0x6a0`, `STREAM_OUT1` `0x11`;
   - the g5p `VDM_STATE5` base `0x1082`.

   The context has no `volcanic` XML, and Mesa's g5p path packs with Rogue names.
2. **Every unknown word in request 43's clear sequence is packed (t1).**
   - the PDS background words: `BGRND0` `0x0000104000001000`, `BGRND1` 0, `BGRND2` `0x1060`, `BGRND3` `0x0080000000800000`;
   - the DOUTD control `0x90000004`;
   - the end-of-tile CODE/DATA/INFO (INFO = `0x202`, equal to Apple's capture);
   - the PBE words (linear and twiddled);
   - `ISP_CTL`;
   - the empty TA stream: `PPP_STATE0` `0x300`, `PPP_STATE1` = the PPP block address, `STREAM_TERMINATE` `0xc0000000`;
   - the PPP terminate block `0x02000000 0x00040001 0`;
   - the TE/PPP screen and macrotile words.

   Every one agrees with Orchard's numbers or Apple's captures where those exist. The PDS programs use **our tested A8 DOUT encoder**, and Mesa's derived words come out identical: `f4000002`, `f4020000`, `f0020000 f4000202 d3000000`.
3. **The end-of-tile block is A8-specific.** It is `{target lo, hi, packmode << 16 | 2, 0}` with packmode U8U8U8U8 = 0, so `0x00000002`. It is **not** Rogue's `STATE_WORD0/1`, which holds the address >> 2 with packmode at bits 7–12. Mesa's A8 path and Apple's capture use the A8 form.
4. **G1/G2 must be an empty TA, then the 3D job.** No Orchard driver runs a 3D job without its TA:
   - **A10:** "Start3D loads a null free-list entry";
   - **A9 and A8:** `frag_no_geom` refusals;
   - **the 3D record** uses the PM set and the region headers the TA wrote, and waits on the TA stamp (`CMD_WAIT`).

   Mesa submits a geometry job for every render, a clear-only one included.
5. **19H394 uses the A9 PM model (fwdis, new).** The firmware's PM load (core memory `0x800095a4`):
   - reads the free-list base as a u64 at control `+0x14`/`+0x18` (the A8's page-stack VA is at `+0x18`/`+0x1c`) and writes it to RGX `0x210`;
   - reads the page counts at `+0x20`/`+0x24`.

   So **12 shared A9 sets**, `pm_id` = set + 1, and `CMD_PM {6, slot, pm_id, control}` ahead of the TA (t4). For J81: one set of 3 × 16 KiB, 0x14000 bytes of aux tables at VM `0x1_01000000` (PM/FW-protect), and a 2-block pool.
6. **Register names (t3).** Orchard's A10 code names most of t8's registers. The ones that matter here:
   - `0xf18` ISP_MTILE_SIZE;
   - `0x618`/`0x620`/`0x628` EVENT_PIXEL_PDS_CODE/DATA/INFO;
   - `0xf38` ISP_CTL;
   - `0x6a0`–`0x6b8` PDS_BGRND0–3;
   - `0xc28` TE_PSG;
   - `0x408` VDM_CTRL_STREAM_BASE;
   - `0x470` the TA program (a PDS-relative pointer);
   - **`0x1510+8k`/`0x1550+8k` = PBESTATE_REG_WORD0/1 of target k.** Apple's words decode with them, and Mesa names the A8 pair REG_WORD0/1 (inferred, strong).

   **Unnamed in every file:** `0xe020`/`0xe030`/`0xe080` (per-cluster, index `0x8000`; the A10 has them at `0x11020`/`0x11030`/`0x11080`), `0x4070`, `0x6d0`, `0xfd8`, `0xfd0`, `0xc78`.
7. **The triangle (t2).**
   - VDM: `STATE0` `0x4c002f80`, `STATE4` 4, `STATE5` `0x1082`, `INDEX_LIST0` A8 form `0x6e000600` + {3, 0, 0}.
   - PPP header `0x007f0e67`.
   - `ISPCTL` `0x03c40000`, `ISPA` `0x003e0f00`, `ISPB` `0x0e000000`.
   - region clip `0x80000001`/`0x1`.
   - `OUTPUT_SEL` `0x04010000`, `PPP_CTRL` `0x6a0`, `STREAM_OUT1` `0x11`.
   - viewport 32.0 ×4, 0, 1.0; `WCLAMP` `0x1e3ce508`.

## What is still unknown

- **`ISP_CTL` for the A8X:** the A9's `0x0023000f` (bit 21 has no field in the XML) or the A8's `0x0003700f` (`pipe_enable` 7). G2 uses the A9 value and names the other as the first fallback.
- **The TA record's program slot** (`W+0x88` → `0x470`): which offset it takes (the TA kick's data or its code), and whether J81 needs a program there at all. G1 uses the kick's data offset, as the background object's convention.
- **The PM control's `+0x34` page size** (`0x4000` as on the A9, or `0x1000`), and the `+0x38`/`+0x3c` words the J81 loader also reads.
- **`BGRND3.usc_sharedsize`:** `G5P_MRT_CLEAR_DWORDS` is not in the files; 4 dwords is inferred.
- **The triangle's vertex USC words** (the g5p vertex-output encoder is not in this context) and the fetch PDS: the captured DDMAD form, a form untested by us.
- **Apple's 3D-only command:** not in any file.

## The order of work

1. **G0:** read-only lane check.
2. **G1:** `g1-empty-ta.gfx`: PM set + CMD_PM + empty TA (MTS `0x10`). Read the TA stamp, region headers and TPC.
3. **G2:** `g2-clear32.gfx`: G1's TA, then the 3D job (MTS `0x11`). Expect 1024 × `0xff0000ff`.
4. **G3:** `g3-clear64.gfx`: linear 64 × 64. Expect 4096 × `0xff0000ff`.
5. **G4:** show it.
6. **G5:** the triangle, once the vertex USC words are generated.

The failure meanings for each step are in t5.

## Files

- `csbpack.py`: the packer (pack / unpack / show; reads the XML as data).
- `gfx45.py`: builds every clear word, the programs page and the payloads. Its output is `packed-words.txt`.
- `tri45.py`: packs the triangle words. Its output is `t2-triangle.tsv`.
- `payloads/g1-empty-ta.gfx`, `g2-clear32.gfx`, `g3-clear64.gfx` and their `.expect` files. These are text key/value files:
  - `prog_hex` and `vdm_hex` are page images;
  - the record blocks are listed per record offset.
- `t1-clear-words.tsv`: every clear word, with where it goes, its fields, its value, what it was checked against, and its status.
- `t2-triangle.tsv`, `t3-registers.tsv`, `t4-pm.tsv`, `t5-ladder-checks.tsv`.
- `t6-module-patch.md`: the module patch description, updated.
- `SHA256SUMS`.
