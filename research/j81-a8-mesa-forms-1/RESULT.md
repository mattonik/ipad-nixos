# Request 108 result: Apple's A8 encoder decoded statically; the no-perspective iterator is byte 3 without 0x80, and the decode reproduces all 17 captured A8 forms

## Sources

- **Orchard Mesa**, read through `gh api` at commit `a2aeba00bd66d8205e96bfda50e86a7860ef39a7` (main, 2026-12-05, the merge of pull request #57). Files read: `src/imagination/g5p/g5p_usc.c`, `g5p_usc.h`, `pco_g5p_general.c`, `pco_g5p_general.h`, `README.md`, `meson.build` and `tests/*.c`.
- **The request's context:** `refusal-sites.txt`, the `iterator_g4p` and `emit_tex_ext` excerpts, `exp-a8-linear-as-smooth.diff` and `zink-nir-dump-probe.log`.
- **Apple binary:** `libLLVM.dylib` from the iPadOS 15.8.8 19H422 (iPad5,3) dyld shared cache, sha256 `4ac80473…18a0710` (the full hash is in t4). This is the AGX1 LLVM backend. It holds the A8 (G4) instruction selector, MCInstrInfo and the MC code emitter.
  - `AGXCompilerCore-S2A8` and `AGXMetalA8X` were not decoded.
  - `ds.g4p` was not checked.
- **Not read:** upstream Mesa's Rogue `pco` sources. They were not needed.

## Tags

- **code:** Orchard Mesa source at the commit above.
- **dis:** my decode of the 19H422 `libLLVM.dylib`, given with an address or symbol.
- **capture:** Apple A8 output captured on a device, as quoted in Orchard's sources (a8-shadercap / a8-passcap).
- **orchard:** Orchard's own notes and comments describing those captures.
- **inferred:** reasoning that is not directly shown by any of the above.

## Short answers

### A. The static route works, and the encoder lives in libLLVM.dylib

- **Where the encoder is.** In 19H422, A8 machine code is emitted by the AGX1 LLVM backend in `libLLVM.dylib`, not by the AGXMetalA8 bundle (dis). Instruction names are stripped to numbers, so each opcode was identified through ISel and the encoder: `getBinaryCodeForInstr` at 0x1bbb28eb0, `InstBits` at 0x1bc9a7d50, and `encodeInstruction` at 0x1bbb26c64.
- **How an instruction is emitted (dis).**
  - A form starts as the per-opcode 64-bit base, OR'd with its operand fields.
  - The encoder writes Size bytes, most significant first.
  - Then the encoder trims trailing zero halfwords (0x1bbb2b3d8). While at least 3 bytes remain and the last two are both 0, it drops them and clears bit 0 of the new last byte. Bit 0 of bytes 1, 3 and 5 is the continuation bit.
  - The A8 sample has its own 12-byte emitter at 0x1bbb282ac (dis).
- **The proof.** My field tables (`work/scripts/forms.py`) reproduce every captured A8 form quoted in `g5p_usc.c`/`g5p_usc.h` byte for byte. That is 17 forms (capture):
  - the four iterator shapes;
  - the position W read `18 09 DD 00` and the f16 set-1 pair `18 11 02 01 00 01 04 00`;
  - the flat read `18 09 00 01 0e 01 60 00`;
  - the 2D f16/f32, cube and level-in-register samples;
  - the Metal blit read `1a 79 DD 41 00 01 ac 01 CC 01 14 80`;
  - the three vertex forms `a8|ac|a4 05 … LL 80`;
  - the multi-image 2D and cube samples.

### The iterator forms

- **No perspective (priority 1).** This is the perspective form with byte 3 bit 7 clear. The bit is the W-divide operand pair: projective opcode 10988 against non-projective 10987, encoder cases 0x1bbb28fcc and 0x1bbb28f44 (dis).
  - Apple's two captured screen-linear reads use exactly this opcode family. They are `18 09 DD 00` (10987) and `18 11 02 01 00 01 04 00` (10553), so the form is capture-backed (capture + dis).
  - For the zink blit, the result is `18 11 DD 01 (4S) 00` for each pair of f32 components (dis; not captured at slot > 0).
- **Byte layout (dis).** Before the trim:

| Byte | Contents |
|---|---|
| B0 | 0x18, \| counter-1 bit 0, \| predicate in bits 5–6 |
| B1 | (count&3)<<3 \| 1 \| (dst bits 8–9)<<1 \| (W addr bits 2–4)<<5 |
| B2 | dst & 0xfe, \| saturate in bit 0 |
| B3 | 0x01 \| 0x20 for 4 components \| (addr bits 8–11)<<1 \| 0x80 perspective |
| B4 | addr (= slot<<2) |
| B5 | 0x01 \| (W addr bits 5–11)<<1 |
| B6 | mode<<5 (pixel 0, sample 1, centroid 2, flat 3) \| 0x04 for f16 |
| B7 | 0 |

- **Other modes** (dis, not captured):

| Mode | Change | Example (1×f32, slot 4) | Opcodes |
|---|---|---|---|
| Centroid | B6 \|= 0x40 | `18 09 04 81 10 01 40 00` | 10981/10982 |
| Sample-rate | B6 \|= 0x20 | — | 10991/10992 |
| Saturate | B2 bit 0 | `18 09 05 81 10 00` | FITR_SAT 10989, 0x1bb99e530 |
| Second dependent-read counter | B0 bit 0 | `19 09 04 81 10 00` | — |

  - The counter-1 meaning is inferred. It is the A9's DRC1 position too: `out[0] |= 1` (code).
- **Orchard's narrow-only-at-slot-1 rule is not needed.** Byte 4 is the address for every iterator opcode (dis).
- **Addresses up to 4095 fit.** Address bits 8–11 go in byte 3 bits 1–4 (dis).
- **The destination half must be even**, because B2 bit 0 is saturate. Orchard's `iterator_g4p` does not check this (code).

### The texel reads

- **The probe's read is 2D, not 1D.** "dim 1" in the refusal is `GLSL_SAMPLER_DIM_2D`, and the NIR dump says `2D` (code).
- **The read for gpu-probe:** `1a 79 DD 41 00 01 ac 09 CC 01 00 80`. It is a 2D read with an f32 result and an f32 level in coord+2 (dis + capture fields; the combination is not captured).
  - Byte 6 `ac` decodes as 2D, LOD mode 2, float result and read. It is the captured blit value.
  - Byte 7 `09` decodes as "level in the register after the coordinate". It is captured in Apple's varying-level sample.
  - The builder ties these two together. G4SamplerConfig slot 36 at 0x1bb982e94 derives op5 from LOD kind through the table at 0x1bc78f014, and op6 is set exactly for LOD kinds 5 and 6 (dis).
  - The bytes are identical to Orchard's existing `PVR_A8_TEXFETCH_LEVEL=apple` form (code). So only Mesa plumbing is needed (t5 rank 2).
- **Integer results** clear byte 6 bit 3: `a4`. Apple's vertex RGBA32Sint read is captured with `a4`.
- **A uniform level** can go in operand V4 (byte 10). The V4 field has no temp/common bit, so only a common-store level fits there. That is the blit's `… 01 14 80` form (capture).
- **1D, 3D and array: unknown.** The dim field op4 is two bits (2 = 2D, 3 = cube). The array flag is probably byte 6 bit 1 (Apple's `8a`, orchard), but where the layer goes is unknown.
- **Orchard bug (dis + code).** `sample_g4p`'s single-image path writes `sampler_dword << 1` into byte 6 bits 1–3. Those bits are the array, read and float flags. The sampler is register operand V2, which lives in byte 1 bits 6–7, byte 5 and byte 11. The single-image bytes `59`/`79` always select sampler dword 4. Any other sampler dword silently samples with dword 4's sampler and sets wrong flags.

### The other sample forms

- **Captured and reproduced:** 2D implicit LOD (f16/f32), cube, level in register (`a8 09`), multi-image slots and the vertex forms (capture).
- **Bias** is `98 09`, with the bias as f32 in coord+2. This is LOD kind 5: op5=1, op6=1 (dis). Apple's tex_bias has byte 6 `98` (orchard). The combination is not captured.
- **Gradient** is byte 6 `b8` (orchard). The gradient LOD kinds never set op6 (dis), and where the derivatives go is unknown.
- **Offset and shadow compare: unknown.** The undecoded immediates op7, op8, op10 and op15 are candidates (dis, t3).
- **Cache hints:** op13 is `SMPCMode`/`SMPWriteCMode` (byte 7 bits 5–6) and op14 is `SMPSLCMode` (byte 9 bits 6–7) (dis).

### B/C. Captures still needed

- **Route C (code + dis).** Saturate and counter 1 sit in the same bits on the A9 (byte 2 bit 0, byte 0 bit 0). The A9 centroid is a mode bit as on the A8, so these are probably right, but each still needs a capture.
- **Route B.** Compile these on the J81 under iPadOS. Every function is listed with its full signature.

```metal
#include <metal_stdlib>
using namespace metal;
struct VNP { float4 pos [[position]]; float4 t [[center_no_perspective]]; };
struct VC  { float4 pos [[position]]; float4 t [[centroid_perspective]]; };
struct VSR { float4 pos [[position]]; float4 t [[sample_perspective]]; };
struct V   { float4 pos [[position]]; float4 t; float4 u; };
fragment float4 itr_npc2(VNP in [[stage_in]]) { return float4(in.t.xy, 0, 1); }
fragment float4 itr_npc4(VNP in [[stage_in]]) { return in.t; }
fragment float4 itr_centroid(VC in [[stage_in]]) { return in.t; }
fragment float4 itr_sample(VSR in [[stage_in]]) { return in.t; }
fragment float4 itr_sat(V in [[stage_in]]) { return saturate(in.t); }
fragment float4 itr_drc1(V in [[stage_in]], texture2d<float> t [[texture(0)]], sampler s [[sampler(0)]]) {
  float4 r = 0; for (int i = 0; i < 12; i++) r += t.sample(s, in.t.xy + float(i) * in.u.xy); return r; }
fragment float4 rd2d_var(V in [[stage_in]], texture2d<float> t [[texture(0)]]) { return t.read(uint2(in.t.xy), uint(in.t.w)); }
fragment uint4  rd2d_u(V in [[stage_in]], texture2d<uint> t [[texture(0)]]) { return t.read(uint2(in.t.xy), uint(in.t.w)); }
fragment int4   rd2d_i(V in [[stage_in]], texture2d<int> t [[texture(0)]]) { return t.read(uint2(in.t.xy), uint(in.t.w)); }
fragment float4 rd1d(V in [[stage_in]], texture1d<float> t [[texture(0)]]) { return t.read(uint(in.t.x)); }
fragment float4 rd2da(V in [[stage_in]], texture2d_array<float> t [[texture(0)]]) { return t.read(uint2(in.t.xy), uint(in.t.z), uint(in.t.w)); }
fragment float4 rd3d(V in [[stage_in]], texture3d<float> t [[texture(0)]]) { return t.read(uint3(in.t.xyz), uint(in.t.w)); }
fragment float4 rdbuf(V in [[stage_in]], texture_buffer<float> t [[texture(0)]]) { return t.read(uint(in.t.x)); }
fragment float4 smp_bias(V in [[stage_in]], texture2d<float> t [[texture(0)]], sampler s [[sampler(0)]]) { return t.sample(s, in.t.xy, bias(in.t.z)); }
fragment float4 smp_lvl(V in [[stage_in]], texture2d<float> t [[texture(0)]], sampler s [[sampler(0)]]) { return t.sample(s, in.t.xy, level(in.t.z)); }
fragment float4 smp_grad(V in [[stage_in]], texture2d<float> t [[texture(0)]], sampler s [[sampler(0)]]) { return t.sample(s, in.t.xy, gradient2d(in.u.xy, in.u.zw)); }
fragment float4 smp_off(V in [[stage_in]], texture2d<float> t [[texture(0)]], sampler s [[sampler(0)]]) { return t.sample(s, in.t.xy, int2(1, -1)); }
fragment float4 smp_cmp(V in [[stage_in]], depth2d<float> t [[texture(0)]], sampler s [[sampler(0)]]) { return float4(t.sample_compare(s, in.t.xy, in.t.z)); }
fragment float4 smp_arr(V in [[stage_in]], texture2d_array<float> t [[texture(0)]], sampler s [[sampler(0)]]) { return t.sample(s, in.t.xy, uint(in.t.z)); }
fragment float4 smp_1d(V in [[stage_in]], texture1d<float> t [[texture(0)]], sampler s [[sampler(0)]]) { return t.sample(s, in.t.x); }
fragment float4 smp_3d(V in [[stage_in]], texture3d<float> t [[texture(0)]], sampler s [[sampler(0)]]) { return t.sample(s, in.t.xyz); }
fragment float4 smp_cube_lvl(V in [[stage_in]], texturecube<float> t [[texture(0)]], sampler s [[sampler(0)]]) { return t.sample(s, in.t.xyz, level(in.t.w)); }
```

- **What each capture settles:**
  - `smp_cmp` needs a sampler with a compare function set at pipeline level.
  - `rd2d_var` settles t5 rank 2 (the gpu-probe read).
  - `itr_npc2` is optional. The form is already capture-backed.
  - `rd2d_u`/`rd2d_i` settle the integer flag.
  - `rd2da`, `smp_arr`, `smp_off` and `smp_cmp` settle the undecoded immediates and the layer/offset/reference register placement.

## Not verified / unknown

- **Not run anywhere.** No new form has been run on hardware. The patch's unit test was not compiled or run, because the rules forbid executing fetched code. Its expected bytes were checked against a Python port of the patched function. That port also confirms that the perspective bytes are unchanged for every input the old code accepted.
- **Uncaptured combinations:** the no-perspective iterator at slots > 0, and the gpu-probe read `1a 79 DD 41 00 01 ac 09 CC 01 00 80`. Each of their fields is captured; the combinations are not.
- **The read's level format** is assumed f32 in coord+2. Orchard's A9 notes say an A9 read takes an integer level, so this is unknown on the A8 until `rd2d_var` is captured.
- **Mapping of builder values to operands.** Mapping the slot-36 builder's 12 pushed values to op4..op15 relies on their count and order (inferred). It is consistent with op5 and op6 and with the captured `a8 09`.
- **Unknown fields and values:** dim values for 1D and 3D, the array layer placement, the offset and compare operands, and op7, op8, op10 and op15.
- **Inferred meanings:** counter 1 (B0 bit 0) and sample-rate mode 1.
- **Not checked by the patch:** whether `plain_tex()`, the zink `sampler_deref` source and the read sampler's LOD clamp admit a variable level (t5 rank 2).
- **Not decoded:** `AGXCompilerCore-S2A8`'s choice of LOD kind for `read()`.

## Files

- `RESULT.md`: this file.
- `t1-iterator-forms.tsv`: iterator forms. 7 are reproduced exactly from captures, and 16 are derived.
- `t2-texel-read-forms.tsv`: texel read forms.
- `t3-sample-forms.tsv`: sample forms.
- `t4-agx1-tables.tsv`: where the tables are in the 19H422 `libLLVM.dylib`, and how to read them.
- `t5-mesa-changes.tsv`: the changes ranked for gpu-probe and then labwc, each with a test and its expected result.
- `0001-g5p-a8-encode-the-screen-linear-varying-iterator.patch`: against Orchard main at `a2aeba0`; `git apply --check` is clean.
  - It encodes the no-perspective iterator (verified against captures) and refuses odd destination halves.
  - It adds `tests/a8-iterator-encodings.c` and its meson entry.
  - Centroid, saturate, counter 1, narrow at other slots and addresses past 255 keep their refusals, marked `TODO verify`.
