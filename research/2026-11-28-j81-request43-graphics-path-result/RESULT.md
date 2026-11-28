# Research request 43 result: from compute to graphics on the A8X (J81)

Offline only; nothing touched the hardware and no fetched code was run.

## Sources

- **The J81 19H394 AGX kext**, our decode (code): `submitTAChannel`, `submit3DChannel` and the three queue writers.
- **OrchardLinux/linux `9d08503bd9`**, `pvr_apple_s8003.c`, from request 42's context (orchard): the A9 (`s8003_*`) and A8 (`t7000_*`) render paths.
- **OrchardLinux/mesa `7df85604e5`**, the g5p files in the context (orchard-mesa): the A8 clear, end-of-tile and draw words.
- **OrchardLinux/gpu `e03c572de2`**, the A8, A8X, A9 and A10 notes (orchard).
- **Our notes**, through run 117, and the module (h76) (capture).
- Where it says **inferred**, it says so.

## Short answer

### What is known for J81

- **Queues and doorbells (code, 19H394).** The kext writes three queue entries with **type 0 for TA, 1 for 3D and 2 for compute**, each `{type, channel fwaddr, end, …}` (20 bytes). It rings **MTS_SCHEDULE (RGX `0xb00`) = `0x10` (DM0) for TA, `0x11` (DM1) for 3D**, and `0x12` for compute, which we already use.
- **The rings already exist.** Our init data has the TA and 3D lanes (heap `0x40000`/`0x41000` and `0x43000`/`0x44000`), and the firmware boots with them. Nothing has used them.
- **The firmware's TA/3D channel objects exist too.** 19H394's CHANNEL objects are the A9's sizes (`0x990`/`0x8e0`/`0x8c0`), and we allocate all three (root `+0x64`/`+0x68`/`+0x6c`). The A9 microsequence points at `object + 0x724`.
- **The graphics forms the A8 needs are written down from Apple's A8 driver** (Mesa, captured on iOS 12.4; run on the iPod touch 6 by Orchard):
  - the clear (background) program;
  - the end-of-tile program;
  - the PBE words;
  - `PPP_CTRL` `0x6a0`, `STREAM_OUT1` `0x11`, the A8 index-list word and `EVENT_PIXEL_PDS_INFO` `0x202`.
- **Our 8-cluster target needs nothing new in the shaders.** The macrotile arithmetic is the drivers' (t1). No A9 or A8 render record has a per-cluster array.

### What is unknown, in order of how much it blocks

1. **The TA/3D record layout on 19H394.**
   - **The A9 layout is the leading inference:** TA `0x560`, 3D `0x8c0`, microsequences `0xc0`/`0x180`, ops `0x23`–`0x26`. 19H394's compute record, compute microsequence, init objects and channel objects are all the A9's.
   - **The A8 layout is the alternative:** `0x568`/`0x8b0`.
   - **The A8X claim** (the A8's plus one u64, per-cluster arrays 4 → 8) is from iOS 12.4 (16G77), which request 39 showed is a different firmware ABI.
   - The empty TA job (G1) decides it.
2. **Where the PBE state goes.** The A9 record has no PBE words (the A9 sends image state through the end-of-tile DMA, and uses `+0x108`–`+0x130` as output partitions). The A8 record carries PBE `REG_WORD0/1` at `+0x118`, `+0x4c0` and `+0x540`. The A8X core is the A8's family (the kext is `GX2G4`, our USC forms are the A8's), so it likely wants the A8 words. **Unknown** where an A9-layout record puts them. G2 decides it. A firmware decode of op `0x25`'s register loads would settle it offline (next steps).
3. **The PM (parameter buffer) model:** the A9's 12 shared sets, or the A8's per-VM control block and page stack. They follow the firmware build, so A9 is inferred.
4. **Words not in the context**, all in Mesa's `pvr_arch_g5p.c` and the csbgen XML:
   - the PDS `BGRND0..3` packing;
   - the end-of-tile DMA control word;
   - RGBA8's packmode;
   - the raw VDM/PPP terminate and state words.
5. **Whether a 3D job can run without a TA.** On the A8 every clear is an empty TA plus a 3D job (Orchard), and what selects Apple's 3D-only command is unknown.

## Addendum: the 19H394 firmware's render ops, decoded (t8)

This settles unknowns 1 and 2 (tag fwdis).
- **The ops are the A9's.** The firmware's microsequence dispatcher (core memory `0x800048cc`, op = word & `0x3f`) consumes:
  - 17 words for TA start (`0x23`);
  - 14 for TA finish (`0x24`);
  - **21 for 3D start (`0x25`), the A9's 20 arguments, not the A8's 23**;
  - 18 for 3D finish (`0x26`).

  The finish ops' backward jumps are Orchard's `-0x70` and `-0x104`.
