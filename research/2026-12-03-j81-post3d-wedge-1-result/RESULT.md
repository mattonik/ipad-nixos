# Request 101 result: no host acknowledgement after a render is owed, and the lead for the device-control wedge is two ops missing from our 3D wait list; EVENT_PIXEL_PDS_INFO follows the A9 rule, and the triangle's VDM page needs only ten byte relocations

Offline only. Nothing touched the hardware. This result was prepared in two parts (questions 1–3 and 4–5) and merged.

## Sources

### Questions 1–3

- **The patched driver.** I applied series 0002-0014 to a copy of the driver in the request-p1 context (`2026-12-02-j81-research-f3a-driver-p1-1/context/orchard-driver/`). That copy already is the post-0001 blob f1cc3414. Every patch's `index` hash matched, and the result is 0b93e39c, the 0014 post-image. "P:n" means line n of the patched `pvr_apple_s8003.c`. Other files carry their own names.
  - Read for this part: the DC ring, the slot load and attach, `vm_fini` and the park, the drain, the events, the A9 and A8X submitters, `s8003_job_write`, the two 3D wait lists, the PM build and feedback, the engine-done checks, the hang and PM reports, the doorbell, and the init, PLATFORM and variant tables.
- **The request context:**
  - the stage-C, C2 and C3 result notes;
  - `stage/README.md`, `j81-gpu-stage`, `a8-gpu-drm.c` (timing of "jobs ended"), and `j81-gpu.c` (g2wd, g2ctx, f3_dc_*, f3rearm);
  - `series/README.md`.
- **Orchard docs** (diff-render context): `a9/HARD-PROBLEMS.md` F1-F4, F7, F8, P1-P3; `BRINGUP.md` §5, §8 and "PM id per VM"; `OPEN-PROBLEMS.md`.
- **Earlier results** (fwdis there, used for addresses only):
  - idle-loop-decode-1 (request 22): the loop, the DM pass, the DC consumer 0x10001cfc, the DM0 gate;
  - meta-trigger-1 (request 23): the gate inputs, the type-8 handler, the 0xb08 liveness marker;
  - lockup-1 (request 72): the watchdog blocks and the flag clear;
  - ta-to-3d-1 (request 88): the PM save on an id switch, the feedback, the scene-done words;
  - pf-1 t4: Apple's 19H394 3D wait list against ours and Orchard's A8 list;
  - patch12-design-1 and driver-review-1;
  - the research log (batch PP g2wd, batch M).
- **Upstream** `pvr_rogue_cr_defs.h`: the EVENT_STATUS bit names and the BIF/SLC status register names.
- **Missing decodes.** `cm.dis`, `s0.dis`, `agx.dis` and `ld3d.txt` are not in the scratch directory in this session. No new firmware or kext decoding was possible. The type-3 DC handler and op 0xf stay undecoded.

### Questions 4–5

- **This request:** `INSTRUCTIONS.md`, `context/g5i-vdm-nonzero.txt`, `context/2026-12-03-j81-orchard-stage-c3-render-result.md`, `context/series/0014-*.patch` (`t7001_fill_3d`), `context/stage/README.md` and `gen_j81_clear_rpl.py`.
- **Our payload:** `research/j81-f3a-binning-1/payloads/g5i.gfx`, decoded locally with Python: `vdm_hex`, `prog_hex`, the td/ta blocks. The 61 non-zero VDM-page words and 160 programs-page words match the context list exactly. Also `g5w.py`, our builder of the vertex USC and its `mov_imm` encoder.
- **Earlier results:**
  - request 75 (`2026-12-01-j81-f3a-pixel-programs-result`, t2);
  - request 80 (`2026-12-02-j81-f3a-render-1-result`);
  - request 91 (`2026-12-02-j81-f3a-render-scene-1-result`, t1);
  - request 96 (`2026-12-03-j81-terminate0-1-result`);
  - requests 76 and 81 (`2026-12-01-j81-f3a-triangle-vs-empty-result`, `2026-12-02-j81-f3a-isp-prim-1-result`);
  - request 62 (`research/j81-f3a-usermode-1`, t2: the kext formulas, constants only);
  - the 3D loader map (`research/j81-f3a-3dpm-1/t3`);
  - the request 45 notes (`t2-triangle.tsv`, `packed-words.txt`);
  - the battery log (batches P, PF2, PG, PH, PX, LD3).
