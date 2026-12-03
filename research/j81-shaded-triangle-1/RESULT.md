# Request 103 result: a shaded triangle on the A8X: the g5i page decoded, a position ramp needs 3 new programs-page blocks, a Gouraud colour needs 6 PPP words, a coefficient program and two USC edits

Offline only. Nothing touched the hardware. No Apple binary was needed; the private decodes were not opened.

## Sources

- **Context:**
  - `g5i.gfx` (`prog_hex`, `vdm_hex`), decoded locally;
  - `gen_j81_clear_rpl.py` (its `--tri`/`--full` patches and checks);
  - `j81_gfx_resize.py`;
  - the stage C3/C5 results and README.
- **Our generators:**
  - `research/j81-f3a-binning-1/g5w.py`: the g5i vertex program, rebuilt byte for byte;
  - `j81-f3a-g5-2/t1-g5-words.tsv`: the VDM/PPP words;
  - the kernel library `j81-f3a-timelimit-1/j81_kernel_library.py`: the proven ALU, mov-imm, shift and wait forms.
- **My request 75 t1:** the clear's programs.
- **OrchardLinux/mesa `7df85604e5`** (local copies of the public tree):
  - `g5p/g5p_usc.c` (`iterator_g4p`, `g5p_usc_position_xy`, `g5p_usc_emit`, `g5p_usc_vout`);
  - `g5p/pco_g5p_general.c` (`plan_varyings`, `hoist_iterators`, `read_varying`, the vertex/fragment bank rule);
  - `vulkan/pvr_arch_g5p_gfx.c` (`varying_program`, `static_vary`, `static_frag` SIZEINFO1/2, OUTPUT_SEL);
  - `vulkan/pvr_arch_g5p.c` (the A8 EOT format words);
  - `g5p_pbe.h`;
  - `pds/pvr_rogue_pds_defs.h` (DOUTI fields);
  - csbgen `ppp.xml` and `vdm.xml`.
- **OrchardLinux/gpu docs:**
  - `SHADERS.md` (the A8 iterator, flat, one-word emit, gl_FragCoord);
  - `a10/RENDER.md` (the captured DOUTI words and SIZEINFO1 `0x00800420` for one vec4; vertex outputs 0–3 position, then varyings);
  - `a9/FIRST-TRIANGLE.md` (the vertex unified-store size).

## Tags

- **code:** our code, payloads and generators; Mesa's source and XML.
- **capture:** our hardware results.
- **orchard:** Orchard's docs and Apple captures they report.
- **inferred:** my reading, not proven.

## Short answers

### 1. The g5i programs page (t1)

**What is on the page** (code, capture):

| Offset | Program |
|---|---|
| `+0x000`/`+0x020` | **Fragment kick**: DOUTU to USC `0x1200`, temps 8; then DOUTU END, HALT. One program serves both the background object (PDS_BGRND0) and the triangle (primitive SHADERBASE `0x1000`). |
| `+0x040` | Uniform DMA code (TEXUNICODEBASE `0x1040`). |
| `+0x060`/`+0x080` | The clear colour's DMA data and floats. |
| `+0x440`/`+0x460` | The triangle colour's DMA data (UNIFORMDATABASE `0x1440`) and the green floats. |
| `+0x200` | **The only fragment program**: four f32→f16 converts from common dwords 3..0 into output halves 3..0, emitpix 2 words, END. |
| `+0x0c0`/`+0x0e0`/`+0x100`/`+0x280` | End of tile: data, code, block (target VA and format `0x2`), USC. |
| `+0x140`/`+0x160`/`+0x300` | The TA end-of-stream program. |
| `+0x400`/`+0x420` | **Vertex PDS** (VDM_STATE2/3 `0x1400`/`0x1420`): DOUTW of the vertex index into r0 (control `0x80000000`), DOUTU of USC `0x1500` (cc, END), HALT. |
| `+0x500..0x5dd` | **Vertex USC** (t1 lists every instruction): |
| | • the marker store (`0x600d7e50 + i`); |
| | • positions from the index: x = −0.5 + (i & 1), y = −0.5 + (i >> 1), built with imul on float bits; z 0.5, w 1.0; |
| | • four temp-form outputs, the last at `+0x5d8`; |
| | • padding, END `+0x600`. |
| `+0x480`/`+0x490` | The device HALT (stream-out data, and VARYINGBASE `0x1490`). |
| `+0xc00` | Unused vertex floats. |

**Proven on J81:** every word on the page (the triangle renders).

### 2. What one interpolated varying needs (t2)

