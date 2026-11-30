# Module h96: sketches against h95

These are our own code, with no firmware content.

## Skip-kick probe (blob flag bit 5, one line in `f3_g2fr`)

This goes after the record words, before the command and ring writes. Bits 0–2 are in use, and request 63 proposed bits 3 and 4, so this takes bit 5.

```c
	if (f3_rd(F3_FLAGS) & 0x20)	/* request 65 (blob flag bit 5): the 3D start's skip word, firmware path 0x80009180 instead of the ISP kick */
		f3_g1_put(wk + 0x878, 1);
```

- **Builder:** `J81_FLAGS=0x20`.
- **What to read:** `g2p` (stamp), then `g2ctx` / `g2pc` (the parked word, if any), then `g2s` (the 3D finish record).
- **The finish op also takes `w + 0x878` as an operand.** That is our own microsequence word, so nothing else changes.

## One EVENT_STATUS read 1 ms after the kick (experiment 4, optional)

In `f3_g2fr`, between `f3_dc_kick(0x11)` and the existing `msleep(5)`:

```c
	msleep(1);
	f3.m2[5] = readl(core_regs + 0x130);	/* one read, never a loop (Orchard A8: polling EVENT_STATUS during a live job froze the SoC) */
	msleep(4);
```

Then drop the old `msleep(5)`, and keep `m2[5]` when the m2 block is cleared further down. That means moving the `memset(f3.m2, ...)` above the read, or saving the value in a local.
