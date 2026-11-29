# Research request 61 result: the PM hands the scene to the 3D side; the new pool block is the primitive block; the 3D record matches the 19H394 loader except two table bases left at 0

Offline only. Nothing touched the hardware, and no fetched code was run.

## Sources

- **The context:**
  - `batchY-multi-v` and `request60-batchY-check.txt` (the per-shot output);
  - module h93 `j81-gpu.c` (`g1pm`, `g1ta`, `g2fr`);
  - request 57's `g5build.py` and `g5-words.txt`.
- **Our 19H394 3D register loader:** core memory `0x80007ba4`, reached from the 3D start op `0x25` (private decode; only addresses and register offsets are used here).
- **Orchard Linux `9d08503bd9`:**
  - `s8003_fill_3d` and `s8003_3d_wait` (the A9 form);
  - `t7000_fill_3d`, `t7000_3d_wait` and `t7000_3d_write` (the A8 form).
- **Orchard notes:**
  - `a8/n102/BRINGUP.md` §5, §7 and §8 (the A8 PM registers, the first triangle);
  - `a8/n102/A8X.md`;
  - `a10/RENDER.md` (the PM free-list descriptor, the A10 triangle's pool dump).
- **Orchard Mesa `7df85604e5`:** `csbgen/rogue/cr.xml` (PM_VHEAP_TABLE, PM_MTILE_ARRAY, PM_MLIST0_BASE, ISP_RGN, EVENT_PIXEL_PDS_INFO, PDS_CTRL) and `ipf.xml`.

## Tags

- **capture**.
- **code**.
- **fwdis**.
- **orchard**.
- **orchard-mesa**.
- **inferred**.

## Short answer

### 1. The `0x1f000` block is the triangle's primitive block, not a VDM context store, a page return or partial-render state

Its words are our own PPP state, copied by the TA (t1b):

| Offset | Value | Our PPP word |
|---|---|---|
| `+0x08` | `0x1000` | PDS shader base (the background kick) |
| `+0x0c` | `0x1040` | texture/uniform code base |
| `+0x10` | `0x00800000` | size info 1 |
| `+0x14` | `0x1490` | varying base |
| `+0x1c` | `0x1440` | uniform data base (the green colour block) |
| `+0x20` | `0x00800000` | size info 2 |
| `+0x24` | `0x03c40000` | our ISPA front word, verbatim |

- **`0x1490` and `0x1440` are payload offsets, not firmware addresses:** `g5` points the varying program at the device HALT code (`+0x490`) and the uniform DMA at `+0x440`.
- **`7f000000` is a block header** whose fields are unknown. Orchard's A10 triangle dump begins with the same word, then the same kind of PDS words.
- **The block is cut off.** `g1pd` stops at 64 pairs, and `0x1f024` was pair 64. The ISPB and the clipped vertex words follow, unread.
- **Nothing in it is for us to pass to the 3D.** The ISP reaches it itself through the control stream's PRIMITIVE_BASE.

### 2. The pool holds two PM page trees; the S record holds their roots

The entry format is decoded from the values (t1):
- **64-bit entry:** `PA | 1`, where `+8` = PA bits 35:32 = `0x8`, the DRAM base.
- **Compact 32-bit entry:** `PA >> 8 | 1`.

| | Tree V (primitive blocks) | Tree C (control streams) |
|---|---|---|
| Root | S record `+0x10` (PM `+0x90`) | S record `+0x30` (PM `+0xb0`) |
| Levels | `0x1b` → `0x1a` → `0x19` | `0x08` → `0x07` → `0x06` |
| Leaf maps | 16 data pages `0x1f…0x0d` (virtual pages 0–15) | `0x0c…0x09` |
| Written by | every TA, empty included: a pre-allocated 16-page heap | the triangle only |
| Virtual page 0 | `0x1f`, the primitive block | `0x0c`, the control stream at `0xc000` |

**So region pointer 0 resolves to the control stream, and PRIMITIVE_BASE to the primitive block** (inferred).

**A correction to the batch Y summary:** "aux page 4: 0 → 2" is not an aux page. In `g1ax`'s output, the second group is PM control `+0x80`…`+0x9c` (S record `+0x00`), which goes 0 → 2. `+0x88` goes 3 → 9. The only aux page that changes is page 0 (`0x22` → `0x28` non-zero words). Pages 1–19 stay zero, including the VHEAP-table page at aux `+0x10080` (unknown whether the A8X uses it).

### 3. The PM registers show the 3D side loaded the TA's end state

The decodes (t2) use Orchard's A8 description ("3D side through `0x218`/`0x230`/`0x398`; the 3D word is pages | top << 22") and its A10 free-list map.
- **`0x218` = `0x210` = our stack.**
- **`0x230` = `0x0a800040`:** 64 pages, top 42. The empty TA gave top 60, so a triangle consumes 18 more pages, and the 3D side sees that.
- **`0x398` = `0xc` is unknown.** It is 0 without a primitive and 12 with one: a page or MList count to free at the end of the render is the likeliest reading.
- **Neither is a "TA done" or "render" flag we must set.** The firmware loads both from the S record.
- **Neither can explain the stall:** the empty clear has consistent PM values and still launches no background task.

### 4. What stops the 3D

**The 3D record against the J81 loader (t3).** I mapped every register the 19H394 3D start loads to its record word. Every record word it reads lands on Orchard's A9 `s8003_fill_3d` fields:
- ISP background depth and values;
- the end-of-tile PDS words and info (`0x202`: both sizes non-zero, so the task is not skipped);
- ISP_CTL;
- the background PDS registers `0x6a0`–`0x6b8`;
- the 8 per-cluster `0xe020`/`0xe080` words;
- the 8 pixel-output pairs `0x1510`/`0x1550`.

**The J81 runs the A9 form, not the A8's.** The loader reads two occlusion-query slots, `W+0x70` and `W+0x78`, one per cluster group (`0x8388` = 0, then 1). The A9 record has both; the A8 (`t7000_fill_3d`) has one, and its start op takes 23 arguments. Orchard's A8 3D path (record `0x8b0`, `t7000_3d_wait`) therefore does not transfer.

**Two fields are 0 where Mesa always provides a buffer.** They are the cheapest suspects left:

| Field | Register | Why it matters |
|---|---|---|
| `W+0x60` ISP scissor-table base | `0xfb0` | The triangle's ISPDBSC selects scissor entry 0, so the ISP would fetch it from VA 0 |
| `W+0x68` ISP depth-bias-table base | `0xfb8` | The same for depth-bias entry 0 |

- **These affect the triangle path for certain.** Whether the ISP also fetches them for empty tiles is **unknown**, so Z3 tests the empty clear with the same fix.
- **No fault was raised:** EVENT_STATUS has no fault bit (`0x130` = 0 in Y5). Whether VA 0 is mapped in our VM is unknown; an unmapped fetch at VA 0 would normally fault.

**Checked and cleared:**
- **The region headers:** the 3D fetches 80 dwords (ISP_RGN, `W+0x38`), i.e. 64 five-byte entries, from `0x210000`. Tile 0 is entry 0; its flag byte is `0xb0` → `0x90`, so bit 5 (`0x20`) clear = non-empty (inferred).
- **The control stream and MList bases:** they are the firmware's, saved in the S record, not ours.
- **The A8X note's "register `0x8238`, 0 then 1":** most likely the cluster-group selector `0x8388`, digits transposed (inferred). Our wait list (Orchard's A9 `s8003_3d_wait`) already writes `0x8388` = 0, then 1, and the 3D loader writes it too. **No new op is proposed.**
- **The A8 fence rule** (Orchard A8 §7, "every address the firmware hands to hardware must translate in the running job's context"): the TA completes in the same VM, and no fault bit is set.

