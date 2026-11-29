# Module h94: sketches against h93

These are our own code, with no firmware content. There are two blob flag bits, one header word and one read-only step.

## Builder (`j81_f3a_build.py`, one line)

```python
struct.pack_into("<I", img, HDR + 0x3f8, int(os.environ.get("J81_WAITMASK", "0"), 0))   # h94: useqwait mask (0 = 0x400)
```

**Blob flags** (`J81_FLAGS`):
- bit 3 = `useqwait`;
- bit 4 = `g3clk`.

Check that header `+0x3f8` is free in h93's header page (**unknown**). If it isn't, use any free header word.

## useqwait: wait for the USC to go idle before the finish (f3_job, about 15 lines)

The step goes right after the existing padding block that builds `useq[]` and `nw`.

```c
	if (f3_rd(F3_FLAGS) & 8) {	/* useqwait (request 63): op 0xa on RGX CLK_STATUS 0x0008 before the end timestamp and the finish */
		u32 at = 22 + 5 * pad;			/* first word after {0x101, 0x004a000a, 1, 1} */
		u32 mask = f3_rd(F3_FLAGS + 8);

		if (!mask)
			mask = 0x400;			/* USC_RUNNING */
		memmove(&useq[at + 3], &useq[at], 4 * (nw - at));
		useq[at] = 0x0008u << 12 | 0xa;		/* poll: (RGX[0x0008] & mask) == value */
		useq[at + 1] = mask;
		useq[at + 2] = 0;
		nw += 3;
		useq[nw - 2] = (u32)-(4 * (27 + 5 * pad + 3));	/* the finish's back-offset to the start op */
	}
```

**Also:**
- Change the relocation test from `if (pad > 5)` to `if (nw > 64)`. The channel window at `+0x800` holds 64 words, so the 39-word sequence plus 3 words fits, but pad 5 plus 3 words doesn't.
- `W+0x1e4 = nw * 4` already follows `nw`.

**The finish's last operand** is the byte distance back to the start op, which the firmware uses on its resume path. It must count the 3 inserted words, or a future NEED_RESUME would jump into the middle of the sequence.

## g3clk: CLK_STATUS samples during the job (read-only, about 25 lines)

Put it in f3_job right after `f3_dc_kick(0x12)`, gated on blob flag bit 4.

```c
	if (f3_rd(F3_FLAGS) & 16) {	/* g3clk (request 63): which CLK_STATUS bits mark resident compute work */
		u32 s, orv = 0, n10 = 0, l10 = 0, n23 = 0, l23 = 0, t0, t1, first = 0;

		t0 = readl(core_regs + 0x0160);			/* RGX TIMER lo, the job ring's tick (inferred) */
		for (i = 0; i < 1024; i++) {
			s = readl(core_regs + 0x0008);
			if (!i)
				first = s;
			orv |= s;
			if (s & 0x400) { n10++; l10 = i; }
			if (s & 0x800000) { n23++; l23 = i; }
			udelay(2);
		}
		t1 = readl(core_regs + 0x0160);
		f3.clk[0] = orv; f3.clk[1] = n10; f3.clk[2] = l10; f3.clk[3] = n23;
		f3.clk[4] = l23; f3.clk[5] = t0; f3.clk[6] = t1; f3.clk[7] = first;
	}
```

**Reporting:** a read-only step `g3clkr` copies `f3.clk[0..7]` into `m2`, using the next free m2sel or label.

**Reading the samples:**
- **(t1 − t0) / 1024** = ticks per sample.
- **l10** × ticks per sample = when the USC went idle, relative to the kick.
- Compare it with the job ring's start→finish ticks.

**Risk:** CLK_STATUS (`0x0008`) and TIMER (`0x0160`) are both already in `peek_list` and were read on J81. The loop busy-waits for about 2.5 ms in the step.

## Runner (`j81_multishot_run.sh` or a new `j81_batch_z.sh`)

The six shots are in t4, in one boot.

**Gate before Z3:** if Z2's `g3clkr` m2[1] is 0, stop. Bit 10 never set means the W1 mask has no meaning on this GPU, and Z3 would spin forever.

If Z2 shows bit 10 set past the cut-off and clearing before the samples end, keep mask `0x400`. **Never** include a bit that is still set in Z2's last sample.

## Not upstreamable as-is

`useqwait` blocks the firmware thread while it spins, so other data masters wait too. For a driver, the stream-level tail is the target (RESULT rank 1, production). `useqwait` is the bring-up fix, and the way to prove the mechanism.
