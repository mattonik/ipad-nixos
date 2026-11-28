# Request 45 t6: the module patch, updated with request 45's words and sizes

This replaces request 43 t6 where they differ. The base is `source/j81-gpu.c` (h76). Every new write is to host memory, except the two doorbells (Fender `+0x14` = 7, then MTS `0xb00` = `0x10` or `0x11`).

## Pages

| Page | Region offset | GPU VA | Size | Flags |
|---|---|---|---|---|
| TA channel | `0x140000` | heap `+0x140000` (fwaddr `0xc0140000`) | 3 × 4 KiB | heap |
| 3D channel | `0x144000` | heap `+0x144000` | 3 × 4 KiB | heap |
| PM set (A9 model, decoded) | `0x148000` | heap `+0x148000`: control `+0`, list `+0x4000`, free list `+0x8000` | 3 × 16 KiB | heap |
| PM aux | `0x158000` | VM `0x1_01000000` (**new PC index 4**) | `0x14000` | PM/FW-protect |
| PM pool | `0x400000` | not mapped | 2 × 128 KiB | - |
| region headers | `0x440000` | VM `0x210000` | 1 page | plain |
| TPC | `0x450000` | VM `0x230000` | 1 page | plain |
| VDM page | `0x451000` | VM `0x231000` | 1 page (`vdm_hex`) | plain |
| target | `0x452000` | VM `0x240000` | 16 KiB, sentinel `0xdead0001` | plain |
| programs page | `0x457000` | `0x3_00001000` (PT4, one PTE) | 1 page (`prog_hex`) | as `F3_USCPG` |

- The heap mapping (blob header word `+56`) covers `0x130000`–`0x153fff`.
- The PM aux needs the new PC index 4 (PD and PT pages).

## Steps

| Step | Builds | Writes to hardware |
|---|---|---|
| `g0r` | nothing (read-only) | none |
| `g1pm` | PM set: control (`+0x14` free-list VA, `+0x1c` 256, `+0x20` 64, `+0x24` 63, `+0x34` page size, `+0x40` list META, `+0x54`/`+0x58` 64), record at `+0x80` (`+0xa0` aux+0x80, `+0xa8` aux, `+0xb0` aux+0x10080, `+0xb8` list+0x40 META), block list (2 entries), free list (64 page numbers) | none |
| `g1ta` | TA channel (`s8003_channel_init`), command `{6, slot 1, pm_id 1, control META}`, the TA record (A9 + 8-cluster array; blocks from the `.gfx` file; channel, PM, stamps and useq fields per request 43 t1), the 43-word TA useq, ring pair, `+0x140`, lane entry `{0, chan, end}` | Fender `+0x14` = 7, MTS `0x10` |
| `g1p` | none | none; reads TA stamp `+0x1844`, `0x47` `+0x72c`, headers, TPC |
| `g2fr` | 3D channel, command `{4, TA chan + 0x1844, 1, 1}`, the 3D record (both blocks from the `.gfx` file at W+0x3a0 / W+0x58; copies at W+0x5b8, W+0x680, W+0x6a8, width 2 at W+0x6b0, A9 fixed words), the 84-word 3D useq, lane entry `{1, chan, end}` | Fender `+0x14` = 7, MTS `0x11` |
| `g2p`, `g2r` | none | none; read 3D stamp, SLC flush (as `f3j2r`), read the target |

## The `.gfx` payload

- `prog_hex` and `vdm_hex` are page images, copied as they are.
- `ta_block32` and `td_block32`/`td_block64` are the two register blocks per record, copied to the A9 offsets.
- The module fills the rest of each record from Orchard's `s8003_fill_ta` / `s8003_fill_3d` and `s8003_job_write`, at the A9 offsets, **except** that the 3D 64-bit block now runs from W+0x58 to W+0x1e0: Orchard's W+0x108–W+0x138 writes move (t1).

## Not expressible in the payload (built by the module)

- channel pages, the commands, the stamps and the useq words (request 43 t2);
- PM set contents and its META addresses;
- page tables and PC index 4;
- the record fields that hold firmware addresses.
