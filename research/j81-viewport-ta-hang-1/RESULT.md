# Request 95 result: the viewport words are right and feed only the vertex transform; no run with a live multi-tile screen has ever completed the TA, so the "passing" 64 control is not established

Offline only. Nothing touched the hardware.

## Sources

- **This request:** the LD5 and POOL check files, `pool1-console.log`, `j81_batch_pool.sh`.
- **Request 94's context:**
  - the LD1, LD2 and LD4 checks and the log;
  - `j81_gfx_resize.py`;
  - module h119 (the VDM-page copy F3_BLOB+0x1000 → F3_VDM at mapping time).
- **Orchard Mesa `7df85604e5`:**
  - `ppp.xml` (STATE_HEADER, REGION_CLIP, TERMINATE0/1);
  - `pvr_arch_g5p_gfx.c` (PPP block 7: the clip and viewport word order);
  - `pvr_arch_framebuffer.c` (TERMINATE0).
- **Orchard Linux:** `s8003_rt_derive`.
- **My earlier decodes:** requests 76, 81 and 94 (the primitive-block lanes, the region flag bits).

## Tags

**code**, **orchard**, **capture**, **inferred**.

## Short answers

**Correction first:** my request 94 reading, that the 4-slice PM pool stops the TA, was tested by batch POOL and is false. LD5 with 2 slices still hangs.

### 1. What the viewport words feed, and what can hang the TA

**They are the PPP viewport transform only** (t1, orchard): screen = a + m·NDC per axis, plus z. In Mesa's A8 path no other word is derived from them:
- REGION_CLIP and TERMINATE come from the render area;
- the scissor comes from the clip, and scenable is 0 here;
- there is no guard-band or bounding-box word.

**Viewport 16.0 on the 64 target is a legal viewport (0, 0, 32, 32).** The same 16.0 renders on the 32×32 target. So nothing in the PPP rules makes these words alone hang the TA.

**The dumps show what the hardware really saw (t2, capture):**
- **LD5 (vp16):** a 2×2-tile on-screen region, all tiles flagged empty, and the macrotile array not written. The pool holds only the TSP RHW word (`7f000000`) and one stray word at pool+`0x1f000`. **The TA stopped while emitting tile 0's first primitive block.**
- **LD4 (128, vp32):** a 4×4-tile screen, all empty, no pages.
- **Every completing ladder shot (LD1 64/128/256, LD2 160):** a one-tile screen. For 64, 256 and 160 the vertex lanes sit at 8/24 px, i.e. the 32×32 scene.

**So the "passing" g5i64LIN4 (vp32) never ran with its on-disk 64 words.** No shot with a live multi-tile TE screen has ever completed (capture, inferred).

**The main session's coverage lead is not established, and T256 contradicts it** (inferred): the 256 shots also hung, though their triangle left tile 0 empty.

### 2. Word order and values (t1)

**The words and their order:**
- `+0x17c` x offset, `+0x180` x scale, `+0x184` y offset, `+0x188` y scale;
- then `+0x18c` z offset 0 and `+0x190` z scale 1.0.

**This is Mesa/Orchard's order**, {x + w/2, w/2, y + h/2, h/2, minDepth, maxDepth − minDepth}. For a viewport at (0, 0), offset = scale = size/2 exactly, so 32.0 does not pass by coincidence.

**The geometry:** the vertex stream is NDC (−0.5, −0.5), (0.5, −0.5), (−0.5, 0.5).
- vp 32 → 16..48 px, tiles 0/1/4/5;
- vp 16 → 8..24 px, tile 0 only.

**No matching scissor, clip, offset or guard-band word is required** by the PPP rules we have (orchard).

### 3. Ranked tests (t3)

1. **Re-run the on-disk g5i64LIN4 unchanged, with the region, pool and primitive-block dumps.**
   - It completes with a 2×2 screen and lanes at 16/48 px → the coverage lead is alive; go to the viewport tests below.
   - It hangs → no multi-tile screen works; go to the word bisect below.
   - It completes with a one-tile dump → the hardware is not getting the blob's words: fix the loader or tool first.
2. **If it hangs, bisect from the 32×32 words on the 64 target, one word per blob:**
   - W+`0x3b0` `0` → `0x1001`;
   - W+`0x3ac` `0x001f001f` → `0x003f003f`;
   - TERMINATE0 `0x001c0000` → `0x00040001`;
   - REGION_CLIP `0x80000000`/0 → `0x80000001`/1.
3. **If it completes, test the viewport:**
   - offset 32/scale 16 (a centred triangle);
   - offset 44/scale 16 (tile 5 only);
   - vp16 with REGION_CLIP limited to tile 0.
4. **Add a live-word dump to every shot.**

**A swapped-order test has no value:** with offset = scale both orders are identical.

## Not verified / unknown

- **Why the LD1/LD2 hardware dumps show the 32×32 TA/PPP words** when the disks hold the resized ones: a loader path, a stale build, or a tool version (unknown).
- **What in a multi-tile TE screen stops the TA.** Candidates: TE_SCREEN W+`0x3b0`, TERMINATE0, REGION_CLIP or W+`0x3ac` (rank 2).
- **The stray word `0x4e3914ba` at pool+`0x1f00c`** in LD5 (unknown).
- **What the T256a/b TE screen looked like:** no dump exists.

## Files

- `t1-viewport-words.tsv`
- `t2-coverage-pattern.tsv`
- `t3-ranked-tests.tsv`
