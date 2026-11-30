# J81 3D stall: stop guessing record words; ask the GPU which unit is stuck, and capture ground truth from iPadOS

A proposal, not a request result (2026-11-30). Offline only. Nothing touched the hardware, and nothing was downloaded or run.

## Where we are

- **What works:** compute, the TA (the triangle is binned: control stream, PM page trees, region flag, primitive block), and the 3D start. The firmware passes every check and writes the ISP kick, RGX `0xf00` = 1 (request 65).
- **What doesn't:** no pixel task ever runs, and the end-of-render event (EVENT_STATUS bit 3, PIXELBE_END_RENDER, confirmed by the upstream `pvr_rogue_cr_defs.h`) never comes.
- **What the guessing has cost:** twelve shots of Apple's own A8X pixel words and table bases changed nothing (batches ZK and Z). Guessing one record word per boot has stopped converging.

## Two moves

### 1. Clock snapshot at the stall (next boot; t1, t2)

**Every unit the working paths use** (USC, PDS, CDM, VDM, TE, PM) has been shown to run. **Every unit only the pixel path uses** (ISP, TSP, PBE, IPP) is unverified.

| Register | What it shows | Read before? |
|---|---|---|
| CLK_STATUS `0x0008` | which units are clocked | only at idle (`0x00600000`, requests 26–27) |
| CLK_CTRL `0x0000`/`0x0004` | each unit's clock mode: OFF / ON / AUTO | never |
| SIDEKICK_IDLE `0x03c8` | MMU idle | never |

All three are on the module's existing `peek` allow-list, one register per write. **No module code is needed**; batch CK only adds `peek` steps, plus request 65's one-line skip-kick flag for CK3.

| Result | Meaning |
|---|---|
| ISP, TSP, PBE or IPP mode = OFF | the root cause: the firmware never enables them on our boot, or something we do disables them |
| ISP running at the stall | the ISP is stuck mid-render on a fetch (SIDEKICK_IDLE MMU = busy confirms a translation in flight) |
| ISP and PBE both idle | the ISP finished without launching work (tile/macrotile setup) |
| PBE running | the PBE is stuck and never ends the render |

### 2. Ground truth from iPadOS on this same iPad (t3)

**The tools mostly exist already:**
- our planned-panic and passive-hook KPF probes for the exact 19H394 kernel (`research/probes/j81-agx-postpower-panic`, `research/probes/j81-page5writer`);
- Orchard's J96 user-side `GPUCapture.app` method.

**I found the 19H394 AGXG4G 3D doorbell site:** the MTS `0xb00` = `0x11` store at `0xfffffff006690ffc`, with the RGX base at `[[x19+0x1a8]+0xd10]`.

| Stage | What | Gives |
|---|---|---|
| 1 | planned panic in place of the doorbell | Apple's CLK_CTRL, CLK_STATUS, SIDEKICK_IDLE and EVENT_STATUS, plus the doorbell's arguments |
| 2 | passive hook and logger | the real firmware-facing 3D record, microsequence, PM control, S record and region headers of iPadOS's first 3D jobs |
| 3 | GPUCapture.app (optional) | Apple's streams and programs for a 32×32 clear and one triangle |
| 4 | replay and bisect under Linux | the exact differing word; about 2^5 groups per six-shot boot |

**If even a full replay does not render,** the difference is outside the job: boot-time GPU state. Stage 1's clock words are already the first comparison.

## Recommended order

1. **Batch CK (Linux, one boot):** settles "which unit" and our clock modes.
2. **Stage 1 (iPadOS, one boot):** Apple's clock modes against ours. It is cheap and decisive if the clocks differ.
3. **Stage 2, then 4:** if the clocks match, the real record decides.

## Files

- `t1-clock-fields.tsv`: CLK_CTRL, CLK_STATUS and SIDEKICK_IDLE fields (upstream PowerVR header) and how to read each at the stall.
- `t2-batch-ck.tsv`: the six-shot Linux batch.
- `t3-ios-capture.md`: the iPadOS capture stages, hook sites, data handling and the replay/bisect plan.
- `SHA256SUMS`.