**(a) Vertex side** (code):
- outputs 4–7 after the position (the varyings follow x, y, z, w);
- VDM_STATE4 vs_output_size 4 → **8** (VDM `+0x08`);
- TA_OUTPUT_SEL `0x04010000` → **`0x08010000`** (`+0x144`);
- VARYING0 (`+0x104`) 0 → **4** (f32_linear = perspective f32 components; flat is bits 8–15, no-perspective 16–23).

**The varying header needs no change.** `0x001c0000` only says the three VARYING words follow; the count is in VARYING0.

**The compression words are not ours.** `00200800`/`00090090`/`00000200` are the TA's own output. The TSP vertex becomes RHW + 4 colour dwords, and the TA writes the bigger sizes.

**(b) Pixel PDS: a coefficient program at VARYINGBASE.** It is data, then code at data + 16 × pds_varyingsize.
- **Data** (two DOUTI items): `03000000 00000000` (W, set 0) and `030d0202 80400000` (GOURAUD, 4D, perspective, TSP offset 2 = TSP dword 1, dest set 1, last).
- **Code:** `f0000004 f4000104 d3000000` (DOUTI c64 reg 0, DOUTI END c64 reg 1, HALT).
- **SIZEINFO1:** `0x00800420` (pds_varyingsize 1, usc_varyingsize 2).
- **Evidence:** the item words are Rogue's DOUTI fields and equal Orchard's A10 capture; Mesa says the A8 uses the A9's words (orchard). The code words are our proven plain DOUT layout with dst 4 (inferred).

**(c) Pixel USC.** It reads the iterated colour with the **A8 narrow iterator** `18 01 00 a1 04 01 04 00`: 4 components as f16 from coefficient slot 1 into halves 0..3, exactly the output layout. Then:
- wait `4d 00`;
- emitpix `1c 21 00 09 00 82`;
- END.

There is no "move from varying": **the iterator family is the read** (orchard). For a single float, the f32 iterator `18 09/11 ...` exists, but it then needs an f32→f16 convert from a register, which we have never flown.

**Proven on J81:** wait, emitpix 2, END and the DOUT forms. The narrow iterator, DOUTI and vout slots 4–7 are not (A8 iOS captures / Mesa).

### 3. The position ramp (t3)

**No PDS iteration is needed for x and y** (code). The USC reads the raster position natively with `1c 21 DD 68` (2 words):
- the values are unsigned fixed point in 1/16 pixel, whole-target coordinates;
- Mesa makes gl_FragCoord.xy of them as value / 16, so a pixel centre is 16x + 8 (inferred);
- Mesa has no A8 branch for it, and Orchard reports `ivec2(gl_FragCoord) % 3` correct on the A8 [HW].

**Tile origin + in-tile position is not needed**, unless 3a shows tile-relative values.

**Output format** (capture, orchard):
- **UNORM path:** 4 × f16 in halves 0..3. The PBE stores channel k in byte k (RGBA swizzle), so memory `0xff0000ff` is the clear (1, 0, 0, 1). On the panel (bytes B, G, R, X) channel 0 is blue: `0xff0000ff` shows blue, `0xff00ff00` green.
- **Integer path (easiest for a computed ramp):** pack one word with byte 2 = red, byte 1 = green, byte 0 = blue, and emit 1 word (`1c 11 00 09 00 82`) with the EOT format word `0x00000008` (Apple's A8 RGBA8UI form). The bytes are stored as packed.
- **Fragment registers are bank 0.** Our compute ALU forms become fragment forms with destination byte `0x03` → `0x01` and the header's operand bank bits cleared (Mesa's rule). Destination `0x01` itself is proven by our clear's convert.

### 4. Record fields (t4)

**No 3D or TA record field changes for either variant** (code, inferred):
- EVENT_PIXEL_PDS_INFO `0x402`, `0xfd8` = 4, usc_pixel_output_ctrl, pixel_output_width 2, pds_bgnd, pds_pr_bgnd (0, no partial renders), ta_program `0x1140` and the scratch words all stay.
- The 1-word integer emit fits width 2 (Mesa keeps 2 for the A8 RGBA8UI target).

**What changes lives elsewhere:**
- in the PPP state of the VDM page: SHADERBASE, VARYINGBASE, SIZEINFO1, OUTPUT_SEL, VARYING0;
- in the VDM stream: VDM_STATE4;
- in the programs page: the EOT format word `+0x108` for the integer path.

**Open:** whether the A8X counts SIZEINFO1's usc_varyingsize at twice the documented unit, as it does EVENT_PIXEL_PDS_INFO's (try `0x00800440` second).

