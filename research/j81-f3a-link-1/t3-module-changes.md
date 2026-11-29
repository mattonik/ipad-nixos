# Module h93: read-only sketches against h92

## g1ax: the PM aux tables and the scene record (about 15 lines; m2sel 75)

**First call:** non-zero word counts of each of the 20 aux pages (`F3_PMAUX`, 4 KiB each), packed 4 pages per m2 word as bytes (capped at 255).

**Next four calls:** PM control `+0x80`–`+0xbc` (the scene record: `+0xa0`/`+0xa8`/`+0xb0` are the aux addresses `g1pm` wrote, `+0xb8` the list).

**PASS:** non-zero aux pages mean the PM used our tables. All zero means it used pages from the pool (as `pool+0x0`/`0x6000` suggest).

## g1rg: the region-header flag bytes (about 15 lines; m2sel 76)

Read the 320 words (1280 bytes) of `F3_RGN` as 5-byte entries (256 entries) and return the flag bytes, 32 per call (8 calls), packed 4 per m2 word. A second form returns any entry whose 4-byte pointer is non-zero, as (index, pointer).

**Reading:** compare Y1 (empty) with Y2 (`g5i`).

## g1pd: extended range

Raise the pool scan limit from `0x10000` to `0x40000` (the whole pool), the same 4 pairs per call, and run 16 calls.
