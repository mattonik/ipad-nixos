# Module h94: sketches against h93

These are our own code, with no firmware content. The label continues h93's numbering. Rename it if the console parser dislikes the character.

## g1pf: the first primitive block (read only, about 15 lines)

Run it after `g1ta`, before `g2fr`. Each call returns 8 pool words from `0x1f000`; 8 calls cover 0x100 bytes, then it wraps. `g1pd` stops at 64 non-zero pairs, which cut the block off at `0x1f024`.

```c
/* g1pf (read only, request 61): PM pool words 0x1f000 + 32 * n .. + 28, 8 per call, wraps after 8 calls. m2sel 77, label mPF */
static u32 g1pf_at;

static int f3_g1pf(void)
{
	u32 i;

	if (state != ST_IDENTIFIED || !f3.loaded || !f3.gfx)
		return -EBUSY;
	for (i = 0; i < 8; i++)
		f3.m2[i] = f3_rd(F3_PMPOOL + 0x1f000 + 32 * g1pf_at + 4 * i);
	g1pf_at = (g1pf_at + 1) & 7;
	f3.m2sel = 77;
	return 0;
}
```

- **Parser:** the dispatch is one more `sysfs_streq(buf, "g1pf")` line.
- **Reset:** `f3rearm` resets `g1pf_at` along with the other counters.

## g1ax after the 3D

No code change. The batch calls `g1ax` three times after `g2p` (Z1, Z4) as well as after the TA. The step only reads RAM.

## Payloads

`g5isd` and `g2sd` change only `td_block64_at_W+0x58` entries 1 and 2 (W+0x60, W+0x68): they are set to VA `0x231C00` and `0x231C40`. Both addresses fall in the unused, zero tail of the VDM page, which is mapped in the job's VM for the TA. `g5sd.py` checks that the input words were 0 and the tail is zero.
