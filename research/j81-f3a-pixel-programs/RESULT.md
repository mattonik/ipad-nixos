# Request 75 result: our pixel-side programs and size words are valid for the A8X, and the stall comes before any of them runs

Offline only. Nothing touched the hardware, and nothing fetched was run.

## Sources

- **Our payloads:** `g5i.gfx` (binning-1) and `g2-clear32.gfx` (request 45). Every 3D payload since request 45 has byte-identical pixel programs (programs page `+0x000`–`+0x2c1`); only the marker variants `g2mb`/`g2mc`/`g2me` differ.
- **Our builders:**
  - `j81_f3a_build.py`: `J81_GFX` puts `prog_hex` at blob `HDR+0x4000`.
  - `j81-gpu.c`: G1 copies that page to region `0x457000`, which PT4[1] maps at GPU VA `0x3_00001000`.
  - `j81-gpu.c` `f3_g2fr`: record words.
  - Request 45's `gfx45.py`: how the page is built.
- **Our 19H394 firmware decode:** 3D loader `0x80007ba4` (`ld3d.txt`) and the loader map `j81-f3a-3dpm-1/t3`.
- **Earlier results:**
  - pixeltask-1;
  - graphics-path-1;
  - request 43 t4 and request 45 t1 (the clear words);
  - 3dstart-1 (the `g2x` readback);
  - poll-1.
- **The battery log:** batches A, P and ZK, and `g2d`.
- **OrchardLinux/mesa `7df85604e5`:**
  - `csbgen/rogue/cr.xml` and `pbestate.xml`;
  - `pvr_rogue_pds_defs.h`;
  - `pvr_arch_g5p.c` (the A8 `apple_g4p` branch);
  - `g5p_mrt_programs.h` and `g5p_usc.c`.
- **OrchardLinux/linux `9d08503bd9`:** `s8003_fill_3d` and `t7000_fill_3d`.
- **Orchard docs:** `SHADERS.md`, `MEMORY.md` and `a10/RENDER.md`.

## Tags

- **code:** our code and payloads, Mesa's XML and encoders.
- **fwdis:** our firmware decode.
- **orchard:** Orchard's driver and docs.
- **capture:** our hardware readbacks.
- **inferred:** a conclusion drawn from the above.

## Short answers

### 1. The programs, word by word (t1)

**Every PDS word decodes cleanly with Rogue's plain DOUT layout.** That layout is src1 in bits 23:16, src0 in 14:8, dst in 2:0, END in bit 26, and it is the one Orchard says the A8 uses (code, orchard). Our page is **byte for byte Mesa's A8 (`apple_g4p`) single-target RGBA8 clear**, which renders on the A8 iPod.

- **Background object:**
  - kick data `{0x1200, 0x10}` = DOUTU, USC `0x3_00001200`, 8 temps, sample rate INSTANCE;
  - kick code at data + `0x20` (the fixed 2×128-bit pixel-shader data size): `f4000002` (DOUTU, END), `d3000000` (HALT);
  - DMA code at `0x1040`: `f4020000` (DOUTD, address in dwords 0–1, control in dword 2, END) and HALT;
  - uniform data at `0x1060`: `{0x3_00001080, 0x90000004}`, which DMAs the four f32 clear values to common-store dwords 0–3.
- **End of tile:**
  - data at `0x10c0`: `{0x3_00001100, 0x90000004, 0, DOUTU(0x1280, 8 temps), 0, 0}`;
  - code at `0x10e0`: `f0020000` (DOUTD, no END), then `f4000202` (DOUTU from 64-bit const register 2 = dwords 4–5, END), then HALT;
  - EOT block: `{0x240000, 0, 0x2, 0}`, i.e. target VA, then packmode U8U8U8U8 << 16 | UNORM.