- **OrchardLinux/mesa `7df85604e5`:** the local copy already in earlier request contexts. Nothing was fetched.
  - `csbgen/rogue/cr.xml`: EVENT_PIXEL_PDS_INFO, USC_PIXEL_OUTPUT_CTRL, PIXEL_WIDTH;
  - `vdm.xml`: PPP_STATE0/1, VDM_STATE0-5, INDEX_LIST0-4, STREAM_TERMINATE;
  - `ppp.xml`: STATE_HEADER and the state words;
  - `vulkan/pds/pvr_rogue_pds_defs.h` and `pvr_rogue_pds_encode.h`: the DOUT layout and destinations;
  - `vulkan/pvr_arch_cmd_buffer.c`: the VDM_STATE word order and `addrmsb`;
  - `g5p/g5p_mrt_programs.h`: `g5p_mrt_eot_info` and `g5p_mrt_eot_info_g4p`, with the A9 capture comment;
  - `vulkan/pvr_arch_g5p.c`: `eot[2]`.
- **OrchardLinux/linux `9d08503bd9`:** `s8003_fill_output` and `s8003_fill_3d`, from the local copy.

## Tags

- **code**.
- **fwdis**.
- **orchard**.
- **capture**.
- **inferred**.

## Short answers

### 1. What the host owes after a render, against what the series does (t1)

**The first DC to fail was most likely the park of run 1's own VM, not run 2's attach (code, inferred).**
- On the A8X, `pvr_apple_s8003_vm_fini` (P:2082-2116) parks the closing VM's slot through a DC slot load, because a park VM exists (P:3443-3448). That load is {3, slot 1}, with the park VM's root and tag 0x00500000.
- The DC timeout is **3 s** (`S8003_DC_TIMEOUT_US`, P:212), not 10 ms. A healthy DC is taken in about 1 ms (Orchard F4).
- Run 2 "ended after ~2 ms". That is only possible if its attach hit the immediate -EPROTO check (P:1794) rather than a 3 s wait.
- So the 3D's own process teardown issued the first DC after the 3D. That also rules out hypothesis 4 ("timeout too short").
- The stage-C3 dmesg timestamps can confirm this without a boot (t3 rank 1).

**No host acknowledgement after a 3D is known in any working driver (orchard, code).**
- Orchard's A8 driver works with several clients, closes, parks and PM ids. So does its A9 driver. Neither sends anything after a render beyond reading events and stamps.
- Apple's PM-id release needs no firmware message (BRINGUP §8, KC).

**The A8X-specific difference with the best fit is in our 3D microsequence, not in a missing host step (code, capture, inferred).**
- Apple's 19H394 3D wait list (pf-1 t4 rows 3-4) has `{0xf, 3D object + 0x724}` and `0x14` right after `{0x138204, 0x10}`.
- Orchard's A8 list `t7000_3d_wait` (P:6369-6373) has them too, and that is the path that closes and re-attaches after renders.
- The A9 list `s8003_3d_wait` (P:2508-2514), which `t7001_submit_frag` uses through `s8003_job_write` (P:2585; 0014 line 105), has neither. Neither does the module's `f3_3dwait`, and the module always rearmed after a 3D.
- Op 0xf's operand is the 3D engine block (object 0x48). Its +0x734 busy word and +0x77c flag are what the watchdog and the DM0 gate read.
- A render completes without the op, because the stamp is written. What it leaves in the firmware's 3D state afterwards is unknown.

**The rest of the list:**
- **TAKEN (list +0x60):**
  - On the A9, `s8003_pm_feedback` sets it (P:2739) before the next TA.
  - On the A8X it is 1 only from the build (P:6070). `t7000_pm_feedback` returns before the store when `a8_pm_grow` is off (P:6505-6515), and runs only at the next TA of the same VM (P:6120).
  - It is unlikely to be the cause: TA-only boots leave the same state, and the DC kept working there (capture, inferred).
