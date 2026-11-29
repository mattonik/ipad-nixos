# Research request 58 result: probe whether the vertex task runs, an ALU-only vertex program, and the TA-record gap

Offline only. Nothing touched the hardware, and no fetched code was run.

## Sources

- **The context:** `batchT-multi-o`, module h90 `j81-gpu.c` (`g1ta`, `g1p`, `g2fr`, the page tables) and request 57's `g5.gfx`.
- **Our 19H394 TA register loader** (fwdis, core memory `0x80007568`; private decode).
- **Orchard Linux `9d08503bd9`:** `s8003_fill_ta`.
- **Orchard Mesa `7df85604e5`:** `pvr_arch_g5p.c` `g5p_geom_stream()` (the TA scratch and context words), `g5p/g5p_usc.c`, and `csbgen/rogue/cr.xml`.
- **The request 36–51 kernel library** (A8 USC forms, J81-tested in compute).

## Tags

- **code**.
- **fwdis**.
- **orchard**.
- **orchard-mesa**.
- **capture**.
- **inferred**.

## Short answer

1. **Batch T shows the TA allocated nothing.** The PM control word `+0x20` (free pages) is 64 after the TA in every shot (`mKn` m2[7] = `0x40`, and `mKl` set it to 64). The TPC stays all zero, and the region-header count is the empty-TA count. **No primitive reached tiling.** The TA did read our stream (RGX `0x408` = `0x231000`) and its program (`0x470`); whether a vertex task ran is the open question.
2. **The marker (`g5m`, `g5am`) can't go to the render target:** `g2fr` refills all four target pages with the sentinel after the TA, before anything reads them. It goes to the **compute output page, VA `0x203000`, words 1008–1010** instead. That page is mapped in the same VM (PT0B) during the TA, the shot's compute job fills it before the TA, and spin256prog uses only words 0–511.

   The marker code, all A8 forms our compute kernels run on J81:
   - `r1 = r0 << 2`, `r2 = 0x203FC0 + r1`, `r3 = 0`;
   - `r4 = 0x600D7E50 + r0`;
   - store r4 → [r2:r3] (`2510 0508 8104 4020`).

   **Words 1008–1010 = `0x600D7E50`, `…51`, `…52` mean three vertex tasks ran with indices 0, 1, 2.**
   - **May a vertex task store?** On Rogue the USC store path doesn't depend on the data master (Mesa vertex shaders write storage buffers). Compute stores on J81 need no fence. An A8 restriction for vertex tasks is **unknown**; a missing marker therefore means "no vertex task ran, or vertex stores are dropped". Shot B3 (ALU, no marker) separates these by binning.
   - **Needs one read-only module step,** `g1mk`, reading those 8 words after `g1p` (t3).
3. **The ALU-only vertex program (`g5a`)** needs no fetch, no vertex data and no memory:
   - `r2 = (i & 1) · 0x80C00000`, `r3 = (i >> 1) · 0x80C00000` (imul mod 2³²);
   - x = `0xBF800000` + r2, y = `0xBF800000` + r3, which gives (−1, −1), (3, −1), (−1, 3);
   - z = 0, w = 1.0; then vout.

   194 bytes (`g5var-words.txt`). **The kick provides only the vertex index in r0** (DOUTW of t0, as `g5`). Apple's `fc00000a` question drops out.
4. **Where a binned primitive must show, in readable RAM:**

   | Place | Change when a primitive is binned | How to read it |
   |---|---|---|
   | **PM control `+0x20`/`+0x24`** (`F3_PMSET`, free pages / top index) | **drops** as the PM hands out pages | `g1p` m2[7] already reports `+0x20` (64 now). **Cheapest proof.** |
   | **PM pool** (`F3_PMPOOL`, zeroed by `g1pm`) | parameter-buffer data (control stream, primitive blocks) | new read-only `g1pb`: count non-zero words of the first 64 KiB |
   | **TPC** (`F3_TPC`, VA `0x230000`) | the tile's tail pointer becomes non-zero | `g1p` m2[6] (0 now) |
   | **Region headers** (`F3_RGN`, VA `0x210000`) | the tile's header points at its control stream | value diff, not the count |

   **The "rgn nz = 0x100" words are not the module's:** it never writes or clears `F3_RGN`. They are the TA's own empty-tile headers, or whatever the DMA region held (unknown). Take a snapshot before `g1ta` (`g1rs`, t3) to tell the two apart.
