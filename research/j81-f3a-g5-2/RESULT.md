# Research request 57 result: G5 is built, one full-target triangle, with no module change

Offline only. Nothing touched the hardware, and no fetched code was run.

## Sources

**Orchard Mesa `7df85604e5`:**
- `pvr_arch_g5p_gfx.c` (request 43's context): `g5p_cmd_draw()` steps 1–11, the static PPP blocks, the fetch program, the kick and launch programs, and the named constants.
- `pvr_arch_g5p_vertex.c`: the A8 index list.
- `pvr_arch_g5p.c`: the kick layout and the device HALT.
- `pvr_arch_g9p_gfx.c`: the A10 clear vertex program and its PDS kick.
- `g5p/g5p_usc.c` and `.h`: `g5p_usc_vout`, and "A8 vertex programs = A9's".
- `pds/pvr_rogue_pds_defs.h` and `pvr_pds.c`: DDMAD and DOUTW controls.
- `csbgen/rogue/*.xml`.

**Ours:**
- the request 36–51 kernel library (A8 USC and PDS forms, hardware-tested in compute);
- request 45's `g2-clear32.gfx`, `gfx45.py` and `csbpack.py`;
- module h89 `j81-gpu.c`.

**Log:** `batchQ-multi-n`.

## Tags

- **code**.
- **orchard-mesa**.
- **capture**.
- **inferred**.

## Short answer

1. **The A8 runs Orchard's G5P (A9) draw path with the `apple_g4p` feature,** not G9P (G9P is the A10). The A8-specific words are gated by `apple_g4p`: the index list without a split count (`0x6e000000` | topology), PPP_CTRL `0x6a0`, and STREAM_OUT1 `0x11`.
2. **G5 is built** (`payloads/g5.gfx`, `g5-words.txt`). It is request 45's g2-clear32 (same 32×32 target, TA and 3D records, red background) with **one triangle covering the whole target, drawn green**:
   - **The VDM stream** follows `g5p_cmd_draw()`:

     | Step | Words |
     |---|---|
     | 1 | VDM_STATE0 `44002f80` (vs_other, cam 95), STATE3 code `0x1420`, STATE4 4 outputs, STATE5 `0x1082` |
     | 2 | a PPP varying block (no varyings) |
     | 3 | VDM_STATE0 `48002f80`, STATE2 data `0x1400` |
     | 4 | a PPP fragment block, then a uniform-data block |
     | 5–10 | PPP blocks: output select (vtxsize 4, RHW); ISP (ISPCTL `03c40000`, ISPA `003e0f00`, ISPB `0e000000`, back ISPA `00100f00`, 0); region clip + viewport (16, 16, 16, 16, 0, 1); wclamp `1e3ce508` + PPP_CTRL `0x6a0`; dbsc 0/0; stream out (TA output, `0x11`, the HALT data) |
     | 11 | INDEX_LIST0 `6e000600`, 3, 0, 0 |
     | end | the old terminate block (moved to `+0x800`), STREAM_TERMINATE |

     **The VDM_STATE0 words, INDEX_LIST0, PPP_CTRL and STATE5 equal the A8/A9 constants** Orchard names and its A10 path writes.
   - **The vertex PDS kick is our J81-tested compute kick without its branch:**
     - data `{0x1500, 0x10, 0x80000000, 0}`;
     - code `f0024001` (DOUTW t0:t1 low → unified r0, control `0x80000000`), `fc000002` (DOUTU c0:1, end, cc), `d3000000`.

     It has the same shape as Orchard's hardware-tested A10 clear vertex kick. **The DDMAD was avoided on purpose:** in Apple's captured `e0180002 fc00000a`, the DOUTU operand names c0:1 under the operand layout our compute runs prove (multi-buffer DOUTD at bit 8), which collides with the DDMAD base, while Orchard's comment says c2:3. **Unresolved.**
   - **The vertex program loads its own position** (the A10 clear's method), 130 bytes:
     - `r1 = r0 << 3`, `r2 = 0x1C00 + r1`, `r3 = 3` (VA `0x3_00001C00`);
     - two U32 loads into r4 and r5, each followed by a wait;
     - `r6 = 0`, `r7 = 1.0`;
     - `vout` r4–r7 → slots 0–3, the last one ending the task.

     All ALU and load forms are our compute library's (J81-tested). The vout words are `g5p_usc_vout`'s.
   - **The vertex data:** (−1, −1), (3, −1), (−1, 3) as f32 at `+0xC00`.
   - **The fragment side reuses the background's own programs:** SHADERBASE = the clear kick, TEXUNICODEBASE = the clear DMA, UNIFORMDATABASE = a new green colour block, SIZEINFO1/2 = 1/1, VARYINGBASE = a new device HALT (16 zero bytes, HALT at `+0x10`).
   - **No module change:** `g1ta` copies the VDM page from the blob whole (`f3_load`), and everything lives in the VDM and programs pages, both already mapped.
3. **Inferred, and tested by variants:**
   - **the vout bank flag:** `g5` uses the register form (`0x11`, as request 45's reading of Mesa), `g5t` the temp form (`0x15`);
   - **that the PDS temps' t0 carries the vertex index for a VDM task:** Orchard's A9 fetch (Apple's `s1 = t0`) and its A10 kick;
   - **VDM_STATE5's unified size 4** covering r0–r7 (compute's unit is 4 dwords).
4. **Question 2, what a non-empty TA needs that the empty one avoided (A9 model, all present in h89):**
   - the PM free list and pool (`g1pm`: 2 blocks, 64 pages);
   - the PM aux tables at `0x1_01000000`;
   - the region headers and TPC (the TA writes them; `g2rgn` will now show it);
   - the default scissor and dbias entry 0 (our `W+0x60`/`0x68` = 0 reads the mapped zero page; Orchard: "draws index entry 0 only").

   **Untested:** the PM's use of the pool's physical page numbers (no TA has allocated before).
5. **Question 3, a pixel back-end power step:** nothing in `pvr_arch_g9p_gfx.c`, Orchard's G5P path or the notes in this context names an extra power or clock step before the first render. Our builder already sets Orchard's platform words (Fender boot, PIO, timeslice). **Unknown, low rank.**
6. **Batch Q's one new reading** (EVENT_STATUS 0 with the A8 pixel-output words) **confirms those words change the ISP's behaviour,** and for the worse. Keep the A9 pixel words in G5 (`g5all8` tests them once more).

## Batch T (six shots, module h89, kind `h` = g + `g2ctx` ×2 + `g2rgn`; STATE+0 = 1; plain `spin256prog` as the compute job)

| # | Shot | Change | Expected / meaning |
|---|---|---|---|
| T1 | `g2-clear32` | control | as before |
| T2 | `g5` | one triangle, vout register form | TA stamp 1 and region headers changed = the TA binned it. Target green (or red) = pixel tasks run. A TA hang = the vertex program or kick |
| T3 | `g5t` | vout temp form | as T2; separates the vout flag |
| T4 | `g5psg` | T2 + A8 TE_PSG | — |
| T5 | `g5all8` | T2 + every A8 value | — |
| T6 | `g5` + `g2x4` (kind `x`) | the PM read last | the 3D-side PM words after a real scene |

**Order:** the control first; the four triangle shots can hang the TA (a bad vertex program), and a hang loses only the shots after it.

**Reading T2:**

| Region headers | TA stamp | Target | Meaning |
|---|---|---|---|
| unchanged | 1 | — | the draw was culled or never fetched |
| changed | — | still sentinel | the ISP has a primitive and still launches no pixel task, the strongest evidence yet against the record and for an A8X-only field (capture an iOS record next) |
| — | — | green | the 3D path works |

## Not resolved

- Apple's `fc00000a` operand.
- The vout bank flag.
- How the PM maps pool pages.
- An A8X pixel-only power step.

## Next file, if needed

`src/imagination/pds/pdsc*` from OrchardLinux/mesa (the `pdsc_doutw_src1_pack` / `pdsc_ddmad_src3_pack` / `pdsc_instr_pack` with `PDSC_FEATURE_DOUT_EXT`). It would settle the `fc00000a` operand and let G5 use Apple's DDMAD fetch.

## Files

- `g5build.py`.
- `a8set.py`.
- `csbpack.py`.
- `payloads/`: `g5`, `g5t`, `g5psg`, `g5all8` (`.gfx` and `.expect`), and `g5-words.txt` (every word).
- `t1-g5-words.tsv`.
- `t2-batch-t.tsv`.
- `SHA256SUMS`.