- **A9 write-back sets** (`wb_sets`, `set_geom`/`set_frag`, `pm_last`/`pm_prev`, `clean`, `td_seq`): host-only bookkeeping for eviction, touch and CMD_PM decisions. The firmware reads no word of it, so it cannot block the DC (code).
- **Events:** drained (P:1357-1413), with nothing owed back (code, orchard).
- **Stats and trace:** discarded every drain (P:1410-1412).
- **LOG lanes 1-3:** never posted. The warn-once (P:1372-1383) did not fire (capture).
- **Scene-done words:** PM control +0x00 goes 0 → 1, and S +0xbc becomes 0x11. These are firmware writes that nothing waits on. They matter only for a second render in the same VM (capture, code).
- **PM unload / pm_id:**
  - pm_id is the slot (P:6144-6146; the A8 uses slot - 1, P:5671-5674).
  - The firmware saves the evicted set only at the next job that names another id (orchard).
  - So this is not the -110: the wedge comes before any run-2 job (inferred).
- **Park VM contents:**
  - The A8X park VM maps only the hardware objects (`t7000_vm_map`, P:5223-5236). It lacks the PM stack 0x1f0400000 and the aux area 0x1f0000000, which the A9's park VM would cover (P:1962-1969, P:2074-2080).
  - It is a suspect only if the type-3 handler forces a deferred 3D-side PM write-back through that slot (unknown). No MMU fault was seen, and the A8 has the same layout and works.
- **Retirement:**
  - The A8X counts a job done at the finish stamp only (P:5264). The A9 also waits for the mirror stamp and the watermarks (P:1700-1724).
  - The A7 precedent (P:5345-5358): a finish stamp without its mirror stamp meant the firmware never finished retiring, and doorbells did not help. The mirror stamp is therefore the observable.
- **Fender / power:**
  - The governor is pinned (P:911-936), CONTROL +0x20 (the A9 park veto) is never written, and runtime PM is on. So no park is expected.
  - The doorbell (P:5165-5210) would log "doorbell not rung" if it found state 0 (code, orchard, inferred).