**What remains after Z if the target stays at the sentinel:** the A8X-only parts of the 3D path that only Apple's driver shows. Those are the pixel-output words, `0x1510`/`0x1550` pairs 1–7 (`0x40`/`0x4000_0000_0000`) and `0xe020`, and whatever Apple's real A8X 3D microsequence adds. That is request 62's job.

## Ranked next experiments (question 4)

| Rank | What | Observable |
|---|---|---|
| 1 | Scissor and depth-bias tables mapped (`g5isd`) | any target word changes from the sentinel; 3D stamp 1 |
| 2 | The same for the empty clear (`g2sd`) | a red target = the bases gated the background too |
| 3 | The whole primitive block (`g1pf`) | ISPB and vertex words, for an exact decode of the block format |
| 4 | The S record after the 3D stall (`g1ax` after `g2p`) | a change = the 3D side's PM reached its end-of-render update |
| 5 | Apple's A8X 3D record and microsequence | request 62 |

## Batch Z (six shots; h94 = h93 + `g1pf`; kind `h`; STATE+0 = 1; t4)

| # | Shot | Change | Expected / meaning |
|---|---|---|---|
| Z1 | `g5i` + `g1pf` ×8 + `g1ax` ×3 after the 3D | read only | the primitive block in full; the S record after the 3D |
| Z2 | `g5isd` | table bases mapped | target written = the ISP was fetching tables at VA 0 |
| Z3 | `g2sd` | the same, empty clear | red = they gated even the background |
| Z4 | `g2-clear32` + `g1ax` ×3 after the 3D | read only | baseline for Z1 |
| Z5 | `g2-clear32` | control | as Y6 |
| Z6 | `g5isd`, then `g2x4` as the last step of the boot | registers | `0x230`/`0x398` with the fix in place |

**Order:** Z1–Z5 only read or change table pointers, so none is expected to hang anything new. `g2x4` stays last.

## New payloads

- **`g5isd`** = `g5i` with `W+0x60` = `0x231C00` and `W+0x68` = `0x231C40`.
- **`g2sd`** = `g2-clear32` with the same two words.

Both tables lie in the VDM page's zero tail, which is mapped in the job's VM. Built with `g5sd.py`, which checks the input; only those two words differ.

## Next file, if needed

- **If Z2 renders but the triangle is clipped wrongly:** Orchard Mesa `src/imagination/vulkan/pvr_cmd_buffer.c` (the scissor and depth-bias table upload) and `pvr_job_render.c` (`isp_scissor_base`, `isp_dbias_base`), for the entry format. Zeroed entries are used now.
- **If Z2 and Z3 change nothing:** request 62's Apple 3D record.

## Files

- `t1-pm-trees.tsv`.
- `t1b-primitive-block.tsv`.
- `t2-pm-registers.tsv`.
- `t3-3d-loader-map.tsv`.
- `t4-batch-z.tsv`.
- `t5-module-changes.md`.
- `g5sd.py`.
- `payloads/`: `g5isd` and `g2sd` (`.gfx` and `.expect`).
- `SHA256SUMS`.
