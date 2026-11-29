# Module h92: sketches against h91

These are our own code and read only. Labels continue h91's numbering (m2sel 73, 74).

## g1pd: the PM pool's non-zero words (about 20 lines)

Each call returns up to four (offset, value) pairs of non-zero words in the first 64 KiB of `F3_PMPOOL`, continuing from where the last call stopped. Eight calls cover 32 words. `g1pm` resets the cursor.

```c
/* g1pd (read only, request 59): m2 = {off, val} x 4 of the pool's next non-zero words. m2sel 73 */
static int f3_g1pd(void)
{
	static u32 at;
	u32 k = 0, v;

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	memset(f3.m2, 0, sizeof(f3.m2));
	for (; at < 0x10000 && k < 4; at += 4)
		if ((v = f3_rd(F3_PMPOOL + at)) != 0) {
			f3.m2[2 * k] = at;
			f3.m2[2 * k + 1] = v;
			k++;
		}
	f3.m2sel = 73;
	return 0;
}
```

## g1rd: tile 0's region header and TPC words (about 10 lines)

m2 = `F3_RGN` words 0–3 and `F3_TPC` words 0–3, after `g1p`. A second call returns words 4–7 of each.

**Reading:** compare the region-header words with the control shot's (empty TA). A non-zero TPC word means the tile was linked.