- **Smaller A8X differences**, each cheap to test:
  - PLATFORM +0x254 (lockup checker) is off: the A8 sets it (P:4064), the 19H394 list (P:4119-4126) does not.
  - `.touch` is off (P:7476 is the A9's).
  - The A9 list leaves 0x8388 = 1 behind (P:2512-2513).

### 2. One thread, and where to see that it is blocked (t2)

**Yes: effectively one META thread serves every ring (fwdis, capture).**
- Thread 0 runs the idle loop. On an MTS wake it runs the DM pass: it reads all four producers, then takes **the DC ring first** (0x10001cfc), then TA. Job microsequences also run on thread 0.
- Thread 1 starts only from the command-stream interpreter, gated on INIT bytes +0x498/+0x49a, which the series never writes. It was never seen running (run 70: 0xb38 = 0xb48 = 0).
- Event waits such as 0x201 are cooperative. The runner context records the awaited mask (+0xc) and the loop goes on (g2ctx, lockup record).
- Register polls block the thread. Batch PP Q0 never reached its wait, and the PC word stayed at its base.
- A timer wake does not run the DM pass. Only an MTS trigger does.

**So the 3D's end can stop the DC ring in three ways, and each shows in different words (inferred):**
- **(a) The thread is blocked after the finish stamp.**
  - Where it could block: in op 0x26's remaining work (record, pm, 1), in the retirement, or in a 3D-side PM write-back. Every poll of the wait list comes before 0x26, so the stamp shows the list itself completed.
  - What shows it: nothing at all runs. The 3D mirror stamp (root 0x24000 + 0x1840) stays 0 while the finish stamp (+0x1844) is 1. The 3D block +0x734 is non-zero. RGX 0xb08 is not rezeroed after a kick, and 0xb10 stays 0x10.
- **(b) The DM0 gate refuses while the loop is alive.**
  - The gate needs four things:
    - POLICY +8 ≤ 1 (object 0x4a; it is 0 at build, P:1045 and P:934);
    - lockup block 0x4b word 0 = 0;
    - 0x1000374c's words all 0: TA 0x47 +0x830, 3D 0x48 +0x77c, CL 0x49 +0x75c;
    - priv +0x170 bit 1 clear (core memory, not visible to the host).
  - What shows it: 0xb08 returns to 0 after a kick, while DC and TA both stay untaken and nothing visible is written.
- **(c) Only the type-3 slot handler waits**, for example on an MMU invalidate or on that slot's live 3D/PM state.
  - What shows it: a DC NONE is taken (CONTROL +0x1024 counts up) but the slot load is not.
  - TAG_SEEN[slot] tells where it stopped. Still the old tag 0x00400000 means the handler never ran. The new tag 0x00500000 means it ran and stalls later; then read BIF 0x12a0/0x12d0/0x1358 and SLC 0x3818/0x3820.

**EVENT_STATUS:**
- The A9 list polls ZLS_FINISHED (0x4000) itself and clears it through EVENT_CLEAR 0x138 before the finish op, and does the same for END_MACROTILE 0x10.
- A leftover 0x4000 or 0x10 would be odd. A leftover 0x8 (PIXELBE_END_RENDER) or 0x100 (PM_3D_MEM_FREE) would point at an unfinished 3D end (upstream names; inferred).

**Read nothing new before checking what the reports already print.**
- `t7000_report_hang` (P:6984-7020) prints stamps, work rings, Fender, the TA block +0x728/+0x828.., the PM control and list, and R0+0x348.
- It does **not** print the DC ring. `s8003_report_hang` (P:3145-3170) does, but the A8X variant uses `t7000_report_hang` (P:7651).

### 3. The cheapest diagnostic and the separator (t3)

**Captures first (one boot, ranks 1-2).**
- **Rank 1: no boot.** Confirm from the C3 dmesg timestamps that the first -110 was run 1's park.
- **Rank 2: dump at the DC timeout.** Print every word of t2 in `s8003_slots_load`'s error path (P:1850-1851): the DC control and the pending entry, TAG_HOST/TAG_SEEN/MMU_ROOT of the slot, both stamps and the watermarks of all three channels, objects 0x47/0x48/0x49 +0x700..+0x840, 0x4b, POLICY +0..+0x3c, CONTROL +0x20/+0x1020/+0x1024, the slot's PM control/S/list, and the ring controls. Then, through `t7000_r0_gate`: RGX 0x8, 0x130, 0x348, 0xb08, 0xb10, 0xb20, 0x8238, 0x8388 and the BIF/SLC status registers.
- **Take the same dump twice more as healthy references:** right after run 1's 3D retires (in `t7000_job_retired` for FRAG), and after a TA-only run.

**The separator: rank 3, Apple's op 0xf.**
- **Change:** in the A8X 3D microsequence, insert `0xf, <3D channel object> + 0x724, 0x14` after `{0x201}, {0x138204, 0x10}`. That makes 87 words, which fits the 0x180-byte slot.
- **Runs 2 and 3 pass:** the 19H394 firmware needs op 0xf to end the 3D. The wedge is firmware state left open by our list, and no host acknowledgement is owed.
- **No change:** the op is not the cause. Go on with ranks 4-9.
- **Order in the boot:** because the wedge lasts until reboot, run the variant expected to pass first and the control last.

**The other separators, cheapest first:**
- **Rank 4, DC NONE before the park.** NONE taken but the park stalls: only the type-3 handler stalls. NONE not taken: the DM0 pass is dead.
- **Rank 5, a second render in the same VM** (two SUBMIT_JOBS of TA + 3D with a wait in between).
  - Don't put TA, 3D, TA, 3D in one ioctl. `t7001_submit_geom` rebuilds the PM set while the scene is still open (P:6122-6127).
  - The second pair passes: the rings and the DM0 pass are alive, so the wedge is DC-type-3 specific.
  - The second TA is refused at publish (P:5278-5293): the DM0 pass is dead after any 3D.
- **Rank 6, liveness and a re-poke after the timeout.** Write RGX 0xb08 = 2 and ring DM0 again.
  - The consumer moves: the trigger was lost (host side).
  - 0xb08 goes back to 0 but the consumer is stuck: the loop runs and refuses (gate) or the handler declines.
  - 0xb08 stays 2: thread 0 is blocked, i.e. stuck in the 3D's end or in a handler poll.
- **Rank 7, list +0x60 = 1 by hand before the park.** The park is taken: the host owes the feedback ack.
- **Rank 8, PLATFORM +0x254 = 1.** A type-4 record naming the 3D after a good render means the firmware still counts the 3D busy.
- **Rank 9, skip the park.** Run 2 works: only a DC on the slot whose 3D/PM state is still live stalls.
- **Ranks 10-11:** reset 0x8388 to 0, and `.touch` on the A8X.
- **Rank 12:** a reset or runtime-PM cycle between processes is a workaround, not a separator.

**One boot can carry ranks 2, 4 and 6** (dump, NONE probe, re-poke) with rank 3 behind a module parameter. Order: op 0xf on for run 1 and run 2; if that passes, a run with it off goes last.

### 4. EVENT_PIXEL_PDS_INFO, 0xfd8 and the partition words (t4)

**The field layout is the one Mesa's `cr.xml` documents** (code, verified):
- const_size, bits 0-4, in 128-bit words (4 dwords); 0 skips the task;
- temp_stride, bits 5-8, in 128-bit words;
- usc_sr_size, bits 9-14, in 4x128 bit = 16 dwords; 0 skips the task;
- bits 15-31 are not in the XML.

**The A8X counts only usc_sr_size at twice the documented unit.**
- 0x202 and 0x204 stall; 0x402 renders (capture: batch PX and stage C3).
- const_size is counted as documented: 0x402 keeps 2.
- BGRND3's usc_sharedsize works undoubled (capture).

**"Double bits 9 and up" is more than one data point, but only as a rule for the usc_sr_size field.** (orchard, capture, inferred)
- **It is Apple's A9-family rule:** usc_sr_size = 2 × ceil(D / 16), where D is the common-store dwords the end-of-tile program fills.
- **Apple's A9 captures follow it:** 0x402, 0x402 and 0x802 for 1, 2 and 4 targets (Mesa's `g5p_mrt_programs.h`). The A10 writes 0x402.
- **The A8X has only one data point,** at one target with D = 4.
- **Which hardware reading is true is unknown:** bit 9 ignored, or 8-dword units on a 16-dword granule. Both give the same rule. The rule rules out a plain 8-dword unit, because 0x202 would then cover 4 dwords.

