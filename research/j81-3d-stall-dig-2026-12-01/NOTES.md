# J81 3D stall: what the evidence now says, and the one read nobody has done (2026-12-01)

Offline only. Sources:
- our 19H394 kernelcache (AGXG4G) and firmware decode (private; addresses and offsets only);
- the upstream `pvr_rogue_cr_defs.h` (request 15's context);
- Orchard Linux `9d08503bd9` (A8 `t7000_*` and A9 `s8003_*`);
- the battery log through batch UW2.

## What the hardware has told us

1. **The ISP starts and never hands anything on** (batch CK).
   - At the stall CLK_STATUS = `0x00600001`/`0x00600101`: **ISP_RUNNING = 1**, while TSP, USC, PDS, PBE, TE and IPP are all gated.
   - SIDEKICK_IDLE shows the MMU idle.
   - CLK_CTRL has ISP/TSP/PBE on AUTO; the only OFF fields (FB caches) are not host-writable (CK2).
   - **So the stall is inside the ISP**, before any pixel task is issued. It is not a missing kick, not clock gating of the pixel units, and not a translation in flight.
2. **Every record-word experiment was null:**
   - Apple's pixel words;
   - the table bases;
   - the uncached window;
   - the head words;
   - all four together with the triangle.
3. **The firmware side is accounted for** (requests 65–68):
   - the kick (`0xf00` = 1) is written;
   - the start op's pointer arguments and its branch path match the kext's;
   - the wait we park on (`0x201` → flag `0x8`) has only the hardware PIXELBE_END_RENDER as its producer.

## What the ISP needs, and what we have checked

The ISP reaches the scene through two routes.

**Route 1, PM page tables.** The 3D start's S-record load writes the PM catalogue registers `BIF_PM_CAT_BASE_VCE1`/`TE1`/`ALIST1` (`0x1268`/`0x1270`/`0x1280`; the TA side `0x1248`/`0x1250`/`0x1260`; upstream names), plus `0x1418`–`0x1428` and `0x278`/`0x2c8`/`0x2e0`.
- **The words our TA leaves in the S record are well-formed catalogue entries:** `{ADDR[39:12], VALID}`, `+0x10` = `0x8_0111b001` (the primitive-block tree V), `+0x30` = `0x8_01108001` (the control-stream tree C).
- **`+0x90`/`+0x98` (the ALIST source) we never write or read;** the firmware loads them.
- **The 3D side's PM control load** (`0x80009688`) reads control `+0x14`/`+0x18`/`+0x20`/`+0x24`/`+0x38`/`+0x3c` and builds `0x230` = pages | top << 22. It does not read `+0x34`, the page-size word where we write the A9's `0x4000` and Orchard's A8 writes `0x1000`.

**Route 2, the macrotile array and region headers.**
- **The macrotile array:** S record `+0xa8` → RGX `0xf20` (request 65).
- **The region headers:** our record's W+`0x20` is not read by the 3D start, and I found no other firmware writer of an ISP region base. `0xc38`, the TE's base, is written only by the TA loader and a TE init routine.
- **Orchard's working A8 driver refuses any job whose region headers are not Apple's mirrored ring** (resource flag `0x200000`: R bytes mapped twice back to back, 16 slices). Ours are one 4 KiB page, mapped once at VA `0x210000`.
- **The ISP's fetch pattern is unknown.** If it reads past that page (16 macrotiles × 80 dwords = 5120 bytes > 4096), it hits an unmapped VA.

**Checked and ruled out here:**
- **The fence buffer and hardware objects:** the library build line has E234 = 1 (`config +0x2f8` = `0x8_00010000`, four objects mapped in the one page catalogue the slots share) and ZPAGE = 1. This assumes the g2/g5 blobs use the same line; confirm with the blob header word `+40`.
- **The start op's `a10`:** the context switch ignores it.

## The one read nobody has done

**A fault would be invisible to us.**
- **The firmware owns MMU faults.** Bit 9 is in its event mask `0x83ec`; dispatcher source 4 clears `0x200` and calls `0x1001a264`. That handler reads RGX `0x1430`/`0x1438` (upstream `TEXAS_BIF_FAULT_BANK0_MMU_STATUS`/`REQ_STATUS`), writes `0x8200`, and returns.
- **So a fault on any ISP or pixel-side fetch never appears in EVENT_STATUS.**
- **We have only ever read EVENT_STATUS at the stall.** Batches P through UW2 read `0x130` and `0x2xx` PM words; none read the fault banks.

**What fits:**
- an ISP that is clocked and running with the MMU idle: a faulted request is retired, not in flight;
- no unit downstream ever clocked;
- the same symptom for empty and triangle scenes.

It is exactly how Orchard's A8 first triangle failed: "the firmware went silent".

**The test is no new code:** the existing read-only census steps `f3x1a`/`f3x1c`/`f3x1b` after `g2p` (batch FB, t1).
- **A set FAULT bit with an address and requester tag** names the VA to map (or the PM table entry that is wrong).
- **All clear** retires the hypothesis. Then the ISP is waiting, and `ISP_STATUS` (`0x1038`, upstream: EOR, ACTIVE) is the next read.

## Ranked

| Rank | What | Cost |
|---|---|---|
| 1 | **Batch FB:** fault banks at the stall (TEXAS `0x1430`/`0x1438`, BIF `0x12b0`–`0x12cc`/`0x12d0`, `0x1288`) | no code; runner steps only |
| 2 | Prove the skip-kick reached the record (read W+`0x878` back from RAM). Batch CK's skip shots still showed ISP_RUNNING = 1, so the kick happened and the skip test never ran; CK2 also found a blob flag bit that never reached the module. | one host-RAM read |
| 3 | If FB shows a fault in the region-header range: map the region headers as Apple's mirrored ring (two mappings of a power-of-two buffer of 16 slices) | module mapping change |
| 4 | Scene record S[1] (`control + 0x80 + 0xc0`), as Apple's kext and Orchard's A8 path use | a few lines |
| 5 | `ISP_STATUS` `0x1038` as the last read of a boot | unknown risk: a neighbour of `0x1040`, whose host read hung |
| 6 | PM control `+0x34` = `0x1000` (A8-family page size) and Orchard A8's `1`/`0x6000`/`0x2000` in the next three words | low, but the 3D load does not read `+0x34` |

## Files

`t1-batch-fb.tsv`: the five-shot batch, with what each read decides and its risk.
