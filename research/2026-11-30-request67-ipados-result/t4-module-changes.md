# Module h98: the uncached META window as a blob flag (sketch against h97)

These are our own code, with no firmware content. The flag is bit 6 of the blob flags, so 0x40, set with `J81_FLAGS`. Bits 0–2 are in use, request 63 proposed 3 and 4, and request 65 proposed 5.

```c
#define F3_META(off)	(0xc0000000u | (u32)(off))	/* cached window (region 0xc0000000), as now */
#define F3_METAU(off)	(0x40000000u | (u32)(off))	/* uncached window: META segment 2 (base 0x40000000, limit 0x1ffff000) over the
							 * same buffer at GPU VA 0xe1c0000000; the kext's translator with region 0x40000000,
							 * Apple's form for root objects (request 67) */
static u32 f3_root(u32 off)
{
	return (f3_rd(F3_FLAGS) & 0x40) ? F3_METAU(off) : F3_META(off);
}
```

Use `f3_root()` in place of `F3_META()` at these sites, and nowhere else.

| Function | Change |
|---|---|
| `f3_g1ta` | `fw = f3_root(ch)`, `pm = f3_root(F3_PMSET)`. The TA ring entry, the pointer-ring pair, the record and stamp addresses and the microsequence arguments all derive from these two. |
| `f3_g2fr` | `fw = f3_root(ch)`, `tafw = f3_root(F3_TACH)` (the CMD_WAIT stamp address), `pm = f3_root(F3_PMSET)`. |
| the J2 compute shot (`fw = 0xc0000000u \| F3_CHAN`) | `fw = f3_root(F3_CHAN)`. Leave `g = 0xc002a000u + 0x720` (the global channel object) unchanged; it is not a channel page. |
| `f3_g1pm` | No change: the PM list pointers (control `+0x10`, `+0x40`, record `+0xb8`) stay cached, as in Orchard's split (list in shared memory, cached). |
| `g2pc` / `g2ctx` and the `lo3`/`hi3`, `loT`/`hiT` ranges | Accept both windows. The firmware hands our pointers back in its context words, for example the parked microsequence pointer at word 26, which would read `0x40144d68`. Compare `(v & 0x3fffffff) \| 0xc0000000` against the old ranges. |

**Order:**
1. **A compute shot alone** (experiment 1a). It shows whether segment 2 really covers our heap. A META fault stops the firmware: reboot and drop the flag.
2. **Then g2-clear32 and g5i** with the flag.

**Not changed:**
- the ROOT block's ring addresses, which the builder lays out (`FW = 0xC0000000` in `j81_f3a_build.py`);
- the event and log rings.

The kext puts its lane rings at `0xe1c025xxxx`. Their window in the firmware's view is unknown.