**The kernel's transform is right only for an A8-form input with bits 15 and up at 0** (code, inferred).
- **Patch 0014's expression:** `(v & 0x1ff) | ((v & ~0x1ff) << 1)`.
- **Where it is exact:** for Mesa's A8 word `ceil((8n−1)/16) << 9 | 2` it yields Mesa's A9 word for every n.
- **Where it goes wrong:**
  - it doubles an A9-form input again: the module defaults' 0x402 would become 0x802;
  - it shifts the undocumented bits 15-31.
- **Better:** emit the A8X value from Mesa (the A9 formula) and pass it through. If the kernel keeps the transform, limit it to bits 9-14 (t4 gives the form).
- **The replay feeds the right input:** g5i's `td_block32[7]` = 0x202.

**Other widths and target counts:**
- **+0x628:** const_size stays ceil(data / 4), which is 2 for every target count in Apple's A9 captures. usc_sr_size follows the rule above.
  - With the A9's block size (8n − 1 dwords), 1-2 targets give 0x402, 3-4 give 0x802, 5-6 give 0xc02 and 7-8 give 0x1002.
  - The A8/A8X multi-target EOT layout is **unknown**, because Mesa's A8 path refuses several targets. So D for MRT is unknown.
- **+0xfd8:**
  - At width 2 and 1x, 1-5 render and 0 and 8 stall; 6 and 7 are untested (capture: PH, PF2, PG).
  - The kext's (f + 1) >> 1 gives 4 at width 2 (fwdis, request 62). Its f for width 4/8 is **unknown**.
  - Proposed (inferred): half Orchard's A9 count, max(1, 0x2000 / (width << 10 or 11 at 4x)): 4/2/1 at 1x and 2/1/1 at 4x. 1 is the safe floor.
