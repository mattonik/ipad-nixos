# Module h91: sketches against h90

These are our own code, with no firmware content. Labels continue h90's numbering: 71 and up. Rename them if the console parser dislikes the characters past `|`.

## g1mk: the vertex marker words (read only, about 10 lines)

Run it right after `g1p`, before any compute job of the same shot runs again.

```c
/* g1mk (read only, request 58): compute output page words 1008..1015 (the vertex markers 0x600D7E50 + index). m2sel 71 */
static int f3_g1mk(void)
{
	u32 i;

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	for (i = 0; i < 8; i++)
		f3.m2[i] = f3_rd(F3_OUTPG + 4 * (1008 + i));
	f3.m2sel = 71;
	return 0;
}
```

**Reading:** `600D7E50 600D7E51 600D7E52` then the sentinel means three vertex tasks ran. The sentinel alone means none.

## g1pb: PM evidence of binning (read only, about 15 lines)

```c
/* g1pb (read only): m2 = PM control +0x20, +0x24, +0x10, non-zero words in the first 64 KiB of the PM pool,
 * non-zero TPC words, region-header words that differ from the g1rs snapshot, 0, 0. m2sel 72 */
```

**PASS** (the TA binned): `+0x20` < 64, or pool words non-zero, or TPC non-zero.

## g1rs: region-header and TPC snapshot before the TA (about 10 lines)

Copy the first 320 `F3_RGN` words and the first 512 `F3_TPC` words into a static buffer at the start of `g1ta` (or in a step before it). `g1pb` diffs against it.

**This also answers whether the 256 non-zero region-header words are the TA's own:** a snapshot of 0 before the TA and 256 after means the TA wrote them.

## t1: TA scratch and VDM context words (blob-gated, about 25 lines in `g1ta`)

```c
	if (f3_rd(F3_BLOB + FLAGS) & 4) {				/* t1 (request 58): Orchard's g5p_geom_stream words */
		const u64 scr = 0x390000;				/* 0x8000 zeroed bytes, mapped like c2's 0x380000 (PT0B) */
		const u32 halt = 0x1490, hdata = 0x1480;		/* the device HALT in the G5 programs page */
		static const u32 st0[6] = { 0x24001002, 0x00030005, 0, 0, 0x00004820, 0 };
		static const u32 st1[6] = { 0x21001002, 0x00030021, 0, 0, 0x00004820, 0 };
		u32 k;

		f3_put64(ch + 0x400 + 0x48, scr + 0x6240);		/* -> RGX 0x428 */
		f3_put64(ch + 0x400 + 0x50, scr + 0x6040);		/* -> RGX 0xcc0 */
		for (k = 0; k < 6; k++) {
			f3_g1_put(ch + 0x400 + 0x58 + 4 * k, k == 2 ? halt : k == 5 ? hdata : st0[k]);
			f3_g1_put(ch + 0x400 + 0x70 + 4 * k, k == 2 ? halt : k == 5 ? hdata : st1[k]);
		}
		for (k = 0; k < 4; k++)
			f3_put64(ch + 0x400 + 0x468 + 8 * k, scr + 0x20 + 4 * k);
		f3_put64(ch + 0x400 + 0x488, scr + 0x6240);
	}
```

**Also:**
- Map 8 pages at VA `0x390000`, as c2 maps `0x380000`, and zero them before every TA.
- Builder: `J81_TACTX=1` sets blob flag bit 2.
- The HALT program must exist in the payload's programs page. The `g5*` payloads have it at `+0x480`/`+0x490`.
