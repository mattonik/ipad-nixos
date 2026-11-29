# Module sketches for batch P (against h88)

These are our own code, with no firmware content. The labels follow `mK` + ('A' + m2sel − 11): 67 = `mKy`, 68 = `mKz`, 69 = `mK{`. Rename them if the console parser dislikes the last one.

## g2ctx: the 3D runner context, read only (about 20 lines)

`g2pc` reports the context base (heap `0x177c8` in every run so far). Dump `0x2e8` bytes, 8 words per call, 24 calls, and reset with `g2fr`. Run it at 5 ms (right after `g2pc` scan 1) and again at the stall.

```c
/* g2ctx (read only, request 55): 8 words of the 3D runner context per call; m2sel 67 */
static int f3_g2ctx(void)
{
	static u32 call;
	u32 base = 0x177c8, i;			/* or the base g2pc found in this run */

	if (state != ST_IDENTIFIED || !f3.loaded || base + 0x2e8 > f3.heap_used)
		return -EBUSY;
	if (call >= 24)
		call = 0;
	for (i = 0; i < 8; i++)
		f3.m2[i] = 8 * call + i < 0x2e8 / 4 ? f3_rd(base + 4 * (8 * call + i)) : 0;
	call++;
	f3.m2sel = 67;
	return 0;
}
```

## g2rgn: region-header and TPC diff, read only (about 30 lines)

1. **In `g2fr`, before the 3D kick:** copy the first 320 words of `F3_RGN` and 512 words of `F3_TPC` into a static buffer.
2. **At the stall:** count the words that differ and report the first three (offset, old, new).

```c
/* g2rgn (read only): m2 = rgn diffs, tpc diffs, then up to 3 x {offset, new} of the first diffs. m2sel 68 */
```

**Reading the result:** any change means the ISP or PM wrote while walking tiles. None means the 3D never reached the tiles, or it doesn't write them back (unknown).

## g2x4: the PM's TA-side and 3D-side context registers (read only, risk unknown; the last shot only)

```c
	static const u16 off4[8] = { 0x210, 0x218, 0x220, 0x230, 0x390, 0x398, 0x130, 0x130 };	/* m2sel 69 */
```

**Comparing the sides:** the TA side (`0x210`/`0x220`/`0x390`) was loaded by the TA job. The 3D side (`0x218`/`0x230`/`0x398`) should hold the same PM set's values if the 3D start loaded the PM context (Orchard n102). Zeros on the 3D side point at the 3D's PM load.

## Payloads

- **`g2q4.gfx` and `g2q4z.gfx`:** built by `g2q.py` from request 45's `g2-clear32.gfx`. Build their blobs as for g2-clear32: `J81_GFX=<.gfx>`, `J81_FWDEBUG=1`, `spin256prog`.
- **P3** uses request 54's `g2mb.gfx` with h87's `extras` blob bit.
