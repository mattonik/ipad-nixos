# Module h83 and builder changes (sketches against h82 `j81-gpu.c` and `j81_f3a_build.py`)

These are our own code; no firmware content. The labels follow the `mK` + ('A' + m2sel − 11) rule, so 62 = `mKt` and 63 = `mKu`.

## dbg: the debug-flag word (builder, 1 line)

The firmware copies STATE `+0` into its engine block `+0x170` at boot:
- bit 0: job records;
- bit 1: event records `0x103`.

Both go to the ring at ROOT `+0x30`/`+0x34`.

```python
p32(STATE, 0x0, int(os.environ.get("J81_FWDEBUG", "0"), 0))   # request 52: 1 = job records, 3 = + event records (ROOT +0x30 ring)
```

Boot 1 uses `J81_FWDEBUG=1`. `f3_drain()` already returns that ring (k = 1), so keep draining in every poll loop.

## g2s: the ROOT +0x30 ring, raw (read only, about 25 lines)

The ring has never been posted to (`mKh` ring 1 = 0/0), so its records start at the buffer's start. The record size is unknown, so dump raw words.

```c
/* g2s (read only): the job/event ring at ROOT +0x30 ctl / +0x34 buf (request 52): call 0 = producer, consumer, then buf words 0..5; calls 1..8 = buf words 6 + 8(i-1) .. ; label mKt (m2sel 62) */
static int f3_g2s(void)
{
	static u32 call;
	u32 ctl = f3_rd(F3_ROOT + 0x30), buf = f3_rd(F3_ROOT + 0x34), i, w;

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	if ((ctl & 0xff000000u) != 0xc0000000u || (buf & 0xff000000u) != 0xc0000000u)
		return fail(-EINVAL, "g2s-root");
	ctl &= 0xffffff;
	buf &= 0xffffff;
	if (ctl + 0x14 > f3.heap_used || buf + 0x400 > f3.heap_used)
		return fail(-EINVAL, "g2s-range");
	if (call > 8)
		call = 0;
	for (i = 0; i < 8; i++) {
		if (call == 0 && i < 2) {
			f3.m2[i] = f3_rd(ctl + (i ? 0 : 0x10));	/* producer, consumer */
			continue;
		}
		w = call == 0 ? i - 2 : 6 + 8 * (call - 1) + i;
		f3.m2[i] = f3_rd(buf + 4 * w);
	}
	call++;
	f3.m2sel = 62;
	return 0;
}
```

Run it 9 times after `g2p` (and once more after the compute job's `f3j1p`).

**How to read it:** the stride is the word distance between two repeats of the same word-0 value. Compute start is code 7 and finish code 8; the 3D's codes are new.

## g2pc: where the 3D microsequence stopped (read only, about 35 lines)

The runner keeps four contexts, 0x2e8 bytes apart, at a firmware global.
- **On an op-1 yield,** it saves the word pointer into `ctx + 0x68 + 0x28·[ctx+0x10]` and the awaited mask into `ctx + 0xc`.
- **The scan:** find heap words that point into our 3D microsequence (`F3_META(F3_TDCH) + 0xd00`, 84 words) or into the TA's (`F3_META(F3_TACH) + 0xa00`, 0xc0 bytes; the control).
- **False hits:** skip the channels' own pages, since the records hold `fw + 0xd00`/`fw + 0xa00` at W+0xc.

```c
/* g2pc (read only, request 52): m2 = 3D hits, first hit heap offset, value, word index, ctx base (or ~0), [ctx+0xc] awaited mask, [ctx+0x10] slot, TA hit word index (or ~0). Label mKu (m2sel 63). */
static int f3_g2pc(void)
{
	const u32 lo3 = F3_META(F3_TDCH) + 0xd00, hi3 = lo3 + 84 * 4;
	const u32 loT = F3_META(F3_TACH) + 0xa00, hiT = loT + 0xc0;
	u32 off, v, n = 0, first = ~0u, fv = 0, ta = ~0u, k, base = ~0u;

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	for (off = 0; off + 4 <= f3.heap_used; off += 4) {
		if ((off >= F3_TACH && off < F3_TACH + 0x3000) || (off >= F3_TDCH && off < F3_TDCH + 0x3000))
			continue;
		v = f3_rd(off);
		if (v >= lo3 && v < hi3) {
			if (!n++) {
				first = off;
				fv = v;
			}
		} else if (v >= loT && v < hiT && ta == ~0u) {
			ta = (v - loT) / 4;
		}
	}
	if (n)
		for (k = 0; k < 8; k++) {	/* find the context: [base + 0x10] == k */
			u32 b = first - 0x68 - 0x28 * k;

			if (first >= 0x68 + 0x28 * k && f3_rd(b + 0x10) == k) {
				base = b;
				break;
			}
		}
	memset(f3.m2, 0, sizeof(f3.m2));
	f3.m2[0] = n;
	f3.m2[1] = first;
	f3.m2[2] = fv;
	f3.m2[3] = n ? (fv - lo3) / 4 : ~0u;
	f3.m2[4] = base;
	f3.m2[5] = base != ~0u ? f3_rd(base + 0xc) : ~0u;
	f3.m2[6] = base != ~0u ? f3_rd(base + 0x10) : ~0u;
	f3.m2[7] = ta;
	f3.m2sel = 63;
	return 0;
}
```

The scan covers the used heap (`f3.heap_used` bytes), one RAM read per word. It reads no GPU register.

**Call it twice:**
1. right after `g2fr`'s 5 ms snapshot;
2. after `g2p`.

**Reading the result:**
- `m2[3]` is the word index in t2.
- `m2[5]` is the awaited mask: 2 means waiting for flag 2 at word 26.
- `m2[0]` = 0 means the contexts aren't host-visible.

## c3a and c3b: the compute record (2 + 2 lines, in `f3_job`)

```c
	writel(0, work + 0x224);				/* c3a (request 52): pds_store1 = 0 as Mesa (was w244) */
	writel(0, work + 0x234);				/* c3a: pds_resume1 = 0 */
	/* c3b (boot 2, only if c3a fails): */
	f3_put64(F3_CHAN + 0x400 + 0x214, stream_va + stream_len - 4);	/* terminate word */
	f3_put64(F3_CHAN + 0x400 + 0x23c, stream_va + stream_len - 4);
```

Keep W+0x244 = w244 (`0x00900004`): Apple's A8 terminate descriptor has the same value, and only the offset differs.

**For more than one compute job per boot:** set start args 5 and 6 (`u[6]`, `u[7]` in the 39-word list) to `seq - 1`, as Apple's A8 does. They equal 0 only for the first job.

## m2: the A8X selector (boot 2, if g2pc shows words 31–38 or 52–59)

In `f3_3dwait`, replace the four `0x8388204` words with `0x8238204`. That's 4 words; the rest stays as it is.