- **0x4070 (+0x3c4):** for width 4/8 its width field (bits 0-1) must be 1/2 (code: cr.xml). The kext's formula is in t4. The A9's fixed 0x408 encodes width 2 only.
- **The partition words (0x3c3): a new finding** (code, fwdis).
  - On the 19H394 loader, 0xe080[0..7] is record +0x118..+0x150, and 0xe020[6..7] is +0x108/+0x110.
  - Orchard's `s8003_fill_3d` writes the A9's six partition slots at +0x108..+0x130, and zls[5] at +0x138.
  - So stage C3's record ran with:
    - 0xe020[6..7] = 0x3c3;
    - 0xe080[0..3] = 0x3c3;
    - 0xe080[4] = zls[5] (0);
    - 0xe080[5..7] = 0.
  - It rendered, which fits PF2/PG: the 0xe080 value does not matter at width 2.
  - **The rule for every width:** Apple's kext form, 0 outside partition mode. t7001_fill_3d should zero +0x108..+0x150.
  - Later, zls[5] must move off +0x138 before depth/stencil stores are used. Its A8X slot is **unknown**.

**Ranked steps (Q4):**
1. **Patch t7001_fill_3d: zero record +0x108..+0x150** (10 qwords), then re-run clear.rpl.
   - Expect it to render.
   - A stall would mean the A8X needs 0x3c3 in 0xe080[0..3], against PF2.
2. **Module, g5i, W+0x3bc = 0x802** (blob td_block32[7]):
   - renders: an MRT-sized over-allocation is harmless;
   - stalls: the field must be exact.
3. **Module, W+0x3bc = 0x602:**
   - renders: bit 9 is ignored or rounded;
   - stalls: the field counts 8-dword units and odd values are invalid.
4. **Module, W+0x3c8 (blob GFX header +0x88) = 6, then 7:** this finds the 0xfd8 threshold.
5. **Wider output (width 4, two targets):** blocked until an A8-form MRT end-of-tile program exists.

### 5. Relocating the triangle's VDM page (t5)

**The stream decodes completely with Mesa's `vdm.xml` and `ppp.xml`** (code; the decode was checked by walking the stream in Python):

| Offset | Block |
|---|---|
| +0x000 | VDM_STATE (code base 0x1420, output size 4, sizes 0x1082) |
| +0x010 | PPP varying |
| +0x018 | VDM_STATE (data base 0x1400) |
| +0x020 | PPP PDS pointers |
| +0x028 | uniform data |
| +0x030 | OUTPUT_SEL |
| +0x038 | ISP words |
| +0x040 | region clip + viewport |
| +0x048 | WCLAMP + PPP_CTRL |
| +0x050 | ISPDBSC |
| +0x058 | stream out |
| +0x060 | INDEX_LIST (3 auto indices, no index buffer) |
| +0x070 | PPP terminate |
| +0x078 | STREAM_TERMINATE |

**Only the 10 PPP_STATE pairs hold device addresses in this page** (code, capture).
- Each address's MSB (bits 39:32) is PPP_STATE0 bits 7:0. PPP_STATE1 holds bits 31:2.
- The relocation to 0x1_00231000 is: **+0x10 0x400→0x401, +0x20 0x600→0x601, +0x28 0x200→0x201, +0x30 0x200→0x201, +0x38 0x600→0x601, +0x40 0x900→0x901, +0x48 0x300→0x301, +0x50 0x200→0x201, +0x58 0x400→0x401, +0x70 0x300→0x301.** Every PPP_STATE1 is unchanged.
- **Nothing else in the page moves.**
  - VDM_STATE2/3 (+0x01c, +0x004) and every PDS pointer in the PPP blocks (+0x114, +0x118, +0x124, +0x134, +0x1cc) are 28-bit offsets from the PDS execution base 0x3_00000000. They have no MSB, and the programs page stays where it is.
  - INDEX_LIST0's low byte is an index-buffer MSB, but index_addr_present is 0, so it is ignored.

