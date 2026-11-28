# Request 43 t6: module patch for TA and 3D jobs (against `source/j81-gpu.c`, h76)

The style follows request 40 t6. Every new write is host memory, except the two doorbells. Offsets are the module's DMA-region offsets; heap offsets equal them (GPU VA `0xe1c0000000` + offset, fwaddr `0xc0000000 | offset`).

## Pages and mappings

| New | Offset | Mapping |
|---|---|---|
| `F3_TACH` | `0x140000` (3 pages) | firmware heap, the same flags as `F3_CHAN` |
| `F3_3DCH` | `0x144000` (3 pages) | the same |
| `F3_PMSET` | `0x148000` (3 × 16 KiB: control, block list, free list) | the same |
| `F3_PMAUX` | `0x154000` (5 pages) | VM VA `0x1_01000000`; new PD/PT pages (PC index 4); PM/FW-protect flags |
| `F3_PMPOOL` | `0x400000` (2 × 128 KiB) | not mapped; written as PFNs into the block list |
| `F3_RGN`, `F3_TPC`, `F3_VDM`, `F3_SCI`, `F3_RT` | `0x440000`, `0x450000`, `0x451000`, `0x456000`, `0x452000`–`0x455fff` | VM VAs `0x210000`, `0x230000`, `0x231000`, `0x232000`, `0x240000`. All are in the existing PT0B window `0x200000`–`0x3fffff`, which needs no new table |
| `F3_GFXPG` | `0x457000` | the pipeline heap at `0x3_00001000` through PT4: one more PTE |

- The heap's channel mapping (blob header word `+56`) grows from 16 pages to cover `0x130000`–`0x153fff`.
- The A8-form PM (t3) is the alternative. It needs PC index 7 for `0x1_f0000000`/`0x1_f0400000` and 2.3 MiB at `0x160000`.

## Blob

- **A `G1PL` block in a new header page**, at `F3_BLOB + 3 × 0x2000` = `0x108000`. That collides with `F3_PC`, so the page tables or `F3_IMGMAX` move. Simpler: **reuse job 2's header page.** The graphics run is single-job.
- **Contents:**
  - the TA record image and the 3D record image (filled by the builder, apart from the fields the module patches: channel, PM and stamp addresses, seq);
  - the TA and 3D microsequences;
  - the VDM control stream;
  - the programs page (P1, P2, P5 and the PDS programs and data);
  - the PBE words;
  - the background, EOT and ISP words;
  - the record layout tag: A9 or A8.

## Steps

| Step | What it does | Size |
|---|---|---|
| `g0r` | Read-only. Prints the TA/3D lane control words (`0x40000`, `0x43000`: consumer, producer, `+0x10`) and CHANNEL `0x47`/`0x48` `+0x724`/`+0x72c` | 15 lines |
| `g1pm` | Builds the PM set from the blob plan (control, block list with the pool PFNs, free list) and the aux pages. Zeroes region headers, TPC and the target (sentinel `0xa5a5a5a5`). Host memory only | 60 lines |
| `g1ta` | Writes the TA channel (as `s8003_channel_init`), the command (CMD 6 with the PM record), W, the microsequence, the pointer-ring pair, the host watermark `+0x140` = 2 % 16, and the TA lane entry `{0, chan fwaddr, end, 1?, 0}`. Then the doorbell: Fender `+0x14` = 7, MTS `0xb00` = `0x10` | 70 lines, a helper shared with `g1fr` |
| `g1p` | Polls TA stamp `+0x1844` == 1. Prints CHANNEL `0x47` `+0x72c` (2 = out of parameter memory), the lane consumer, and the first 32 bytes of the region headers and the TPC | 20 lines |
| `g2fr` | 3D: the 3D channel; the command CMD 4 `{TA chan + 0x1844, 1, 1}`; W; the microsequence; the ring; the 3D lane entry `{1, chan, end}`; Fender 7; MTS `0x11` | 50 lines with the helper |
| `g2p` | Polls 3D stamp `+0x1844` == 1 | 10 lines |
| `g2r` | SLC flush (as `f3j2r`), then reads the target. Prints the count of words ≠ the sentinel and the first/last word | 15 lines |
| `g3draw` | Like `f3draw`: copies the target, scaled 4×, into the framebuffer. Its own step, after every GPU step | 30 lines |

**Order per boot:**
1. the existing alive steps, through `f3drn`;
2. `g0r`;
3. `g1pm`;
4. `g1ta`, `g1p` × 4;
5. `g2fr`, `g2p` × 4;
6. `g2r`;
7. `g3draw`.

The ring drain (`f3drn`) runs between steps, as now.

## Status line

Add a `mG` field: TA stamp, 3D stamp, lane consumers, `0x47+0x72c` and the target's non-sentinel count.
