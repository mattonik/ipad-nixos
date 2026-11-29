# Module h87: sketches against h86

These are our own code, with no firmware content. All three changes are gated by the blob, so one boot can mix shots.

**Gating:** each change reads a flag the builder writes from a new payload or `.gfx` key into a spare blob header word. Pick one the builder leaves zero today, called `F3_BLOB + FLAGS` below.

| Bit | Change | Builder key |
|---|---|---|
| 0 | `useqpad` | payload key `useqpad 1` (env `J81_USEQPAD=1`) |
| 1 | the Mesa 3D extras | `.gfx` key `extras 1` |

## g2ev2: every `0x83ec` word, unchecked (read only, about 20 lines)

h86's `g2ev` accepted a hit only if `+0x170 − 0x2b8` held STATE+0. It found none. Report up to three raw hits instead, with the two following words.

```c
/* g2ev2 (read only, request 54): m2 = hit count, then up to 3 x {offset, [off+4]} (pending candidate), 0. Label mKx (m2sel 66). */
static int f3_g2ev2(void)
{
	u32 off, n = 0;

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	memset(f3.m2, 0, sizeof(f3.m2));
	for (off = 0; off + 8 <= f3.heap_used; off += 4)
		if (f3_rd(off) == 0x000083ecu) {
			if (n < 3) {
				f3.m2[1 + 2 * n] = off;
				f3.m2[2 + 2 * n] = f3_rd(off + 4);
			}
			n++;
		}
	f3.m2[0] = n;
	f3.m2sel = 66;
	return 0;
}
```

**Reading the result:** a hit whose next word has bit 3 set at the stall means the end-of-render event was latched. A hit inside our own blob data (the FWBUF image, a constant) is a false hit: compare against the offset ranges the blob writes.

## useqpad: compute firmware-path padding (blob bit 0, about 10 lines in `f3_job`)

**What it does:** insert N = 5 copies of the start timestamp op `{0x80000018, w + 0x278, w + 0x280, w + 0x280, seq}` after the existing one, before `0x101`.

**Sizes:** the microsequence grows from 39 to 64 words, which reaches `0x900` (the TQ) exactly. Keep N ≤ 5, and set W+0x1e4 = words × 4.

```c
	if (f3_rd(F3_BLOB + FLAGS) & 1) {			/* useqpad (request 54) */
		static const u32 pad = 5;
		/* u[] built as before into a 64-word buffer: copy u[0..17], then pad x the 5 words u[13..17], then u[18..38] */
	}
	writel(nwords * 4, work + 0x1e4);
```

**PASS (for the model):** `spin256prog` reaches more rounds than B2 (about 13), and the job ring's start→finish grows by about 5 × (one op's ticks).

## Mesa 3D extras (blob bit 1, 5 lines in `g2fr`)

```c
	if (f3_rd(F3_BLOB + FLAGS) & 2) {			/* request 51/54: Mesa's G5P frag extras */
		f3_g1_put(wk + 0x600, 0x01800000);
		f3_g1_put(wk + 0x604, 0x00800000);		/* g5p_mrt_restore1(1) */
		f3_g1_put(wk + 0x694, f3_rd(wk + 0x680));	/* eot_resume = eot */
		f3_g1_put(wk + 0x698, f3_rd(wk + 0x684));
		f3_g1_put(wk + 0x69c, f3_rd(wk + 0x688));
	}
```

The record offsets are the A9's (request 51). The A8 record has them at `+0x608`/`+0x684` (Orchard `t7000_fill_3d`), so if this does nothing, try the A8 offsets as a second variant.

## Batch runner note

- **Batch A** needs the four new `.gfx` files from this result. Build their blobs as for `g3a`: `J81_GFX=<.gfx>` with `J81_FWDEBUG=1` and `spin256prog`.
- **A6** needs `J81_FWDEBUG=3`.
- **Batch B** needs plain compute blobs with `J81_FWDEBUG` 0, 1 or 3, plus one `useqpad` blob.
