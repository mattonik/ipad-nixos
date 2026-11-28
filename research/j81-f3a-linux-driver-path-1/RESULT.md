# Research request 39 result: Orchard's Linux driver path for the A8X (J81)

Offline only; nothing touched the hardware and no fetched code was run.

## Sources

- **OrchardLinux/linux `9d08503bd9`**, from the context:
  - `drivers/gpu/drm/imagination/pvr_apple_s8003.c`, `pvr_apple_chip.h`, `pvr_apple.c` and `pvr_drv.c`;
  - the `apple,s8003-gpu` binding;
  - the T7001 device trees.
- **Our side:** our module and notes, our run logs (runs 85–104), and request 38's firmware findings.

## Tags

- **orchard**.
- **capture**: our runs.
- **code**: our module and Apple's kext.
- **fwdis**.
- **inferred**.

Line numbers in the tables are approximate where they say "about".

## Short answer

1. **Gap list (t1, 17 steps).**
   - **Same as Orchard's A8 path (`t7000_*`):** the power-up shape, the boot stream, the GPU VA plan (`0xe1c0000000` image, `0xe1c4200000` register windows), MMU_ROOT[0], the doorbell (Fender wake, then DM2 for compute), and the dwi domain, already always-on in Orchard's `t7001-pmgr.dtsi`.
   - **Different:**
     - the bridge table: J81 makes 66 stores, the A8 1 + 32;
     - the PMGR prerequisites: our PLL1/PLL4/MCC steps against the A8's perf-record, voltage-manager, SOC_TVM and MISC_ACG checks;
     - the revision check: the A8 path accepts only `0x00030a00`, and ours reads `0x00070500`;
     - the SLC values in the boot stream;
     - the firmware loader target;
     - **the root object table.**
   - **Missing on our side:** the ring drain (request 38's cause), the firmware interrupt, and the A9 touch, which isn't needed so far.
2. **Our 19H394 firmware matches neither of Orchard's variants. It needs a hybrid (t3).**
   - **From the A9:** the object sizes (INIT `0x1490`, POLICY `0x938`, CONTROL `0x2058`), the INIT pointer layout, the governor pins, and the compute record and microsequence, word for word.
   - **Its own:** PLATFORM is `0x318` (the A9's is `0x78c`, the A8's `0x4dc`).
   - **From the A8:** the slots (8, the host's from 1), the CL doorbell on DM2, the terminate word `0x00900004`, and the SoC power-up steps.
   - **Added for the A8X:** the cluster mask at `W+0x18` and an 8 × u64 per-cluster array at `W+0x78`.
3. **The third party's claims (t3).**
   - **Slot count:** 8 (code + capture).
   - **Arrays doubled:** right.
   - **"Records = the A8's + one u64", with the compute mask at `W+0x20`:** that describes an A8-layout (iOS 12, 16G77) A8X firmware. On 19H394 the record is the A9's `0x290` with the mask at `W+0x18`, as runs 91–104 used. So the record layout follows the firmware build, not the chip, and the `0x290` record we use stays right.
   - **Unknown:** the ring-control size (`0x20` or `0x30`; t3 gives how to measure it), VM slots per VM for render, and the builder writing `0x8238`.
   - **The touch:** not needed for one compute job.
4. **The smallest plan (t4).**

   | Step | Goal | Risk |
   |---|---|---|
   | P1 | probe and identity: DT node, compatible, chip and SoC entry | medium |
   | P2 | alive: the hybrid variant, the 19H394 LDR target, the ring drain from the first poll | high: the largest new piece; our layout tool is the reference |
   | P3 | device-control commands | low |
   | P4 | one compute job: the A9 submit plus the three J81 fields | medium |
   | P5 | Vulkan compute through Mesa's A8 path, with a 7.5.8.3 device-info entry | medium |

   Each step has a one-boot check in t4.
5. **Upstreaming (t5).** Upstream:
   - the DT node and binding;
   - the chip and SoC entry;
   - the hybrid variant, after P2;
   - the J81 compute fields, after P4.

   Our module should copy Orchard's ring drain now (request 38). The step interface, blob builder and layout tool stay out of tree. The LDR, border table and bridge-value origins are never shipped as files.

## The DT node (t2, gpu-node.dtsi)

| Property | Value | Status |
|---|---|---|
| compatible | `apple,t7001-gpu`, no fallback | — |
| rgx | `0x2_01000000` | tested |
| fender | `0x2_01e00000` | tested |
| pmgr | `0x2_0e000000`, size `0x40000` | tested |
| bridges | `0x2_01f00000`, size `0x101000`, covering both bridges | bases tested, size inferred |
| interrupt 4 | AIC 138, the firmware's software interrupt | tested as the interrupt word |
| interrupts 0–3 | from the J81 ADT | **unknown here** |
| power domain | none: the A8 path writes PS_GFX itself | — |
| firmware-name | the user's own 19H394 LDR | — |

One caution: Orchard's `t7001-pmgr.dtsi` has a `ps_gfx` power-domain node at `0x20320`. The A8-style driver writes that word itself, so nothing else should claim that domain (inferred).

## Open unknowns

- **GPU interrupts 0–3** (the ADT).
- **The A8's perf-record check at PMGR `0x1c000`** on J81. Read those words with our module before P1.
- **The ring-control size.**
- **The 19H394 image size and segments.** Our layout tool has them; the context doesn't.
- **The A8X's residency values** for Mesa.
- **VM slots for render.**
- **Whether J81 needs the touch for render.**

## Files

- `t1-gap-list.tsv`: per step, ours against Orchard's, with file:line.
- `t2-dt-node.tsv` and `gpu-node.dtsi`: the draft node.
- `t3-abi-check.tsv`: the third-party claims, and which path.
- `t4-plan.tsv`: the ordered plan, with risks and one-boot checks.
- `t5-patches.tsv`: upstream or out-of-tree.
- `SHA256SUMS`.
