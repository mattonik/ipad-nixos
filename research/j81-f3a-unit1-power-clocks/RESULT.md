# Request 77 result: no per-unit clock or power control is left off in our boot; the only per-phantom controls are reset bits, and every writer releases them. Probe unit 1 with mask 0x1e next.

Offline only. Nothing touched the hardware.

## Sources

- **Upstream `pvr_rogue_cr_defs.h`:** CLK_CTRL 0x0000, CLK_STATUS 0x0008, SOFT_RESET 0x0100, SOFT_RESET2 0x0108, SIDEKICK_IDLE 0x03c8, ISP_CTL 0x0f38, ISP_STATUS 0x1038, CLK_CTRL2 0xd200, CLK_STATUS2 0xd208, CLK_XTPLUS 0x0080/0x0088, and the indirect selects.
- **Our notes:**
  - research log `2026-11-28-j81-library-battery.md` (batches CK, CK2, CW, PP);
  - batch checks LD, MT and PP;
  - `2026-11-30-j81-ipados-3d-capture-findings.md`;
  - `research/j81-f3a-configram-1`, `j81-fender-store-hang-5`, `j81-f3a-3dpm-1` t3, `j81-f3a-minim-1`;
  - `2026-11-18-j81-gfx-state-word-comparison.md`.
- **Orchard docs:** `a8x/*.md`, `POWER.md` (A8), `A8X.md`, `a10/FENDER.md`.
- **Orchard driver 9d08503bd9:** `pvr_apple_s8003.c` (Fender core word, the A9 0x2010/0x2014 boot words, and the SOFT_RESET constants).
- **Our module** `j81-gpu.c` (peek list, ConfigRAM list, g3clk/g3clkw) and `j81_f3a_build.py`.
- **19H394 decodes:**
  - `agx.dis`: the hw start at 0xfffffff006690bbc..0x6690cec, the SOFT_RESET release at 0xfffffff006690328, and every register-write helper call (vtable +0x1e0/+0x1e8);
  - `s0.dis` and `cm.dis`: scans of every RGX access built on the base `[A1GbP+#36]`;
  - the raw seg0 image (`priv/region22/10000000.bin`), for one data word.

## Tags

- **code**: upstream, Orchard, our source, kext disassembly.
- **fwdis**: our META firmware decodes. seg0 addresses are those of our expanded listing `s0.dis`, as in earlier results. The decoder leaves some instructions UNKNOWN, and a scan can miss an access hidden in one of them.
- **orchard**.
- **capture**: our batches.
- **inferred**.
- **unknown**.

## 1. Which clock fields cover which unit, and what our values mean (t1)

**Decode of CLK_CTRL (lo 0x2a2aaaaa, hi 0xa02aaa00), field by field with the upstream layout (code; capture):**
- Every implemented field is **AUTO (2)**: ISP, TSP, TE, GPP, PM, VDM, PDS, UVS, SLC, TLA, USC, TPU, MCU_L0, TPU_MCU_DEMUX, BIF, BIF_SIDEKICK, SIDEKICK, CDM, MCU_L1, PBE, USCS, IPP and BIF_TEXAS.
- **No field is ON.**
- **Only FB_TLCACHE, FBDC and FBC (bits 54..59) are OFF (0).** They are absent on this core (capture; inferred):
  - OR-ing AUTO into them did not read back (CK2);
  - their CLK_STATUS bits 27..29 never set, even in the compute burst that read 0xc7f077ff.
- **Bits 22..23, 30..31 and 32..39 are not fields upstream.** The value has no bit outside MASKFULL.
- **A correction to the research log:** hi bits 0..7 are not "MCU_FBTC and neighbours". Upstream puts MCU_FBTC in CLK_CTRL2 bits 11:10 and CLK_STATUS bit 32 (code).

