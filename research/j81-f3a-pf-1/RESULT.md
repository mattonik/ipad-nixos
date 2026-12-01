# Research request 71 result: the firmware's path to the wait is complete; the hardware never raises PIXELBE_END_RENDER, and our blob has the firmware's lockup detector turned off

Offline only. Nothing touched the hardware. I read public GitHub pages (Orchard's A7/A8 work); I downloaded and ran nothing.

## Sources

- **The context:**
  - batch PF (`2026-12-01-j81-batchPF-check.txt`, with the new `g2mr`, event-ring and region-word dumps);
  - batch MT;
  - the battery log;
  - module h104;
  - `j81_f3a_build.py`.
- **Our 19H394 decodes** (private; addresses and offsets only):
  - **kext:** the 3D wait-list emitter `0xfffffff006698978` and its constants at `0xfffffff0057c2e58`; the 3D microsequence emitter `0xfffffff006697ae8`; the boot-arg strings;
  - **firmware:** the event writer `0x1001ff34` and its three posting sites; the scene load `0x10017a4c`; the 3D loader `0x80007ba4`.
- **Upstream `pvr_rogue_cr_defs.h`:** CLK_STATUS, EVENT_STATUS, ISP_RENDER.
- **Orchard Linux `9d08503bd9`:** `t7000_fill_3d`, `t7000_3d_wait`, `t7000_init_build` (PLATFORM), `s8003_drain` (event types).
- **Public GitHub, read 2026-12-01:**
  - OrchardLinux/linux PR 17 (A7 GPU boot) and PR 24 (A7 render jobs);
  - OrchardLinux/mesa PR 23 (the A7 fragment-hang fix);
  - OrchardLinux/gpu `a8/n102/{BRINGUP,MEMORY,OPEN-PROBLEMS,A8X}.md`;
  - OrchardLinux/gpu `a7/j72/README.md` and the README.

## Tags

- **code**.
- **fwdis**.
- **orchard**.
- **capture**.
- **inferred**.

## What batch PF settled besides the negative

- **The 3D load wrote the macrotile base:** at the stall `0xf20` = `0x01000000`, `0xf24` = `0x1`, `0xf28` = `0x14`, `0xf18` = `0x00040004`, `0xc38` = `0x210000`, `0xc40` = `0x230000`. Request 70's rank 2 is closed.
- **The event ring holds no fault.** Records 1 and 2 are type 1, i.e. `{1, 1, 0, 0, 0, 1, 2|0, 0, 1, 0, 0xe|0xa}`. Orchard's `s8003_drain` names type 0 "alive" and type 1 "a job's stamp", and treats anything else as a fault or recovery. So the firmware never posted a fault or recovery event. The absorbed-fault line is now closed by direct evidence.
- **Correction to request 70.** ZLS_FINISHED (`0x130` bit 14) latches in every empty-scene shot (g2dbg, 4 of 4 across MT and PF) and in no triangle shot. So "the ISP is blocked at its first fetch" is too strong for the empty scene. There, some ZLS stage completes. Its meaning is **unknown**.

## Short answers

### 1. Remaining suspects, ranked (t1)

1. **We are blind to the firmware's own diagnosis.** Our config leaves `+0x254` (`gpu_lockup_detection`) at 0. Orchard's A8 sets it to 1, at the same offset on J81.
   - The closest public precedent is the A7's fragment hang (Orchard Mesa PR 23). It surfaced as a type-4 "locked 3D" event from the firmware watchdog: "fragment submitted 1 done 0, no MMU fault".
   - With the detector off, our firmware just parks.
   - The type-4 record carries, per Orchard's decode, the lockup arm (`+0x08`: watchdog or MMU fault) and one state byte per engine group (`+0x24`).
   - This is the cheapest way to get the firmware to say what the 3D is stuck on.
2. **The pixel-task launch sizes.**
   - The ISP's first output (the background object, then end of tile) needs a PDS/USC allocation sized by EVENT_PIXEL_PDS_INFO (`0x628`) and PDS_BGRND3 (`0x6b8`).
   - On the A7, usc_sr_size 0 there locked the 3D, and only `0x202` worked ("const_size 2 plus usc_sr_size 1 unit at bit 9, the A8's captured word").
   - Ours is already `0x202`. **Whether it fits our own end-of-tile and background programs is unknown.** It should be computed from their real data sizes, not copied.
3. **Global fragment state the kext gives the firmware at boot.**
   - Config `+0x278`–`+0x29b` is unresolved and zero.
   - Orchard's A8 PLATFORM keeps its fragment tunables in that region: `agf_deferred_opaque`, `agf_max_tiles_per_pipe` = `0x1f`, `agf_frg_vce_inval`, `agf_frg_ks` = 7.
   - The 19H394 kext parses `agf_memless_render`, `agf_dualvc`, `gpu_disable_overlap`, `gpu_frg_v_ch_mode` and `gpu_disable_tgc`.
   - **Against:** request 14 found no kext store at `+0x278`–`+0x280`, and compute and the TA run with this config.
4. **The empty scene gets further than the triangle** (ZLS_FINISHED only in g2). It is a clue, not a cause; read the timeline.
5. **Our post-wait list is the A8 form, not the A8X form** (t4). Apple's 19H394 list selects the two cluster groups through RGX **`0x8238`** (the "A8X-only builder" in Orchard's A8X note), and adds `{0xf, object + 0x724}`, `0x14` and counted loops. Ours uses `0x8388`. It runs after `0x201`, so it is not the stall, but it will be the next one.

