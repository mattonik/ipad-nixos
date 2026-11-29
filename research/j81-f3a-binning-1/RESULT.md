# Research request 59 result: the temp-form vertex output reaches the TA; next, dump the pool and remove clip and depth edge cases

Offline only. Nothing touched the hardware, and no fetched code was run.

## Sources

- **The context:** `batchV-multi-p` (module h91: `g1mk`, `g1pb` ×6), and request 58's payloads and tables.
- **Orchard:** `s8003_fill_ta`, `pvr_arch_g5p_gfx.c` (request 43's context: the PPP clip, viewport and control words), and `g5p_usc.c` (`g5p_usc_vout`).
- **The request 36–51 kernel library** (A8 USC forms).

## Tags

- **capture**.
- **code**.
- **orchard**.
- **orchard-mesa**.
- **inferred**.

## Short answer

1. **The temp form of `vout` (`0x15`) is the one the TA takes.** Only V4 (`g5amt`, temp form) changed the PM pool (21 non-zero words); the three register-form shots with the same marker and ALU code changed nothing.

   **Inferred reading:** with the register form the TA received no or all-zero positions (w = 0 is rejected before anything is written). With the temp form it received real ones and wrote parameter data. **From now on every program uses the temp form** (Orchard's `g5p_usc_vout(…, temp = true, …)`).
2. **The 21 pool words are the TA's, not the vertex task's.** The vertex program stores only the three marker words, which went to the compute output page. The pool is the parameter buffer the PM hands out. **What they are is unknown until they're dumped** (vertex block? primitive block? clipper output?). Module step `g1pd` (t3) lists them as (offset, value) pairs.
3. **PM `+0x20`/`+0x24` are not a live counter.** They stayed 64/63 even when the pool was written. The PM keeps its free-stack position in registers (`0x210`/`0x220`) and writes our control block back only on a PM context store (inferred). **Don't use them as the binning observable.**
4. **The TA wrote data but linked no tile:** the TPC stays 0. The region headers are rewritten by the TA in every shot (`g1pb` diff = `0x100` against the pre-TA snapshot, empty TA included), so their count can't show binning either.

   **Most likely, the primitive was dropped after its vertices were written.** The candidates, ranked:
   - **(a) clipping:** `g5amt`'s triangle reaches 3.0 (64 pixels on a 32-pixel target) and needs the clipper or guard band;
   - **(b) z = 0 exactly on the near plane** with PPP_CTRL clip mode FRONT_REAR (Orchard: "1 clips at near/far");
   - **(c) an A8 TA value** (TE_PSG `0x22000` was tested only with the register form, never together with the working temp form);
   - **(d) a wrong position layout,** which the dump will show.
5. **The new binning observable, independent of `+0x20`:**
   - **TPC word for tile 0 non-zero.** It is zero in every shot so far. Read `F3_TPC` words 0–7 (`g1rd`).
   - **Tile 0's region header against the empty-TA values.** The empty TA writes the same 256 words every time, so dump words 0–7 after the control and after each triangle (`g1rd`); a difference means the tile got a control stream.
   - **The pool dump** (`g1pd`): any non-zero word, with its offset.
6. **TA-record differences still open after request 58:**
   - the per-cluster `0xe030` words (`W+0xa0`–`0xdf`; J81-specific, **unknown**);
   - and nothing else that could drop a primitive. Region count, cull (PPP_CTRL `0x6a0`: no cull), scissor (ISPCTL scenable 0), ISP_BGOBJ and tile size are Orchard's values.

   t1 (the TA scratch and context words) was neutral (V5 = V1).

## New payloads (temp form, marker first; `g5w-words.txt`)

| Payload | Triangle | z | What it isolates |
|---|---|---|---|
| `g5i` | inside the target: (−0.5, −0.5), (0.5, −0.5), (−0.5, 0.5) | 0.5 | no clipping, no near plane |
| `g5f` | full target (−1, −1), (3, −1), (−1, 3) | 0.5 | clipping only |
| `g5iz` | inside the target | 0 | the near plane only |
| `g5ipsg` | `g5i` | 0.5 | + A8 TE_PSG `0x22000` |
| `g5iall8` | `g5i` | 0.5 | + every A8 value |

## Batch W (six shots, h91 + `g1pd` + `g1rd`; kind `h`; STATE+0 = 1)

| # | Shot | Expected / meaning |
|---|---|---|
| W1 | `g5amt` again, with `g1pd` + `g1rd` | the 21 words' content and offsets: a baseline of what the TA wrote |
| W2 | `g5i` | TPC tile 0 ≠ 0 and the tile 0 header changed = binned; target green = rendered. Like W1 = not clipping or z |
| W3 | `g5f` | binned = z = 0 was the cause |
| W4 | `g5iz` | binned = clipping was the cause |
| W5 | `g5ipsg` | binned only here = TE_PSG matters once vertices are real |
| W6 | `g5iall8` | — |

**Order:** no TA hang so far in batches T and V. W1 first, because its dump explains every other shot.

## Not resolved

- What the 21 words are.
- The A8X's per-cluster `0xe030` TA words.
- Whether the PM writes back `+0x20` on the A8X.

## Next file, if needed

After W, if the dump shows a vertex block with no primitive: Orchard's `pvr_arch_g5p_gfx.c` around the "guard band" and clip state (already in request 43's context; no new file needed now).

## Files

- `g5w.py`.
- `a8set.py`.
- `payloads/`: `g5i`, `g5f`, `g5iz`, `g5ipsg`, `g5iall8` (`.gfx` and `.expect`), and `g5w-words.txt`.
- `t1-observables.tsv`.
- `t2-batch-w.tsv`.
- `t3-module-changes.md`.
- `SHA256SUMS`.