**There is no per-cluster or per-phantom clock field anywhere upstream** (code):
- One ISP field and one PBE field cover both raster units and both pixel back ends.
- The same holds for one USC field and one TPU field across all clusters.
- CLK_STATUS also has a single ISP bit. Whether RASTERISATION_INDIRECT banks it is **unknown**.
- VCE and ZLS have no clock field. VCE has only a SOFT_RESET bit (57), which is XE-only upstream. ZLS sits inside ISP (inferred).

**The CLK_STATUS values (code; capture):**

| value | running | reading |
|---|---|---|
| 0x00600000 | bit 21 BIF_SIDEKICK, bit 22 SIDEKICK | idle GPU, host/META side awake |
| 0x00600100 | the two above, plus bit 8 SLC | SLC clocked (after the TA) |
| 0x00600001 | the two above, plus bit 0 ISP | ISP clocked |
| 0x00600101 | the two above, plus ISP and SLC | ISP and SLC clocked |

- TSP, PDS, USC and PBE are never running at the stall.
- These bits do work on this core: the compute burst showed TSP, USC and PBE set.
- So the 3D stall is "an ISP clocked, nothing downstream" (capture).
- Which raster unit's ISP is clocked is **unknown**.

**SIDEKICK_IDLE 0x6a / 0x7a (code; capture):**
- **Idle:** HOSTIF, TLA, MMU and FB_CDC.
- **Busy:** SOCIF (the host is reading, inferred) and GARTEN (META running, inferred).
- **BIF128 alternates:** busy in 0x6a, idle in 0x7a. That is intermittent memory traffic (inferred).
- No page walk is in flight.

**CLK_CTRL2 (0xd200), CLK_STATUS2 (0xd208) and CLK_XTPLUS (0x80/0x88)** are newer-core registers with no per-cluster field. Nobody writes them: not the kext, not the ConfigRAM list, not the firmware. Whether they exist on this core is **unknown**; probably not (inferred).

**Nobody writes CLK_CTRL either** (code; fwdis):
- The ConfigRAM list has no CLK_CTRL entry.
- The kext's register-write helper is called only for 0x100, 0xbf8 and 0x3800 (plus BIF_CAT_BASE0 through accel +0x740).
- The firmware reads offset 0 only as a read-back fence, e.g. at 0x1001f2ac and 0x1001f55c.
- So both boots run the hardware default (inferred). The iPadOS value was never read; the probe's first register read never completed.

## 2. Is a per-cluster or per-phantom domain left off in our boot? (t2)

**Not that we can find.**

**PMGR has one GPU domain (code; capture):**
- The SGX node's clock-gates and power-gates each hold only 0x7c (PS_GFX 0x20e020320). The GFX record has no parent domains.
- Every PMGR word we can compare matches iPadOS: PS_GFX 0x3ff, dwi on, MiscACG 1, PLL1/PLL4 0x40480348/0x48480348, TVM, MCC bit 31, page 5 bit 30, perf 0x80110100, voltage 0x164.
- No cluster or group domain exists at the PMGR level.

**Inside the GPU, the per-phantom controls are reset bits only:** SOFT_RESET PHANTOM0/1 (bits 46/47), DUST_A..H and BERNADO0/1 (code). Every writer releases them:
- **Apple's ConfigRAM list, identical in ours (code; capture):**
  - 0x00e7fffffffffc1d asserts everything except SYSARB. That is upstream MASKFULL minus bit 5, which supports the upstream layout on this core (inferred).
  - 0x00e7fe071ffffc1d releases the dusts and RASCAL.
  - 0x1_00000000 releases everything but GARTEN, so both phantoms leave reset here.
  - 0 releases GARTEN.
- **The firmware's own init pulse, seg0 0x100194dc, called first by 0x1000502c on the boot path (fwdis):**
  - it writes 0x00e7fdf8_e39efc1d, which includes PHANTOM0/1, DUST_A..H, ISP, TSP and PBE but leaves BIF, SLC, MMU and GARTEN alone;
  - then 0x00e7fc00_039efc1d;
  - then 0.