**The individual words the request asked about:**
- **`0x00210000` at +0x1a0 is a STATE_HEADER, not an address.** It is pres_wclamp (bit 16) | pres_ppp_ctrl (bit 21), and it heads the block {WCLAMP, PPP_CTRL 0x6a0}. It equals the module's region-header VA only by coincidence (code). Do not relocate it.
- **The viewport words are f32 values, not addresses:** +0x17c..+0x188 = 16.0, +0x18c = 0, +0x190 = 1.0. So are REGION_CLIP0/1 (0x80000000 / 0).
- **+0x800 is not vertex data.** It is the terminate block's header `0x02000000` (pres_terminate); +0x804 TERMINATE0 = 0 and +0x808 TERMINATE1 = 0 follow. This agrees with request 96.
- **There is no vertex data anywhere** (code, capture).
  - The fetch PDS (programs +0x400/+0x420) is a DOUTW of PDS temp 0 into the USC (`f0024001`, control `0x80000000`), then a DOUTU to 0x1500. It does no DMA and holds no vertex-buffer address.
  - The USC computes the positions from the vertex index (g5w.py).
  - The floats at programs +0xc00 are leftovers that nothing references.

**The programs page has absolute addresses, and one of them breaks under Orchard:**
- **These stay, because the programs page does not move:** 0x3_00001080 (+0x060/+0x064), 0x3_00001100 (+0x0c0/+0x0c4) and 0x3_00001460 (+0x440/+0x444). Each DOUTD source's MSB is the low byte of its second dword.
- **These must move, as in the clear:** the EOT target u64 at +0x100/+0x104, 0x240000 → 0x1_003a0000.
- **The vertex USC's marker store must move.** It writes 0x600D7E50 + i to the absolute VA 0x0_00203FC0 + 4i.
  - The low half comes from `mov_imm(r2, 0x203FC0)` at +0x50e..+0x519. The high half comes from `mov_imm(r3, 0)`, whose immediate sits in the word at **+0x528 = 0x01200101**.
  - Orchard's VM maps nothing below 0x1_00000000 (stage README), so as built the triangle's first vertex task should fault (inferred).
  - **The fix:** +0x528 → **0x01200103** (r3 = 1; the encoding is the `mov_imm(r1, 1)` that runs at +0x54e), plus a 4 KiB BO at **0x1_00203000**.
  - The marker words then double as a "the vertex shader ran" readback.

