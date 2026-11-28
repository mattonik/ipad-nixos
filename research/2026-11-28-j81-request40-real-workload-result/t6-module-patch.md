# Request 40 t6: module patch for N jobs per run, and the display step

The patch is against `source/j81-gpu.c` (h75). Offsets are the module's own: `F3_CHAN`, `F3_J2`, `F3_J2IMG`, `F3_USCPG`, `F3_OUTPG`, `F3_CL_CTL`, `F3_CL_BUF`.

## What `f3j1` does today, and what job k needs

`f3_j1` (j81-gpu.c about 2043–2163) does these, in order:

| What `f3_j1` does | What job k needs |
|---|---|
| copies the J2 block (stream, PDS, heap image, sentinel-filled output page) into `F3_STREAM`/`F3_PDSPG`/`F3_USCPG`/`F3_OUTPG` | **fresh**: copy job k's block the same way |
| memsets the channel page and builds it (`+0x000`–`+0x018`, `+0x150`, `+0x904`, the `+0x980` dependency block) | **keep**: no memset. It holds the firmware's watermark `+0x100` and the stamps `+0x940`/`+0x944` |
| writes the 39-word microsequence with seq = 1 | **fresh**: seq = k in words 12, 17, 26, 34 and 36. Words 6 and 7 stay 0, as Orchard's A9 path keeps them (request 39 t1) |
| writes record W: `+0x0`, `+0x8`, `+0xc`, the payload fields `+0x18`/`+0x60`/`+0x68`/`+0x70`/`+0x1e0`/`+0x1e4`/`+0x20c`–`+0x244`, the stamp addresses `+0x258`/`+0x25c`, seq at `+0x260`/`+0x270` | **fresh**: the same, with seq = k |
| sets `ring[0]` = W fwaddr and host watermark `+0x140` = 1 | **fresh**: `ring[(k − 1) % 16]` = W fwaddr, `+0x140` = k % 16 |
| writes the CL entry `{2, channel fwaddr, 1, 0, 0}` at the producer, producer + 1, `f3_dc_kick(0x12)` | **fresh**: end = k % 16 |

## New and changed steps

| Step | What it does | Size |
|---|---|---|
| `f3jn` | job k ≥ 2, k = `f3.seq` + 1. Refuses unless consumer == producer and stamp `+0x944` == k − 1, i.e. the previous job is done. Runs the ring drain (`f3drn`). Copies payload k (below). Rewrites the microsequence seq words, W (as `f3_j1` minus the memset), the ring slot and the watermark, then queues the CL entry and kicks. Sets `f3.seq = k`. | about 60 lines; most of it a helper shared with `f3_j1` |
| `f3j1p` | the completion test becomes `c == f3.cl_prod && st1 == f3.seq` (today `st1` nonzero) | 1 line |
| `f3j2r` / `f3j2q` | unchanged: read back each job's output after that job, before the next `f3jn`; reset `f3.j2q` per job (`f3j2r` already does) | 0 |
| status | mJ1 already shows consumer, producer and stamps; add `f3.seq` to `mJ1` field 7 (today `0x12b0`), or print it separately | 1 line |

## Payloads for jobs 2..N

- **Blob layout.** Today the blob has the J2 block at `F3_HDR + 0x800` and the image at `F3_J2IMG`. Add per job k ≥ 2 one header page plus one image page at `F3_BLOB + (k − 2) × 0x2000`, after the existing pages. The builder (`j81_f3a_build.py`) grows the blob by `0x2000` per job. The header word `+60` holds N.
- **Same pages, same VAs.** Every job uses the same stream, PDS, heap and output pages: `0x200000`, `0x201000`, `0x3_00000000`, `0x203000`.
- **Instruction cache.** The A10 notes say different kernels alternating at one USC address passed on compute. Whether the A8X's USC instruction cache needs anything between jobs is unknown. The first multi-job run should repeat one kernel on new data (`saxpy256` twice) before mixing kernels.
- **Order of steps.** `f3j1`, `f3j1p` × 4, `f3j2r`, `f3j2q` × n, then per further job: `f3jn`, `f3j1p` × 4, `f3j2r`, `f3j2q` × n.
- **Expected after job k.** consumer = producer = k, stamps = k, `+0x100` = `+0x140` = k % 16.

## More input pages (saxpy1024)

Map 2 further 4 KiB data pages from the blob at GPU VA `0x204000`/`0x205000`, in `PT0B` like the output page, read-only to the kernel. The library then takes `x`/`y` VAs there. This is about 15 lines.

## Display step (task 5, optional, last)

The J81 device tree (Orchard's `t7001-air2.dtsi:22-35`) has `chosen/framebuffer0`:
- compatible `apple,simple-framebuffer`;
- `reg` and the format filled by the loader;
- power domains `disp0` and `dp`, which the same file marks always-on and manual-pm (lines 495–504).

Our module already writes into that framebuffer for its breadcrumbs (`fb_breadcrumb.h`, `fb_crumb_dev.base`/`.stride`/`.height`).

So the shortest path is a module step, **`f3draw`**:
- it runs after the last `f3j2q`, in a step of its own (run 6: framebuffer writes in the same call as a Fender state request hung);
- it reads the 1024 output words and writes a 32 × 32 tile scaled 8× (256 × 256 pixels) at a fixed screen position into `fb_crumb_dev`;
- the colour is v = 32 → black, else a ramp, e.g. `0xff000000 | (v × 8) << 8 | (v × 4)`.

There's no display driver and no KMS. Do not touch:
- the display controller's registers;
- the display DART;
- the `disp0`/`dp` power domains (always-on, manual-pm);
- the framebuffer's geometry.

Write only pixel memory inside the reported stride × height.

Whether the observer kernel's own `simplefb` driver binds `framebuffer0` on our boots is unknown. If `/dev/fb0` exists, a user-space copy from the readback works too, with no module change.
