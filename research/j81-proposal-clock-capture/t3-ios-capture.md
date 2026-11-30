# Ground truth from iPadOS on this J81: capture, replay, bisect

## Why

Requests 49–65 have all reasoned from Orchard's A9/A8 code, Mesa and our firmware decode. Every A8X-specific guess so far changed nothing, including Apple's own pixel words in batch ZK. The firmware kicks the ISP correctly (request 65), so the missing piece is GPU state that only a working driver shows.

The same iPad, firmware (19H394) and kext (AGXG4G) render under iPadOS every day. Two tools for capturing from it already exist:

- **Our own iPadOS kernel probes:**
  - `research/probes/j81-agx-postpower-panic`: palera1n `--override-kpf` on the exact 19H394 kernel (XNU UUID `CC26BE6A-…`). A displaced-instruction hook reports values through a planned panic.
  - `research/probes/j81-page5writer`: a passive hook that writes to a bounded buffer and logs from a later hook, plus the KPF harness with signature, UUID and duplicate checks.

  These already solve the kernel-slide problem that stopped J96 (no kernel reads are needed).
- **Orchard's J96 user-side capture** (`orchard-gpu-notes/a8/M2-IOS-CAPTURE.md`, iPadOS 15.8.3, palera1n rootless):
  - `GPUCapture.app` with the AGX user clients in its entitlements;
  - before-and-after dumps of every GPU-shared region around a command buffer.

  It captured the A8's compute streams and programs.

## Stage 1: Apple's clock modes and the doorbell arguments (one boot, planned panic)

**The hook site** is the 19H394 AGXG4G 3D doorbell, in the function whose prologue is at `0xfffffff006690f7c` (static decode, our kernelcache):
- `x19` is the accelerator object;
- the ring-entry writer `0xfffffff00668a6f8` is called with the function's `x1`–`x4`, saved in `x23`, `x22`, `x21` and `x20`;
- `[[x19 + 0x1a8] + 0xd10]` is the RGX base (R0);
- `0xfffffff006690ff8`/`ffc` store `0x11` to R0 + `0xb00` (MTS). The TA's `0x10` is at `…0e24` and compute's `0x12` at `…11d4`.

**The injected code**, in place of `mov w9, #0x11`, like the post-power probe:
- `x0` = R0 + `0x0000` (CLK_CTRL low);
- `x1` = R0 + `0x0004` (CLK_CTRL high);
- `x2` = R0 + `0x0008` (CLK_STATUS);
- `x3` = R0 + `0x03c8` (SIDEKICK_IDLE);
- `x4` = R0 + `0x0130` (EVENT_STATUS);
- `x5`–`x8` = `x23`, `x22`, `x21`, `x20`;
- then a deliberate fault.

The panic report's register dump carries all of them. No MMIO store is added. The doorbell itself is never rung, so the GPU gets no new work.

**What it gives:**
- **Apple's clock modes,** to compare with CK1's `0x0000`/`0x0004` under Linux. If Apple has ISP, TSP or PBE on AUTO or ON where ours reads OFF, that's the root cause.
- **The doorbell arguments**, which locate the 3D ring entry and channel for stage 2.

**What it does not give:** the record itself.

**Risk:** the same class as the post-power probe. The panic happens at iPadOS's first 3D job, early in the UI start, and a hard reset returns to normal iPadOS. Run it through the KPF harness first, as before.

## Stage 2: the firmware-facing 3D job (passive hook, kernel log)

With stage 1's arguments known, a page5writer-style passive hook at the same site does the following:
- **Executes the displaced instruction** and continues normally.
- **Copies the first two 3D jobs into a bounded static buffer:**
  - the channel's record (`0x8c0` bytes in the A9 form);
  - the microsequence;
  - the command ahead of it (the CMD_WAIT);
  - the PM control block and its S record;
  - the TA record of the same scene;
  - the first 1280 bytes of the region headers.
- **A later hook logs them as hex lines.** About 120 lines for one job.

The logs are retrieved with `idevicesyslog archive`, as in `j81-page5writer/MORNING.md`.

**Where the pointers are** has to be read off stage 1's registers and the kext's ring-entry writer. That is a small static step once x1–x4 are known.

**Private:** the dump is Apple driver output. It stays in `artifacts/live/private/`, never in Git. Research notes quote only offsets, field names and small constants.

## Stage 3: the user-side command (J96 method, optional)

`GPUCapture.app` built for AGXG4G user clients. Two command buffers:
- a render pass with load action clear on a 32×32 BGRA8 target, nothing drawn;
- the same with one triangle.

It dumps every GPU-shared region before and after each one. This yields:
- Apple's VDM control stream, PPP state, PDS/USC programs and background/end-of-tile programs;
- the target bytes (proof it rendered).

It also gives the input to the kext's record fill (request 62's HAL `0x1a0` function).

## Stage 4: replay and bisect under Linux

1. **Build a `.gfx` from stages 2 and 3:**
   - Apple's record words in place of ours (except addresses, which are relocated to our VM);
   - Apple's microsequence argument values;
   - Apple's programs and stream.
2. **Shot 1 = full replay.** If it renders, the problem is in a word we write differently.
3. **Bisect.** The remaining shots of the boot each replace half of the remaining differing words with ours (record words, PM control/S record words, microsequence words, programs). Six shots per boot settle about 2^5 groups per boot.

If the full replay does not render either, the difference is outside the job: the boot-time GPU state (CLK_CTRL, the LDR configuration writes, PMGR, the SLC). Stage 1's clock words and a stage-2 variant that dumps R0's first page are the next comparison.

## Order and effort

| Step | Needs | Effort | Unblocks |
|---|---|---|---|
| CK batch (Linux) | existing `peek`, plus h96's one-line skip flag | one boot | which unit is stuck; our CLK_CTRL |
| Stage 1 (iPadOS) | a new KPF payload modelled on `j81-agx-postpower-panic` | one hook, harness tests, one boot | Apple's CLK_CTRL; the doorbell arguments |
| Stage 2 (iPadOS) | stage 1's arguments | one hook and one logger, one boot | Apple's real 3D record, microsequence and PM state |
| Stage 3 (iPadOS) | GPUCapture.app for AGXG4G | moderate | Apple's streams and programs |
| Stage 4 (Linux) | stage 2 (and 3) | one or two boots | the exact word that matters |

## What I did not do

- **I wrote no probe code.** The exact displaced-instruction layout, register save and fault form should follow the existing probes' harness and review, as their READMEs require.
- **I downloaded and ran nothing.**
- **Unknowns:**
  - the meaning of the doorbell function's `x1`–`x4`;
  - whether iPadOS's first 3D job happens before or after SpringBoard. The panic fires at whichever comes first, which is fine for stage 1.