- **Each start op loads GPU registers from two blocks the microsequence points at:** a 32-bit block and a 64-bit block.
  - The TA blocks and the 3D 32-bit block are register for register the A9's.
  - The **3D 64-bit block is the A9's, extended for the A8X:**
    - the two per-cluster arrays (`0xe020`, `0xe080`, indexed through RGX `0x8000`) have **8 entries** (the A9 has 6);
    - **8 pairs of PBE words** (to `0x1510+8k`/`0x1550+8k`) follow them;
    - `zls[5]` (`0xfd0`) comes last.
  - The **TA's per-cluster array** (`0xe030`) also has 8 entries.
- **For the record (block at `W+0x58`, as on the A9):**
  - `0xe020` entries at `W+0xd8`–`W+0x110`;
  - `0xe080` (the output-partition words) at `W+0x118`–`W+0x150`;
  - **PBE word 0 at `W+0x158+16k` and word 1 at `W+0x160+16k`**;
  - `zls[5]` at `W+0x1d8`.

  The TA record gains two per-cluster u64 at `W+0xd0`/`W+0xd8`. Every other field keeps the A9 offset.
- **What this changes in t1:**
  - The record layout is **A9 plus 8-cluster arrays**, not "A9 or A8". **G1b (the A8 record) is no longer needed.**
  - The PBE words go at `W+0x158+16k`, and unused targets get the A8's unused values.
  - The A8 form for 8 targets, with packed 16-byte pairs, is consistent with the PBE words being Rogue `REG_WORD0/1` (inferred from the stride and count).
- **Still open:**
  - the register names of `0xe020`/`0xe030` and of `0x4070`;
  - whether `0x1510`/`0x1550` are exactly `PBESTATE_REG_WORD0/1`;
  - the PM model (not touched by these loaders).

## The order of work

| | Step | Proves | Blocked on |
|---|---|---|---|
| 1 | **G0**, read-only: the TA/3D lanes and channel objects after alive | the lanes are live | nothing |
| 2 | **G1**: one empty TA job (A9 record, terminate-only VDM stream, 64 × 64, a 2-block PM pool) | the record layout, the PM model, TA completion | the VDM terminate word |
| 3 | **G2**: the clear, 32 × 32 then 64 × 64 (G3) | the 3D record, PBE, background and end-of-tile programs | the BGRND/EOT packing, the packmode |
| 4 | **G4**: show it (the `f3draw` path) | — | nothing new |
| 5 | **G5**: one flat triangle | VDM/PPP state, vertex fetch, vertex and fragment USC | the raw VDM/PPP words |

## The minimum sequence for the clear

1. **Memory (t3).** All host memory, in the 8 MiB region past `0x140000`:
   - a TA channel and a 3D channel (A9 layout, 3 pages each, heap-mapped);
   - one PM set and its aux tables, with a 2 × 128 KiB pool;
   - region headers (1280 bytes), the tail-pointer cache (`0x800`), a VDM page, the 16 KiB target, and a programs page in the pipeline heap.
2. **The programs page (t4):**
   - P1, the background USC (A8 form, 72 bytes);
   - P2, the end-of-tile USC (A8, 66 bytes);
   - P5, the TA end-of-stream program;
   - P3 and P4, the background and end-of-tile PDS: our compute DOUTD/DOUTU forms, with their data words unknown.
3. **The TA job** on the TA channel. Its fields (t1) are:
   - the PM record (CMD 6);
   - region headers and TPC;
   - the tiling words `0x00001001003f003f` and `0x0010100c0010100c`, and `16`;
   - `TE_PSG` `0x20000` (A9) or `0x22000` (A8);
   - the VDM base pointing at a terminate-only stream;
   - stamp `+0x1840`/`+0x1844`, seq 1.

   Then the TA lane entry `{0, chan, end}`, Fender `+0x14` = 7, MTS `0x10`. Wait for TA stamp 1.
4. **The 3D job** on the 3D channel:
   - CMD 4, waiting on TA stamp 1;
   - padded `0x00040004`, region 80;
   - the background words;
   - `bgobjdepth` `0x3f800000`, `bgobjvals` `0x300`;
   - the EOT words with info `0x202`;
   - `ISP_CTL` with bit 17 (process empty tiles: what makes a no-draw clear write every tile, A10-tested);
   - ZLS 0;
   - the PBE words (64 × 64 twiddled `0x0200000168800000` / `0x6000003f6000003f`);
   - pixel output width 2.

   Then the 3D lane entry `{1, chan, end}`, Fender 7, MTS `0x11`. Wait for 3D stamp 1.
