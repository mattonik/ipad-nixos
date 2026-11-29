# Module h84: sketches against h83

These are our own code, with no firmware content. The labels follow `mK` + ('A' + m2sel − 11): 64 = `mKv`, 65 = `mKw`.

## g2ev: the firmware's pending-event word (read only, about 30 lines)

**What the firmware keeps:** in its engine block (`[A1GbP+100]`), the event mask `0x83ec` at `+0x2b8`, the pending events at `+0x2bc`, and the debug word's copy at `+0x170`. The runner contexts are in the heap (`g2pc`: `0x177c8`), so the engine block is probably there too.

**How the scan finds it:** look for the mask, and accept a hit only if the debug copy equals STATE+0. Our builder writes STATE+0 into the heap at `0x24000`, so read it there.

```c
/* g2ev (read only, request 53): m2 = hits, engine block offset, [+0x2b8] mask, [+0x2bc] pending, [+0x2c0], [+0x170] debug copy, STATE+0, 0. Label mKv (m2sel 64). */
static int f3_g2ev(void)
{
	u32 off, n = 0, blk = ~0u, dbg = f3_rd(0x24000);

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	for (off = 0x2b8; off + 8 <= f3.heap_used; off += 4)
		if (f3_rd(off) == 0x000083ecu && f3_rd(off - 0x2b8 + 0x170) == dbg) {
			if (!n++)
				blk = off - 0x2b8;
		}
	memset(f3.m2, 0, sizeof(f3.m2));
	f3.m2[0] = n;
	f3.m2[1] = blk;
	if (n) {
		f3.m2[2] = f3_rd(blk + 0x2b8);
		f3.m2[3] = f3_rd(blk + 0x2bc);
		f3.m2[4] = f3_rd(blk + 0x2c0);
		f3.m2[5] = f3_rd(blk + 0x170);
	}
	f3.m2[6] = dbg;
	f3.m2sel = 64;
	return 0;
}
```

**Run it at the stuck point:** after `g2pc` scan 2, and again after `g2kick`.

**Reading the result:**
- `m2[3] & 8`: the end-of-render event came and wasn't consumed.
- `m2[3] & 8 == 0`: it never came, or it was consumed into a different word (the kick then tells).
- `n == 0`: the engine block isn't in the heap; that case is unknown.

## g2kick: a second 3D doorbell (about 8 lines)

```c
/* g2kick (request 53): MTS 0x11 again, no new work entry (Orchard s8003_publish: a doorbell for an entry the firmware took adds no work). m2 = 3D stamp +0x1844 before, after 50 ms, 3D lane consumer, producer. Label mKw (m2sel 65). */
static int f3_g2kick(void)
{
	u32 ch = F3_TDCH, ctl = f3_rd(F3_ROOT + 0x08) & 0xffffff;

	if (state != ST_IDENTIFIED || !f3.loaded || !f3.gfx)
		return -EBUSY;
	if ((readl(gpc_regs + GPC_STATE) & 0x1f) != 0x01)
		return fail(-EBUSY, "g2kick-not-state-1");
	memset(f3.m2, 0, sizeof(f3.m2));
	f3.m2[0] = f3_rd(ch + 0x1844);
	f3_dc_kick(0x11);
	msleep(50);
	f3_drain();
	f3.m2[1] = f3_rd(ch + 0x1844);
	f3.m2[2] = f3_rd(ctl);
	f3.m2[3] = f3_rd(ctl + 0x10);
	f3.m2sel = 65;
	return 0;
}
```

PASS: `m2[1]` = 1 (the 3D job finished on the second doorbell). Then check the target.

## g2s: 99 words

Change the call limit from 8 to 12 (`if (call > 12) call = 0;`). That covers records 0–8 (11 words each) after the first 6 words. Run it 13 times.

## c3b (in `f3_job`)

```c
	f3_put64(F3_CHAN + 0x400 + 0x214, stream_va + stream_len - 4);	/* c3b (request 52/53): the stream's terminate word */
	f3_put64(F3_CHAN + 0x400 + 0x23c, stream_va + stream_len - 4);
```

Keep c3a.