**What the DRM client must patch at submit time: nothing.** The runner binds every BO at the VA the replay names, so every patch is static and belongs in the generator (a gen_j81_tri_rpl.py on the clear's pattern). It should:
- assert the 61-word non-zero set;
- apply the 10 PPP_STATE0 bytes, programs +0x100/+0x104 and +0x528;
- add the marker BO.

The kernel relocates nothing. The TA record gets vdm_ctrl_stream_base 0x1_00231000 from the command, as in C2/C3. A real Mesa client packs the full 40-bit addresses (`addrmsb`) itself (code).

**Ranked steps (Q5):**
1. **tri.rpl from g5i.gfx with the t5 patches,** as the first 3D job of a fresh boot (because of the post-3D wedge in questions 1-3).
   - **Expected (capture PF2/PG):** 904 dwords of 0xff0000ff and 120 of 0xff00ff00 in the twiddled target, and FAULT_LINES 0.
   - **The runner's record-8 check** (all N dwords equal one value) cannot express this. Check the word count per value, or dump the BO.
2. **If an MMU fault names 0x0_00203fc0:** the +0x528 patch is missing.
3. **If it faults at VA 0:** the scissor/depth-bias tables are being read. Bind zeroed pools (Mesa: 0x4000 and 0x3000 bytes) through isp_scissor_base/isp_dbias_base.
4. **Dump the marker BO** at 0x1_00203FC0: 0x600D7E50, 0x600D7E51, 0x600D7E52 prove the vertex task ran.

## Reviewer notes (merge, 2026-12-03)

- **Our private disassemblies are gone.** The firmware and kext decodes (`agx.dis`, `cm.dis`, `s0.dis`, `ld3d.txt`) and the META disassembler build had been in this session's /tmp scratch directory. The macOS daily /tmp cleaner deleted them, because they were not accessed for three days. The kernelcache remains.
  - So part A decoded no new firmware code. Its firmware claims rest on earlier results, which quote addresses and offsets.
  - To regenerate the decodes, keep them somewhere durable and private (not in /tmp).
- **Two findings that touch patch 0014, from part B:**
  - **The doubling should change bits 9–14 only.** Doubling the whole word is exact only for an input in Mesa's A8 form. It doubles an A9-form input a second time and shifts bits 15–31.
  - **`s8003_fill_3d` writes the A9's six partition words at record +0x108..+0x130.** On the A8X loader those land in 0xe020[6..7] and 0xe080[0..3], and zls[5] lands in 0xe080[4]. Zero +0x108..+0x150.
- **How the two parts meet:**
  - **Part A's lead.** The A8 and Apple wait lists contain `{0xf, 3D object+0x724}` and `0x14`; ours lacks them.
  - **Overlap with earlier results.** The same omission was flagged in requests 71 and 73 as "the next stall once 0x201 passes". It now matters for the second job, not the first.

## Not verified / unknown

### Questions 1–3

- **What ops 0xf and 0x14 do, and what the type-3 DC handler waits on.** The firmware and kext decodes were not available in this session. Op 0xf is a lead from Apple's 19H394 list and Orchard's A8 list, not a decoded effect.
- **Whether the -110 was run 1's park or run 2's attach.** It is inferred from the 3 s timeout and run 2's ~2 ms time; the dmesg timestamps decide it.
- **Who sets the 3D block's +0x77c flag**, and whether the lockup checker runs with PLATFORM +0x254 = 0.
- **The healthy post-render values** of the 3D block +0x734/+0x77c, the mirror stamp, EVENT_STATUS, list +0x60, 0xb08 and 0xb10. None was ever read after a completed 3D without a rearm.
- **The driver-side address of the DM runner contexts.** The module reads them at heap 0x177c8 + n·0x2e8.
- **The 0xb08 write (rank 6)** was proposed earlier (request 23 L1) but never run.
- **The BIF/SLC register meanings** on the A8X are taken from upstream Rogue names.
- **"live vm_ctxs 2" after the failure:** which second VM state is still alive (besides the park VM) is not explained by the code read here.

### Questions 4–5

- **The A8X's reading of usc_sr_size:** bit 9 ignored, or 8-dword units with a 16-dword granule.
- **temp_stride's unit on the A8X.**
- **The A8/A8X multi-target end-of-tile layout,** and so D for MRT.
- **The A8X 0xfd8 value** for width 4/8 and 4x, the 6/7 threshold at width 2, and any dependence on target size.
- **The kext's f and s per width and sample mode,** beyond width 2 at 1x.
- **The names of RGX 0xe020 and 0xfd8,** and the A8X record slot for Orchard's zls[5].
- **Whether Orchard's A8X VM really faults at 0x0_00203FC0.** Inferred from "heaps start at 0x1_00000000"; whether a sink page exists is unknown.
- **Whether 0x1_00203000 is free in the general heap** (the runner's `info` prints the heap ranges).
- **Whether the TA fetches the scissor/depth-bias tables** with scenable = dbenable = 0.
- **The triangle has never run through the DRM path.** Every t5 relocation except the PPP_STATE0 MSB form (capture, request 45 and stage C2/C3) comes from the decode only.

## Files

- `t1-post-render-host-duties.tsv`.
- `t2-firmware-state-to-read.tsv`.
- `t3-wedge-diagnostics.tsv`.
- `t4-pds-info-rule.tsv`.
- `t5-vdm-page-addresses.tsv`.
- `SHA256SUMS`.