**Eliminated:** everything in your list, plus the aux protect bit, the macrotile base (read back right), and a fault or recovery event (none in the ring).

### 2. Between "TA done" and word 26 (t2)

The firmware does seven things, and **steps 1–6 are all met**:
1. **The doorbell:** the ring entry plus MTS `0x11`.
2. **The barrier:** CMD_WAIT on the TA stamp.
3. **Start op `0x25`:** its branch words are zero, so it takes the plain path.
4. **The PM scene load** (`0x10017a4c`):
   - S + `0xa8` → `0xf20` (64-bit);
   - S + `0xa0` → `0x2e0`;
   - the catalogue registers `0x1268`/`0x1270`/`0x1280`;
   - then RGX `0x190` = 1 and `0x288` = 1, each polled until bit 0 clears.
5. **The 3D loader:** writes the register blocks.
6. **The kick:** `0xf00` = 1. The ISP clock turns on afterwards.
7. **Wait `0x201`:** flag `0x8`, which only the IRQ handler sets, from PIXELBE_END_RENDER.

**The runner reached word 26, so every firmware-side condition held.** What is left is hardware state:
- **Never dumped:** the S record's `+0x90`/`+0x98` (ALIST source), the record after the stall, and the 3D-side PM catalogue registers.
- **Dump at the stall:** t3 rank 2.

### 3. The TA-to-3D link

**The link:**
- the CMD_WAIT barrier on the TA stamp (TA stamp = 1, passed);
- the PM S record (the TA's trees at S + `0x10`/`+0x30`, read back right);
- the bank registers the 3D load reloads.

**No word in our setup is left "not ready" for the firmware:** it proceeded to the kick.

**Unknown:** whether the PM's 3D-side catalogue holds what the ISP needs, in particular ALIST1 from S + `0x90`/`+0x98`, which we never write.

### 4. Who starts the pixel path

**The firmware does.** Start op → kick `0xf00` = 1; the host only rings MTS `0x11`.
- Apple's kext microsequence starts with `0x25` directly. `0xfffffff006697ae8` only allocates the slot before it.
- The iPadOS capture shows the same ring entry `{1, channel head, end}`.
- **There is no extra host doorbell or command we fail to issue** (code, capture).
- The ISP clock turning on after our kick confirms the kick reached the hardware.

### 5. Next reads (t3)

**One boot, in this order:**
1. **Rank 2 read-only dumps, both scenes:**
   - `0x130` at 5 ms and at the stall;
   - the whole S record;
   - W before and after the stall;
   - last, RGX `0x1268`/`0x1270`/`0x1280`/`0x2e0`/`0x230`/`0x218`/`0x398`.
2. **Then, as the boot's last shot, rank 1:** config `+0x254` = 1. Wait past the watchdog period, then dump the event ring.

**Together they separate** "the ISP is blocked on a PM/data fetch" (catalogue or ALIST wrong, a watchdog record naming 3D) from "the pixel task can't be allocated" (sizes; on the A7 also a watchdog record, after a fault-free stall).

## What GitHub adds

- **The A7 (iPad Air 1) now renders a clear and a triangle on Linux** (Orchard, 30 Nov 2026; OrchardLinux/linux PR 24, OrchardLinux/mesa PR 23). Its hang was the EVENT_PIXEL_PDS_INFO size word.
- **The A8 (iPod touch 6) has rendered since mid-November.**
- **On the A8X, nobody has published a 3D job.** The Orchard A8X README stops at "no job submitted", so this work is ahead of the public state.
- **Orchard's A8X note says:** "per-cluster arrays doubled (4 → 8), so the tails move", and "one A8X-only builder writes `0x8238`". That builder is the 3D wait list decoded here.

## Crazy ideas, if ranks 1–3 stay null

1. **Make iPadOS show us.** Extend the stage 1/2 probe (request 66) to read RGX `0x4070`, `0xfd8`, `0x8238`, `0x628`, `0x6b8` and the 3D-side PM catalogue at Apple's first 3D doorbell, next to the record. One boot gives every remaining unknown its live value.
2. **A GPU path that needs no fragment pipe, now.** Compute works (wait + pad 50). A compute-shader blit/composite into simpledrm's framebuffer would give NixOS GPU-accelerated 2D while the 3D stall stays open.
3. **Ask upstream.** Orchard has rendered on A7 and A8 and has static A8X notes. A short write-up of this stall (ISP running, END_RENDER never, no fault, lockup detector off) on OrchardLinux/gpu could get the A8 maintainers' hardware knowledge for free. It is a public post, so it's your call.

## Files

- `t1-suspects.tsv`.
- `t2-firmware-preconditions.tsv`.
- `t3-experiments.tsv`.
- `t4-wait-list.tsv`: Apple's 19H394 3D wait list against ours and Orchard's A8.
- `SHA256SUMS`.