- **USC (opaque encodings; Mesa A8 forms and Apple's capture bytes):**
  - P1 (72 bytes): four f32→f16 converts from common dwords 3..0 into output halves 3..0, then the A8 long emitpix of 2 words (`1c 21 00 09 00 82`), then END.
  - P2 (66 bytes): the A8 PBE emit `1e 01 00 70`, which takes address and format from the common store, then a branch to byte 64 and END.

**Consistency for the A8X:**
- All addresses fall inside the mapped programs page, with the single A8 execution base `0x3_00000000` (compute runs with the same base).
- Every data segment size matches its size field (question 2).
- The temps (8) are Mesa's `G5P_TEMPS`.
- The A8X shares the A8's compiler family (Orchard: `agx1` backend, A8 = base set), so the A8 forms are the right ones (inferred, strong).
- **Not proven on J81:** emitpix and the PBE emit have never executed here.

**What the 3D loader puts in each register (fwdis map, capture readback `g2x` = record):**

| Register | Receives | Value |
|---|---|---|
| `0x618` EVENT_PIXEL_PDS_CODE | W+0x3b4 | `0x10e0` |
| `0x620` EVENT_PIXEL_PDS_DATA | W+0x3b8 | `0x10c0` |
| `0x628` EVENT_PIXEL_PDS_INFO | W+0x3bc | `0x202` |
| `0x6a0` PDS_BGRND0 | W+0xb0 | `0x0000104000001000` |
| `0x6a8` PDS_BGRND1 | W+0xb8 | 0 |
| `0x6b0` PDS_BGRND2 | W+0xc0 | `0x1060` |
| `0x6b8` PDS_BGRND3 | W+0xc8 | `0x0080000000800000` |

### 2. EVENT_PIXEL_PDS_INFO and PDS_BGRND3 (t2)

Both field layouts are documented in Mesa's `cr.xml` (code), not inferred.

- **`0x628` layout:** const_size bits 0–4, in 128-bit words; temp_stride bits 5–8, in 128-bit words; usc_sr_size bits 9–14, in units of 16 dwords. Either size at 0 skips the task. Bits 15–31 are unknown.
- **`0x628` from the real sizes:** the EOT data is 8 dwords, so 2; it uses no PDS temps, so 0; it puts 4 dwords in the common store, so ⌈4/16⌉ = 1. **The right value is `0x202`, which is ours.** It also equals Apple's A8 capture and Mesa's `g5p_mrt_eot_info_g4p`. **The A7 fix is already in place.** The A9 rule, 2 × ⌈n/16⌉, gives `0x402`: it is an over-allocation and untested on J81.
- **`0x6b8` layout:**

  | Bits | Field | Unit |
  |---|---|---|
  | 0–3 | pds_tempsize | 128-bit words |
  | 4–9 | usc_varyingsize | 16 dwords |
  | 10–15 | pds_varyingsize | 128-bit words |
  | 16–22 | pds_texturestatesize | 128-bit words |
  | 23–31 | pds_uniformsize | 128-bit words |
  | 32–45 | pds_batchnum | – |
  | 55–63 | usc_sharedsize | 16 dwords |

- **`0x6b8` from the real sizes:** uniform data is 4 dwords, so 1; common store 4 dwords, so 1; everything else 0. **The right value is `0x0080000000800000`, which is ours.** It equals Mesa's A8 path and Apple's A10 capture. The A9 rule would give `0x0100000000800000`.

### 3. PBE state (t3)

**PBE words `0x1510`/`0x1550` (W+0x158/+0x160): legal** (code, orchard).

- `0x0200000168800000` decodes as tile-relative, TWIDDLE_2D, RGBA identity swizzle.
- `0x5000001f5000001f` decodes as maxclip 31/31 and size_x = size_y = 5 (32 px).
- They are field for field Apple's A8 twiddled capture form, at 32 instead of 64.

**The rest of the target state: legal.**
- Unused targets 1–7 are the empty rectangle (`0x40` / `0x4000 << 32`).
- The format lives in the EOT word (packmode 0, UNORM 2).
- The target is 4 KiB: one 32×32 tile, no stride since it is twiddled, inside the 16 KiB mapped at `0x240000`.
- Expected result: 1024 × `0xff0000ff`.

**Words Orchard writes that we do not:**
- **The A8's PBE copies:** set A again at `W+0x4c0`, and set B at `W+0x540` (Orchard: "probably for partial renders"). The A8X equivalent offsets are **unknown**, and our firmware's 3D loader reads only the `W+0x158` pairs (fwdis).
- **The A8's `W+0x3d4` = `0x1200`.**
- **The scissor and depth-bias full-base copies:** A9 `W+0x4a0`/`0x490`, A8 `+0x4a8`/`0x498`.
- **The restore words `W+0x610`/`0x614`.**
- **The background-texture copy:** A9 `W+0x5f0`. It is 0 either way.

Everything else Orchard writes on the pixel side we write, or tested with no change: partitions, `0xfd8`, `0x4070` = `0x1fc`, ISP_CTL variants, restore and eot_resume, table bases. The firmware writes `0x1510..` with no PBE_INDIRECT (`0x83e0`) select, which is Apple's own behaviour (fwdis).

**ISP_CTL, one new remark** (code): Mesa's XML names bit 21 as `num_tiles_per_usc` and bits 12–15 as PIPE_NUM. Rogue's doc says even PIPE_NUM values "should never be used on an 8 USC system". Our default `0x0023000f` has PIPE_NUM 0. Apple's `0x0003700f` (PIPE_NUM 7) changed nothing in ZK, so this is a weak lead (t4 rank 5).

### 4. Where the stall is, and the ranked tests (t4)

**The evidence puts the stall upstream of every pixel program** (capture, inferred):
- neither marker landed (batch A);
- `g2d` (INFO = 0, EOT skipped) hangs the same way;
- at the stall, CLK_STATUS shows TSP, PDS, USC and PBE gated with only the ISP running;
- EVENT_STATUS never shows ISP_END_MACROTILE (bit 4), which is not in the firmware's `0x83ec` latch mask.

So the program words and sizes are very unlikely to be the cause.

**The tests:**
1. Poll CLK_STATUS `0x8`, mask/value `0x2` (TSP), no select, to see whether the ISP ever emits anything.
2. The same for `0x40` (PDS), `0x400` (USC), `0x02000000` (PBE).
3. A no-pixel-work payload: `W+0x3a8` = `0x100`, INFO = 0, BGRND3 = 0.
4. A9-rule sizes: `0x402`, `0x0100000000800000`.
5. ISP_CTL `0x0023100f` / `0x0023700f`.
6. A host-RAM dump of region `0x457000` and record W at region `0x144400`.
7. Poll `0x130` mask `0x10`.

**Blocked:** the A8X offsets for PBE sets A and B.

## Not verified

- The USC instruction bitfields (no public A8 encoder table). They are byte-identical to Mesa's A8 forms and Apple's captures; their meaning on the A8X is inferred.
- Who reads the record tail (`W+0x3cc`, `0x5b8..`, `0x680..`, `0x868`) on 19H394.
- Whether PIXELBE_END_RENDER fires with no EOT task (it affects how to read rank 3).
- The PDS_CTRL pixel-task limit (`max_num_pdm_tasks`) is a possible no-fault blocker, but its register offset is not in our sources: **unknown**.

## Files

- `t1-program-decode.tsv`: every programs-page word: PDS fields, USC bytes, consistency checks.
- `t2-pds-size-words.tsv`: CODE/DATA/INFO and BGRND0–3: field layout, units, real sizes, the right value.
- `t3-pbe-state.tsv`: the PBE words and target, and Orchard A8/A9 words compared with ours.
- `t4-ranked-tests.tsv`.