- **The firmware's CDM pulse, 0x1001ed40 (fwdis):** 0x8000 (CDM), then 0.
- **The kext's non-ConfigRAM release, 0xfffffff006690358 (code):** SOFT_RESET = 0. In ConfigRAM mode it calls Fender vtable +0x60 with 0 instead (code). That this is the core-word store is inferred.
- **No other SOFT_RESET or SOFT_RESET2 writer was found** (fwdis; code).
- **SOFT_RESET read 0 before the firmware ran** (DWI-FOLLOWUP). It has **never been read at the stall**.

**The firmware hard-codes two raster units (fwdis):**
- seg0 0x1001a098 (called from 0x10000a90) fills the hardware-config struct `[A1GbP+0x78]` = 0x10016358. The struct is zero in the image.
- Its +4 = 2 is the loop bound of the firmware's own pipe polls:
  - 0x10018bd0 sets 0x8238 = n and polls 0x1040 for mask 8;
  - 0x10018c4c sets 0x8238 = n and polls 0x1040 for mask 0x1f.
- +0, +8, +12 and +16 = 8, which matches 8 clusters (inferred).
- Nothing in our blob can make the firmware think there is one unit.

**Other per-group selects, all from the same firmware in both boots (fwdis):**
- BLACKPEARL 0x8388 selects the per-group occlusion base 0xfc0 in the 3D loader.
- An unnamed select 0x8200 writes 0x720 = 0x15 for both instances at init (0x1001a1f4).

**What is not settled (unknown):**
- **SOFT_RESET at the stall.**
- **Fender +0x2010 / +0x2014.** Orchard's A9 path writes 0xbf and 0x233 there ("meaning not known"). Its A8 path and the A8X kext never write them (code: no such store or constant found).
- **Which raster unit's ISP is clocked.**

ISP_CTL PIPE_ENABLE differs (ours PIPE_ONE, Apple PIPE_EIGHT), but Apple's value was tested in batch ZK with no change (capture).

## 3. Ranked experiments (t3)

**Reads and firmware polls first:**
1. **Unit 1, 0x1040, mask 0x1e, value 0x1e.** This is the power/clock/reset discriminator. Unit 0 sets bits 1..4 right after the kick, so a powered, clocked and released unit 1 should too. If unit 1 blocks here, group-1 power, clock or reset is back in play.
2. **The PP2 polls (prepared):** unit 1 mask 1, then mask 0x1f.
3. **SOFT_RESET 0x100/0x104 at the stall** (peek list, read-only). Bits 46/47, or hi bits 3..8, would show a held phantom or dust.
4. **ISP_STATUS 0x1038 per unit:** ACTIVE (mask 2), then EOR (mask 1).
5. **CLK_STATUS_hi, MARS_IDLE and SLC_IDLE at the stall.**
6. **Fender +0x2010, +0x2014, +0x20000, +0x1000 and +0x8 at the stall** (host reads).
7. **Compute with cluster mask 0x0f, then 0xf0** (record field). This tells whether group 1's USC clusters run at all.

**Writes, only after the reads:**
1. **A CLK_CTRL control write that can actually show writability:** PBE AUTO to ON, hi 0xa026aa00, with read-back. CK2 only tried the absent fields, so its no-op proves nothing.
2. **If it takes:** force ISP and TSP ON (lo 0x2a2aaaa5) and PBE ON before the kick, to rule clock gating out at the behaviour level.
3. **The A9 Fender boot words,** only if read 6 shows a cluster-mask pattern.
4. **A phantom SOFT_RESET pulse is not recommended** unless read 3 shows a held phantom.

**Not verified:**
- the iPadOS CLK_CTRL, CLK_STATUS and SOFT_RESET values (never read);
- the meaning of 0x1040, 0x8200/0x720 and Fender +0x2010/+0x2014;
- whether CLK_STATUS is banked by 0x8238;
- that Fender vtable +0x60 is the +0x20000 store.