5. **Read back** after an SLC flush: every word is the clear colour. A constant clear reads the same twiddled or linear.

## Task by task

1. **Records (t1, t2).** Field by field, with A9 and A8 offsets, the value for our first jobs, and the status. The microsequences (A9 TA 43 words, 3D 84 words) and the channel page layout are in t2.
   - The TA/3D stamps are channel `+0x1840`/`+0x1844`, not compute's `+0x940`/`+0x944`.
   - The dependency is a `CMD_WAIT` (4) on the TA channel's `+0x1844`, in the 0x40-byte command ahead of the 3D record.
2. **Memory (t3).** The A9 PM set is 3 × 16 KiB plus 5 aux pages; the A8 form is 2.3 MiB. Pool blocks: `max(free-list pages / 32, ceil((50 + tiles) / 32))`, i.e. **2 blocks** for 64 × 64. Region headers, the TPC and the macrotile words come from `s8003_rt_derive` (t1). The zero page at VA 0 (A10: the end-of-tile store writes there) and the fence buffer in the job's VM already exist in our module.
3. **The clear (t4).** Every word with its source and status. The compute forms carry over: END `0080`, DOUTD/DOUTU, the single code base at `0x3_00000000`. New on J81: the f32 → f16 convert, emitpix `1c21 0009 0082` and the end-of-tile emit `1e01 0070`.
4. **The triangle (t5).** Every state word with its source. The A8-specific ones have raw values (`PPP_CTRL`, `STREAM_OUT1`, `INDEX_LIST`); the others have field values only, because the csbgen packing isn't in the context. The fragment shader can be P1 itself with the triangle's colour in the common store (inferred).
5. **Module (t6).** About 270 lines:
   - new pages and one new PC index (4);
   - the steps `g0r`, `g1pm`, `g1ta`/`g1p`, `g2fr`/`g2p`/`g2r` and `g3draw`.

   Host memory only, apart from MTS `0x10` and `0x11` and the Fender `+0x14` acknowledgement.
6. **Display.** Copying the target into the loader's framebuffer on the CPU (`g3draw`, like run 115's `f3draw`) is the shortest path. A GPU render straight into the framebuffer would need the framebuffer's physical pages mapped in the GPU VM as the PBE target (linear, stride 1536 × 4). It is possible later, but not shorter for a first demo. **A real display:** the T7001 tree has no `disp0`/DCP-class display node, and J81's panel is eDP through `displayport,t7000` at `0x206700000` (Orchard A8 DISPLAY 19-21). The A8 eDP transmitter has not been compared with the A9's. So KMS on J81 needs a T7001 display node, the display DART and the eDP bring-up; until then simple-framebuffer is the display (inferred from Orchard's docs; nothing tested on J81).
7. **The ladder (t7).** G0 to G6, one boot each, each extending a passing one, with the meaning of each failure. Payload files aren't produced here, because the record layout is the first unknown. t6 gives the module's exact build per step, and the payloads follow once G1 has fixed the layout.

## Next offline steps

- **Decode 19H394's microsequence op `0x23`/`0x25` handlers** in the firmware:
  - the argument counts: A9 3D start has 20, the A8 23;
  - the RGX registers op `0x25` loads from the record, which tells whether PBE `REG_WORD`s are loaded and from where.

  This settles unknowns 1 and 2 before G1.
- **Fetch Mesa's `pvr_arch_g5p.c` and the csbgen XML** (PDS, VDM, PPP, `ISP_CTL` fields) for the words in unknown 4.
- **Fetch Mesa's `pvr_arch_job_render.c`/`pvr_job_render.c`**, or Orchard's g5p stream definitions (`pvr_apple_g5p_cmd_geom_stream`/`_frag_stream`; the driver's tree doesn't define them).

## Files

- `t1-records.tsv`: TA/3D record fields, A9 and A8 offsets, values, status.
- `t2-queues.tsv`: queue types, doorbells, channel page, command, microsequences, completion.
- `t3-memory.tsv`: every new object, size, GPU VA and region offset.
- `t4-clear.tsv`: the clear's programs, PBE, ISP and order.
- `t5-triangle.tsv`: the triangle's state words.
- `t6-module-patch.md`: the module steps and pages.
- `t7-ladder.tsv`: the test ladder.
- `t8-firmware-ops.tsv`: the decoded render ops and their register blocks (addendum).
- `SHA256SUMS`.