### 5. Edit lists (t5; every word with old and new value)

**All variants: give the triangle its own fragment program, so the background keeps P1.**
- VDM `+0x114` `00001000` → `000016c0`;
- programs `+0x6c0` = `00001700 00000010`;
- programs `+0x6e0` = `f4000002 d3000000`;
- the new USC goes at `+0x700`.

**Variant 3a (smallest).** USC `+0x700` = `6800211c 111c004d 82000900 00008000` (position read, wait, emit r0, END), and programs `+0x108` `2` → `8`.
- Every triangle pixel should read **16x + 8**.
- In `--full --cover` every pixel is the triangle (word index y·1536 + x).

**Variant 3b (the ramp).** The same, with shifts, mov_imm and iadd in bank 0 (25 USC words at `+0x700..+0x760` in t5).
- 32×32: word = `0xff000080 + (8x << 16) + (8y << 8)`;
- full panel: `+ (x >> 3) << 16 + (y >> 3) << 8`. Red grows to the right and green downwards, as blgrad.

**Variant 2 (Gouraud):**
- the six PPP/VDM words above;
- coefficient data/code at `+0x4a0`/`+0x4b0`;
- the vertex tail `+0x5c8..+0x640` (R = (i & 1)·1.0, G = (i >> 1)·1.0, B = 0.5, A = 1, END moved to `+0x640`);
- USC `+0x700` = `a1000118 00040104 211c004d 82000900 00008000`.
- **Expected (32×32, RGBA memory):** ch0 = (x + 0.5 − 8)/16, ch1 = (y + 0.5 − 8)/16, ch2 = 0.5, A = 1.
- **To see red as red on the panel:** set the gfx `td_block64` entry 32 low dword `68800000` → `60a00000` (BGRA swizzle).

**The generator, no kernel change** (code):
- **3a/3b:** change only existing nonzero VDM words, so `--tri` still accepts the page.
- **Variant 2:** adds a nonzero VDM word, so `--tri`'s `assert len(nz) == 61` must accept 62.
- **Checks:** `--tri`'s 904/120 count check and `--full`'s all-`0xff00ff00` check will report a mismatch, as they should for a ramp. Read the target, or the panel with `/tmp/j81-show`, instead, or give the generator a check-free or expected-function option.
- `j81_gfx_resize.py` leaves all these offsets alone.

## Ranked experiments

1. **3a** (`--tri` and `--full --cover`).
   - triangle words = 16x + 8: the position read works, absolute;
   - values below 512 that repeat every 32 px: tile-relative (add the tile origin);
   - all zero: the read form is wrong on the A8X;
   - sentinel, or a stall: the 1-word emit or format 8. Retry with format 2 and the 2-word emit: non-sentinel garbage then proves the task ran.
2. **3b:** the ramp. A wrong but position-dependent pattern means a bank-0 ALU form is wrong. Bisect by emitting after each instruction.
3. **2 with SIZEINFO1 `0x00800420`.**
   - a smooth gradient: done;
   - a flat or zero colour: try `0x00800440`, then the A8 f32 iterator;
   - a TA stall: the VDM_STATE4 / OUTPUT_SEL pair (revert one at a time);
   - a 3D stall: the DOUTI code (try the coefficient code alone with VARYINGBASE data unchanged and SIZEINFO1 `0x00800400`).

## Not verified / unknown

- **Nothing new is flown on J81:**
  - the raster-position read (`1c 21 DD 68`);
  - the bank-0 ALU forms;
  - the 1-word emitpix;
  - EOT format `0x8`;
  - DOUTI and the narrow iterator;
  - vout slots 4–7.
- Whether the raster position includes the +8/16 centre offset, and whether it is absolute.
- The usc_varyingsize unit on the A8X (doubled or not).
- Whether `--cover`'s magnified triangle gives a visible Gouraud range on the full panel (its visible colours span about 0.08–0.42). 32×32 or a non-cover resize shows the full range.
- Round-to-nearest of f16 0.5 → `0x7f` or `0x80`.

## Files

- `t1-programs-page-map.tsv`: every block of the g5i programs page.
- `t2-varying-path.tsv`: vertex outputs → PPP → coefficient PDS → USC read, with the proven state of each.
- `t3-fragcoord-ramp.tsv`: the position read, the bank rule, output formats, display byte order, predictions.
- `t4-record-fields.tsv`: the 3D/TA record fields and what changes.
- `t5-edit-lists.tsv`: variant / page / offset / old / new / proven? / purpose, 124 word edits for variants 3a, 3b-32, 3b-full and 2.