5. **The TA-record gap** (`g1ta` against Orchard's `s8003_fill_ta` plus `g5p_geom_stream`), mapped through **J81's TA loader:**

   | W | J81 register | Orchard | Ours |
   |---|---|---|---|
   | `+0x48` | `0x428` (VDM_CONTEXT_STATE_BASE, by Rogue order) | scratch + `0x6240` | 0 |
   | `+0x50` | `0xcc0` (TA context state base, inferred) | scratch + `0x6040` | 0 |
   | `+0x58`–`0x6c` | `0x438`, `0x440`, `0x448` (VDM_CONTEXT_STORE_TASK0–2) | `{0x24001002, 0x00030005, HALT code, 0, 0x00004820, HALT data}` | 0 |
   | `+0x70`–`0x84` | `0x450`, `0x458`, `0x460` (RESUME_TASK0–2; `0x460` also `0xcb0`) | `{0x21001002, 0x00030021, HALT code, 0, 0x00004820, HALT data}` | 0 |
   | `+0x88` | `0x470`, also `0x418` and `0x420` | the TA kick | `0x1140` (same) |
   | `+0x90` | not loaded on J81 | scratch base | 0 (irrelevant) |
   | `+0xa0`–`0xdf` | per-cluster `0xe030` ×8 (J81's layout) | A9: resume and TA-context words | 0 (the A9 words don't transfer; **unknown** what J81 wants) |
   | `+0x468`–`0x488` | read by later ops (not the start loader) | scratch + `0x20`, `0x24`, `0x28`, `0x2c`, `0x6240` | 0 |

   **Everything else matches:** the wclamp pair, `0x3a4` = `0x88`, `0x3a8` = 2, PPP_SCREEN/TE_SCREEN/TE_MTILE1/2/stride (equal to Orchard's `ta_tiling` formulas), TE_PSG, `0x514`, `0x528`, region headers, TPC, `0x444`/`0x44c`, positions.

   **Stream termination is not the gap:** the VDM stream is one range in one mapped page ending in STREAM_TERMINATE, which is Orchard's own requirement (`pvr_g5p_vdm.h`: "one range ending in STREAM_TERMINATE"). Its VA window (`0x231000`) is read back in `0x408`.

   **Fix t1 (module, blob-gated, about 25 lines):** a zeroed 0x8000-byte TA scratch mapped in the VM (e.g. VA `0x390000`, 8 pages behind c2's `0x380000`), and Orchard's words above, with the device HALT from the G5 programs page (data `0x1480`, code `0x1490`; resume data or'd with 5 or 1 as Orchard does). **Rank: second.** An empty TA never needed these, and a real TA might use VDM context state even without preemption (**inferred**).

## Batch V (six shots, h90 + `g1mk` + `g1pb` (+ t1 for V5); kind `h`; STATE+0 = 1; compute job plain `spin256prog`)

| # | Shot | Change | Expected | Meaning |
|---|---|---|---|---|
| V1 | `g5am` | marker + ALU positions | words 1008–1010 = `600D7E50`–`52`; PM `+0x20` < 64; TPC non-zero; target green | marker present + PM unchanged = the vertex task ran but the TA dropped the triangle (go to t1). Marker absent = no vertex task (VDM/PDS side) |
| V2 | `g5m` | marker + g5's fetch | as V1 | V1 against V2 isolates the fetch |
| V3 | `g5a` | ALU, no marker | PM/TPC change | binning without a store in the program |
| V4 | `g5amt` | V1 with the vout temp form | as V1 | separates the vout flag |
| V5 | `g5am` + t1 | the TA scratch and context words | PM/TPC change | the TA needed its context state |
| V6 | `g2-clear32` | control (last; also re-establishes the baseline after any partial hang) | as before | — |

**Order:** every shot can hang the TA if a vertex program misbehaves. V1 first because it answers the most.

## Not resolved

- Whether A8X vertex tasks may store.
- The vout bank flag.
- J81's per-cluster `0xe030` words.
- Whether the TA needs VDM context state for a plain draw.

## Next file, if needed

None for this batch. After it, if the marker lands and nothing bins: Orchard's `pvr_arch_g5p.c` `g5p_job_init()` (the TA scratch contents it initialises, if any).

## Files

- `g5var.py`.
- `payloads/`: `g5m`, `g5a`, `g5am`, `g5amt` (`.gfx` and `.expect`), and `g5var-words.txt`.
- `t1-binning-evidence.tsv`.
- `t2-ta-record-diff.tsv`.
- `t3-module-changes.md`: `g1mk`, `g1pb`, `g1rs`, t1.
- `t4-batch-v.tsv`.
- `SHA256SUMS`.
