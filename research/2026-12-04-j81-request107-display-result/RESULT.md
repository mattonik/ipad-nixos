# Request 107 result: adbe's A8 support fits J81's eDP pipe unchanged in DART bypass; J81 needs only device-tree nodes (ps_disp0 + ps_dp, a "dp" window, no panel supply) and a 64 MiB CMA region

## Sources

- **Orchard Linux kernel**, `OrchardLinux/linux` at `97b401bcf176` (main, 2026-12-04). I read it to stdout with `gh api` and saved none of it.
  - `drivers/gpu/drm/adbe/adbe_drv.c` (blob a93343e7), `Kconfig`, `Makefile`.
  - `drivers/iommu/apple-dart.c`.
  - `drivers/gpu/drm/imagination/pvr_drv.c`, `pvr_gem.c`, `pvr_vm.c`, `pvr_device.c`, `pvr_apple.c`, and `include/uapi/drm/pvr_drm.h`.
  - `drivers/pmdomain/apple/pmgr-pwrstate.c`.
  - The device trees `t7000.dtsi`, `t7000-pmgr.dtsi`, `t7000-mini4.dtsi`, `t7000-j96.dts`, `t7000-handheld.dtsi`, `t7000-n61.dts`, `t7000-n102.dts`, `t7000-6.dtsi`, `t7001.dtsi`, `t7001-pmgr.dtsi`, `t7001-air2.dtsi` and `t7001-j81.dts`.
  - The binding `Documentation/devicetree/bindings/display/apple,s8000-display-pipe.yaml`.
  - The adbe commits 6bdb56532f01 to 75c4e6c83625, the device-tree commits a71f02735d80, ad891924ddaa, 0c8ede80601b, 02ae7d6c07f1 and 8b3101f2d365, and PRs linux#10, linux#72 and linux#78.
- **Orchard `orchard` repo** at `fcc0244a66f0`: `devices/j81/device.toml` and `boot.json`, `chips/t7001.toml`, `kernel/configs/apple-4k/config` and its README, and `boot/initramfs/recovery/` (README, `ram-tools.toml`).
- **Orchard `gpu` repo** at `cad1e28181ef`: `a8/n102/DISPLAY.md` and `a8/n102/A8X.md`.
- **Request context** (`context/`):
  - `adbe_drv.c` (blob abd50164) and `j81-adt-display-nodes.txt`.
  - `t7000-dtsi-display-nodes.txt` and `t3-scanout-options.tsv`.
  - The two 2026-11-07 disp0 notes and the stage-C9 note.
- **Our notes** (read-only, `research/`):
  - `2026-11-07-j81-disp0-record-consumer-trace.md` and `2026-11-04-j81-gpu-offline-trace.md` (the device-set and DISP-FB IDs).
  - `t7000-pcie-hardware-findings.md` (the DART power-domain hang) and `2026-11-08-j81-linux-fdt-pmgr-properties.md`.
  - The `2026-12-03-j81-driver-review-1-result/` and stage notes.
- **Our kernel tree (j81-series) is not on this Mac.** Orchard main stands in for it everywhere below. Where the two may differ, the text says so and gives a grep to run.

## Tags

- **code**: Orchard or upstream source I read, with file:line or function. Line numbers are those of Orchard main `adbe_drv.c` (a93343e7) unless the copy is named.
- **orchard**: Orchard commit messages, PRs and docs.
- **capture**: our hardware logs, the J81 ADT dump and our iOS analyses.
- **inferred**: my reasoning, not read anywhere.
- **unknown**: not established.
- **"(phones)" / "(mini 4)"**: a conclusion taken from the A8 iPhone and iPod or from the iPad mini 4, not seen on J81.

## Short answers

### 1. Does adbe_hw_t7000 apply unchanged to J81's eDP pipe?

**Yes, in bypass mode (inferred, from code and capture).** Nothing in adbe depends on DSI versus eDP except the connector name and the optional panel-power path.

- **Same pipe.** iOS 8.1's `AppleH7GADBE0` (class `AppleMobileADBE0`) matches both `adbe0,t7000` and `adbe0,t7001` (capture). J81's disp0 is `adbe0,t7000` (capture). It has the A8's ADP window (0x206200000, 1 MiB) and the same interrupt list, 103 and 108-111 (capture, compared with Orchard `t7000.dtsi`). The match data `adbe_hw_t7000` (line 314) differs from the A9's only in skipping the SPDS check, the DSI connector type and the panel table (code).
- **Registers adbe uses.** All are in the ADP window:
  - control: 0x101c, 0x1028, 0x102c, 0x1034, 0x1038, 0x1040 and the FIFO port 0x10c0;
  - layer: 0x402c, 0x4030, 0x4038, 0x4068;
  - CRC: 0x1074 and 0x2030, used by the DART self-check only.

  Orchard's A8 port says the iOS 12 A8 kext matches the A9 on all of these (orchard, 7e1df603c799). None has been read on J81 (unknown). `adbe_adopt` (line 1892) checks the format word, the valid bit, one layer, no error bits, a running frame counter and the plane base before adbe takes anything over. Any mismatch fails probe cleanly and simpledrm stays (code).
- **The other disp0 windows are not blender banks that adbe needs.** 0x6400000, 0x6440000, 0x6480000, 0x64c0000 (0x8000 each) and 0x6500000 (0x1c) are exactly the A9 binding's "display block window A-D" and "seven-register side block" (code: binding example). adbe never maps them (code). What they contain is unknown.
- **The link and the panel.** adbe touches the eDP link only when the node has `apple,lcd-ldo-gpios` (`adbe_probe`, line 2621). Only then does it map "dp", use the transmitter's AUX and train the link (code). Otherwise it adopts iBoot's link, panel and timings and never programs a clock or timing (code, file header).
- **The phones have nothing J81 lacks.** Their disp0 uses only a second power domain, `ps_mipi_dsi`: no DSI PHY node, no clocks (code: `t7000.dtsi`, `t7000-6.dtsi`). J81's counterpart is `ps_dp`. The T7001 PMGR layout differs here: its 0x202b8 is "dp", while on the T7000 0x202b8 is "mipi_dsi" and dp is 0x202c0 (code: both pmgr dtsi). So the T7000 node cannot be copied verbatim.
- **What must differ on J81:**
  - the second power domain is `ps_dp`;
  - the "dp" window is added, which only renames the connector eDP-1 (line 1987);
  - there is no panel supply;
  - the physical size: the A8 table's 1536x2048 entry is the mini 4's 120x160 mm, while J81's ADT dot-pitch 0x108 (264 ppi) gives about 148x197 mm. This is cosmetic, and patch 0002 fixes it;
  - CMA (question 3).
- **The context copy is commit 42e59eff0e3f.** `context/adbe_drv.c` hashes to blob abd50164, which is the file at 42e59eff0e3f, "Leave the boot picture on screen through the takeover" (code: `git hash-object` compared with the blob per commit). Main (a93343e7) adds two commits:
  - b89825208bf1 adds wake retries and boot-time recovery;
  - 75c4e6c83625 drops the retry knobs and keeps the automatic recovery.

  Together they bring:
  - `ADBE_PANEL_TRIES` 10 instead of 3;
  - "cold recovery" of the link configuration from the DPCD caps;
  - an HBR retry;
  - `panel_lock`;
  - `adbe_panel_boot_work`, which runs 1.5 s after probe and power-cycles a panel it reads as dark (lines 2509-2564, 2725).

  Every added path needs `adbe->dp`, which exists only with `apple,lcd-ldo-gpios`. **On J81 without that property, the copy and main behave the same** (code). Main makes adding the property riskier (question 8).

### 2. The exact device-tree patch

**Patch `0001-arm64-dts-apple-t7001-add-disp0.patch`, against Orchard main.** It applies cleanly: I applied it in memory and the result matches the blob hashes in its index lines. dtc was not run, because there is no dtc on this Mac.

- **`t7001.dtsi`**: adds `disp0` and `disp0_dart` after `cpufreq`, in address order, both disabled.
  - disp0 reg: adp 0x206200000/0x100000, dart0 0x206304000/0x4000, dart1 0x206300000/0x4000, dp 0x206700000/0x1000.
  - disp0 interrupts: `AIC_IRQ 103`, 108, 109, 110, 111, level-high. The ADT gives 0x67 and 0x6c-0x6f; the trigger type follows Orchard (orchard).
  - disp0 `power-domains = <&ps_disp0>, <&ps_dp>`.
  - disp0 has a `scanout` child with `iommus = <&disp0_dart 0..3>` and `apple,dart-deferred-attach`.
  - disp0_dart: `"apple,t7000-dart", "apple,s5l8960x-dart"`, reg "dart"/"smmu", IRQs 106/107, `power-domains = <&ps_disp0>`, and reflector 0x20ffff000, fetch 0x000e0303, diag 0x100 from J81's ADT (capture).
- **`t7001-j81.dts`**: `&disp0 { status = "okay"; }` and a 64 MiB `shared-dma-pool` marked `linux,cma-default` in `/reserved-memory`. This follows Orchard's N56 fix (orchard: PR linux#78). Only J81 is enabled; J82 is not covered.
- **Gate numbers.** These are Apple PMGR device IDs, not PMGR state indices.
  - 0x70 (112, DISP0-V) depends on record 28 (DISP0), which is PMGR state 86 = 0x202b0 = `ps_disp0` (capture: iOS 8.1 device-clocks trace).
  - 0x72 (114) is `ps_dp` by Orchard's reading of the mini 4 ADT (orchard: ad891924ddaa). Its PMGR state is not in our captures (unknown). Orchard's `t7001-pmgr.dtsi` names 0x202b8 "dp" (code).
  - 0x24 (36) cannot be a state index, because state 36 is `ps_dwi` at 0x20120 (code). Its mapping is unknown, and Orchard ties the DART to disp0's domain by analogy with the A9 (orchard).

  The patch marks all three with `/* TODO verify */`. They can be resolved offline: look up IDs 114, 36, 116 and 118 and their dependency bytes in the iOS 8.1 device-clocks table, as for 112 (`tools/gpu_apple_clock_model.py`, 44-byte records).
- **Does the DART need its own domain, as the PCIe DART did?**
  - It keeps one: `<&ps_disp0>`. That is the PCIe lesson: a probed DART must hold a powered domain.
  - In bypass mode (the default), `disp0_dart` stays disabled, so the DART driver never probes. adbe only reads its two TCRs while it holds ps_disp0 and ps_dp (code: `adbe_check_dart_bypass`). The DART sits in the live scanout path, so its block is powered whenever the picture is (inferred).
  - Whatever PMGR state gate 36 really is, Linux has not switched it off on any boot so far, because simplefb keeps working (capture/inferred).
- **Hand-over from simplefb needs no change to `framebuffer0`.** `adbe_find_boot_fb` (line 1047) takes the first available `simple-framebuffer` child of `/chosen`, so the loader's `status = "okay"` is what makes it eligible. It takes the address from `memory-region` if there is one, else from `reg`, so a reserved-memory region is not required. It also needs `width`, `height` and `stride`, `format = "x8r8g8b8"`, a stride that is a multiple of 64 and a size of at least stride × height.

  `adbe_take_boot_fb` (line 1099) then unplugs simpledrm through the aperture helpers and destroys the simplefb platform device. The framebuffer's existing `power-domains = <&ps_disp0 &ps_dp>` stay (code).
- **No clocks.** adbe has no clocks property and never touches clocks. On J81, `ps_disp0` and `ps_dp` are already `apple,always-on` and `apple,manual-pm` in Orchard main's `t7001-air2.dtsi` (code). The phones and the mini 4 do the same (code).

  **Check our tree:**

  ```
  grep -n -A3 '&ps_disp0\|&ps_dp' arch/arm64/boot/dts/apple/t7001-air2.dtsi
  grep -n 'ps_dp\|ps_disp0' arch/arm64/boot/dts/apple/t7001-pmgr.dtsi
  ```
- **Patch `0002-drm-adbe-give-the-a8x-its-own-panel-size.patch`** is optional.
  - It adds `apple,t7001-display-pipe`, with the t7000 fallback, to the binding, the device tree and the driver.
  - The driver's `adbe_hw_t7001` differs from t7000 only in its panel table (148x197 mm) and the eDP connector type.
  - It applies to main and has been checked in memory. Its anchors also exist in the 42e59eff copy, at other line numbers.

### 3. Kconfig and build

- **The driver symbol is `CONFIG_DRM_APPLE_ADBE`**, not DRM_ADBE. The module is `apple_adbe_drm`, and the driver name is `apple-adbe` (code: Kconfig, Makefile).
- **Orchard's apple-4k config (the J81 platform) already has everything adbe needs** (orchard): DRM_APPLE_ADBE=y, CMA=y, DMA_CMA=y, DRM_FBDEV_EMULATION=y, DRM_SIMPLEDRM=y, DRM_POWERVR=m with DRM_POWERVR_APPLE=y, APPLE_DART, IOMMU_DMA, OF_DYNAMIC, and DMA_STRICT as the default domain.
- **What is missing is CMA size.** CONFIG_CMA_SIZE_MBYTES=16, and J81 has no CMA node (orchard).
  - At 1536x2048 XRGB8888, each buffer is 12 MiB of contiguous memory.
  - The fbdev console buffer alone takes 12 MiB of the 16, so the first client buffer fails with ENOMEM. That is what the N56 showed at 1080x1920 (orchard: PR linux#78).
  - It is the likely reason the mini 4 (same resolution, same 16 MiB) got "no wl_output" and had disp0 disabled again (inferred from orchard 02ae7d6c07f1 and PR linux#78).
  - **Need:** 12 (fbdev) + 2 × 12 (scanout) = 36 MiB, plus a 12 MiB pattern with dart_scanout=1, plus a third buffer for a compositor later. Patch 0001 sets 64 MiB in the device tree. A `cma=` on the command line overrides that node.
- **Contiguity rule.** In bypass, the plane base is one 32-bit bus address, so a buffer must be physically contiguous. `drm_gem_dma` allocations from CMA are. `adbe_cpu_to_bus` (line 430) also requires the whole buffer inside [bus_offset, bus_offset + 4 GiB) and 64-byte alignment. All of J81's 2 GiB at 0x8_00000000 qualifies (inferred).
- **Our tree:** run `grep -E '^CONFIG_(DRM_APPLE_ADBE|CMA|DMA_CMA|CMA_SIZE_MBYTES|DRM_FBDEV_EMULATION|DRM_SIMPLEDRM|DRM_POWERVR|DRM_POWERVR_APPLE|APPLE_DART|IOMMU_DMA|OF_DYNAMIC|IOMMU_DEFAULT_PASSTHROUGH)=' .config`.
  - adbe calls `apple_dart_fault_count()` under CONFIG_IOMMU_API, so our `apple-dart.c` must export it or adbe will not link. Check with `grep -n apple_dart_fault_count drivers/iommu/apple-dart.c include/linux/apple-dart.h`.
  - Also check that our adbe is Orchard's: `git hash-object drivers/gpu/drm/adbe/adbe_drv.c` gives abd50164 for the 42e59eff copy and a93343e7 for main.
  - Full list: `t3-kconfig.tsv`.

### 4. DART

- **bypass-address {0x800, 0x800}: units unknown.** Read as 16 MiB units, 0x800 << 24 = 0x8_00000000, the DRAM base. That is the bus offset adbe derives, so this reading is likely but inferred. The two entries are probably the DART and the SMMU (inferred).
  - It is not Orchard's `apple,bypass-address`: that property takes (stream, byte) pairs for T8020-style TCRs. `apple_dart_hw_t7000` has no `tcr_bypass_address`, so the property would fail the DART probe with "invalid apple,bypass-address" (code: `apple_dart_parse_bypass_address`).
  - The DART reset does not write REMAP (0x2c), so iBoot's offset survives a probe (code: `apple_dart_hw_reset` and the comment at line 80).
  - The A8 phones' value is unknown. Orchard says their reflector, fetch and diag values match the mini 4 (orchard).
- **bus_offset is 0x8_00000000 (expected).** adbe computes `boot.start - (ADP_BASE & ~0x3f)` (line 1942). With the boot framebuffer at 0x8_7d0de000 and the pipe in bypass, ADP_BASE should read 0x7d0de000 plus tag bits (inferred, not read). adbe does not log the offset; probe passing is the evidence.
- **Which mode first:** bypass with CMA buffers (S2). It writes no DART register, and the DART driver does not probe (code). Translated scanout (S3) runs a probe-time self-check on the live panel (question 6).
- **What J81's DART might need beyond the phones':**
  - A power-domain reference in the device tree (kept).
  - Four streams, which is unknown: the ADT shows only `stt-idx-width 0xa`, and the patch marks it TODO.
  - Nothing else seen. `smmu-present 1` matches the SMMU window.

### 5. Interrupts

- **adbe requests only the first interrupt.** That is 103 (`platform_get_irq(pdev, 0)`, line 2685). The binding describes it as the pipe interrupt carrying vblank, packet completion and errors (code).
- **The handler reads ADP_STATUS** (`adbe_irq`, line 504). Bit 0 is VBI. Bit 10 is "packet applied", raised at the frame boundary where the new base takes effect; bit 3 is accepted too. Error bits 0xa42 are logged.
- **Which J81 line raises them: unknown.**
  - 103 is expected because the list matches the A8 (inferred).
  - On the N102 and N61 the same list gave 30 flips at 16.6 ms, which needs a working interrupt; otherwise flips would complete only at the 100 ms timer (orchard (phones), inferred).
  - 108-111 are unused; the t7000 binding calls the second the back-end interrupt.
- **The fallbacks are enough for a first test.** Without bit 10, 3 VBIs complete the event. With no interrupt at all, `adbe_flip_timeout` completes it after 100 ms with "flip not acknowledged in 100 ms" (code). So a wrong line shows up as about 10 flips/s with that warning, never as a hang.

### 6. Getting a rendered frame onto the plane

**S2 is the simpler first step:** adbe dumb buffers, exported and imported into powervr.

- **powervr PRIME import exists in Orchard** (code):
  - `pvr_drv.c` line 1434 sets `.gem_prime_import_sg_table = drm_gem_shmem_prime_import_sg_table`;
  - `pvr_gem_get_pages_sgt_locked` returns the import's sg table (`pvr_gem.c` lines 555-565);
  - `pvr_vm_map` uses it (`pvr_vm.c` line 865).

  The exporter maps the CMA pages for the GPU device. The GPU has no IOMMU and a 40-bit DMA mask (`pvr_apple.c` line 2603, `pvr_device.c` line 658), so nothing bounces (code).
- **Untested pieces.** Importing an adbe buffer into powervr has not been seen run on any Orchard device (unknown). Our linux-main-gpu series must keep the import path: `grep -n gem_prime_import_sg_table drivers/gpu/drm/imagination/pvr_drv.c`.
- **Cache.** An imported BO cannot take `DRM_PVR_BO_BYPASS_DEVICE_CACHE`: that is a creation flag, and VM_MAP flags must be 0 (code: uapi). Stage C9 showed that CPU write-combined reads see the GPU's output right after the job completes, with or without the DOUTD bypass bit (capture). The display also reads DRAM, so no extra flush is expected (inferred). Test a static frame first.
- **S3: export the powervr BO, import it into adbe.** This needs `apple_adbe_drm.dart_scanout=1`. `drm_gem_dma_prime_import_sg_table` accepts only one contiguous range, which scattered shmem pages are only through the display DART (code). This is Orchard's proven A8 path (orchard (phones), `gpu` repo `a8/n102/DISPLAY.md`):
  - on the N102 and N61 the self-check passed;
  - 30 flips ran at 16.6 ms;
  - labwc scanned out imported GPU buffers directly.

  Those runs predate 42e59eff, which made translated scanout opt-in because on the iPad 6 the switch blanked the panel, and one boot logged a read error and a DART fault (orchard). Since then Orchard's default is bypass with contiguous buffers.
- **The interface is right: atomic commit with `DRM_MODE_PAGE_FLIP_EVENT`** (the legacy `drmModePageFlip` also works). The full ioctl sequence is in `t4-flip-and-buffers.tsv` and `t5-first-test.tsv` step 6. In outline:
  - two `CREATE_DUMB` 1536x2048x32 (pitch 6144) and `ADDFB2` with XR24;
  - `PRIME_HANDLE_TO_FD`, then `PRIME_FD_TO_HANDLE` on renderD128, then `PVR_VM_MAP`;
  - one commit with ALLOW_MODESET (connector CRTC_ID; CRTC MODE_ID and ACTIVE; plane FB_ID, CRTC_ID, SRC_* in 16.16 and CRTC_*);
  - then per frame: wait for the job's syncobj, commit FB_ID with a nonblocking flip event, read the event, and render the next frame into the other buffer.
- **What adbe accepts** (`adbe_plane_atomic_check`, `adbe_crtc_atomic_check`): XRGB8888 only, linear only, no scaling, a full-screen plane, and the mode 1536x2048. The pitch must be a multiple of 64, at least 6144 and at most 32 KiB. The process must be DRM master.
- **When a buffer is free.** The event arrives only once the pipe has applied the new base. After the event for buffer B, buffer A is free (code: file header, `adbe_irq`).

### 7. Minimal first test

The ranked steps, with commands, expected lines, failure signatures and recovery, are in `t5-first-test.tsv`. In short:

- **Step 0: read-only pre-check.** Check the live FDT framebuffer node (format "x8r8g8b8", 1536x2048, stride 6144, reg 0x8_7d0de000), `/proc/meminfo` CMA and `/sys/class/drm`.
- **Step 0b: optional register snapshot.** Read the same registers adbe_adopt reads. This is the operator's call.
- **Step 2: boot the new DTB in bypass.** On success adbe prints nothing of its own. Expect the DRM core's "Initialized adbe 1.0.0 for 206200000.display-controller on minor N", `card*-eDP-1` connected with mode 1536x2048, and CmaTotal 65536 kB. The picture stays as it was.
- **Clean refusals leave simpledrm in place:**
  - adbe_probe: "no supported boot framebuffer";
  - adbe_find_boot_fb: "boot framebuffer %ux%u, stride %u, %s not supported";
  - adbe_adopt: "pipe is not running as iBoot leaves it (spds %#x format %#x valid %#x layers %#x status %#x)", "frame counter is not advancing", "plane %#x/%#x is not the boot framebuffer %pa";
  - adbe_check_dart_bypass: "display SMMU stream %u translates: unknown scanout state";
  - adbe_probe: "cannot hold the power domains".
- **Tools.** Orchard's RAM and recovery images carry no DRM tools: BusyBox, dropbear, wpa_supplicant, wpa_cli, iw, sfdisk, orchard-warm-restart and a Python runtime (orchard: `ram-tools.toml`, recovery README). Bring a static `modetest` from libdrm's tests: Orchard used it on the N56 (orchard). Otherwise extend our runner.
- **Steps 3-5: modetest.**
  - `modetest -M adbe -c` and `-p` list the KMS objects.
  - `-s <conn>@<crtc>:1536x2048@XR24` shows a CPU-filled pattern.
  - Adding `-v` flips two buffers. Expect about 60 flips/s and IRQ 103 counting.
- **Failure signatures:**
  - a black plane with "pipe error bits 0x800" (RdErr);
  - a sheared or shifted image (pitch or base);
  - about 10 Hz with "flip not acknowledged in 100 ms" (wrong interrupt line);
  - "parameter FIFO busy, update skipped";
  - "failed to create dumb buffer: Cannot allocate memory" (CMA).

  DART faults and CRC mismatches can only occur with dart_scanout=1 (step 7). There, `adbe_dart_verify` names them: "display DART self-check FAIL (wrong pixels through translation ...)" or "... DART/SMMU fault".
- **Step 6: the GPU path (S2) in our runner.**
- **Recovery.**
  - Nothing in bypass touches the panel link. A reset into DFU and a boot with the previous DTB always restore the picture, because iBoot sets up the display on every boot (inferred).
  - With adbe built in, `initcall_blacklist=adbe_platform_driver_init` switches it off without a new DTB. The registration is `module_platform_driver(adbe_platform_driver)`, which makes that name (code).
  - Expect a black screen after any client exits: `adbe_park_pipe` clears the boot framebuffer once a client frame has replaced it (code). This is normal.

### 8. Risk

Full list: `t6-risks.tsv`.

- **Panel supply property.** The one change that drives hardware adbe does not understand on J81 is adding `apple,lcd-ldo-gpios`. adbe would then run the A9 transmitter's AUX and training registers on the unverified `displayport,t7000`. Main's boot work would power-cycle a panel it reads as dark up to 10 times (code).
  - I expect a reset to recover even that, because iBoot re-powers and retrains the panel (inferred). Still, it is the only path that writes to the panel.
  - **Avoid it:** patch 0001 leaves the property out. PMU GPIO 17 (the ADT's lcd_ldo) is inside `pmu_gpio`'s `gpio-reserved-ranges <13 8>` in `t7001-air2.dtsi`, so it cannot be claimed even by mistake (code).
- **Translated scanout.** `dart_scanout=1` switches the live pipe's read path during probe. Keep it for a later, separate boot. Never unload adbe or warm-restart after "rollback unconfirmed".
- **Enabling the DART in the device tree.** Keep `disp0_dart` disabled.
- **Power domains.** Keep the DART's power-domains reference: MMIO to an unpowered block hangs the SoC, and only DFU recovers. Keep ps_disp0 and ps_dp always-on, or a late adbe failure can let genpd switch the pipe or link off.
- **Nothing in the S2 path writes PMGR, the PMU, the panel, NVRAM or storage** (code/inferred). I found no step that needs more than a reset into DFU.

## Not verified / unknown

- **No J81 display register has been read:** ADP_BASE and its tag bits, the format word, layers, valid, ADP_STATUS error bits, the frame counter, and both DART TCRs. The values adbe needs are in `t5-first-test.tsv` step 0b.
- **Which of IRQ 103 and 108-111 raises VBI and bit 10 on J81.** 103 is expected.
- **The PMGR states behind gates 0x72 (114), 0x24 (36), 0x74 and 0x76.** Only 0x70 → PS86 is captured. 0x74 is DISP-FB-ACTIVE in the PMGR device table (capture); its state is not known.
- **The display DART's stream count**, and the meaning and units of `bypass-address` and `stt-idx-width`. The phones' `bypass-address` is not known either.
- **What the display block windows 0x6400000-0x64c0000 and the side block 0x6500000 contain.**
- **The real refresh rate.** adbe synthesizes a 60 Hz mode.
- **Whether disp0 can read ordinary RAM in bypass on J81.** The GPU's carve-out problem was the opposite direction.
- **PRIME import of an adbe buffer into powervr** has not been run on any device. Whether our linux-main-gpu tree keeps Orchard's import path is also unknown.
- **The cause of the mini 4's "no wl_output".** CMA exhaustion is inferred, not confirmed.
- **The T7000 DisplayPort transmitter's register layout compared with the A9's.**
- **Our j81-series tree:** its adbe revision, apple-dart exports, config, and `t7001*.dts*` contents. The greps are above and in `t3-kconfig.tsv`. Also whether today's `/dev/fb0` CPU-copy path still shows frames after adbe takes over without fbcon setting a mode. I expect fbdev's buffer to be shown only once fbdev has set a mode (inferred).
- **Patches.** Neither was compiled; there is no dtc or kernel tree here. Both apply cleanly to Orchard main, verified in memory against its blob hashes.
- **System sleep with adbe bound on J81**, and the MCC framebuffer-caching policy, which iOS has and Linux does not model.
- **The DRM core log strings quoted in step 2** come from upstream DRM; I did not read them in this pass.

## Files

- `RESULT.md`: this file.
- `t1-adbe-vs-j81.tsv`: each adbe resource and assumption against J81's ADT.
- `t2-dt-resources.tsv`: every reg, IRQ, power domain and clock, with the ADT value, the Linux value and the source.
- `t3-kconfig.tsv`: the config symbols and how to check them.
- `t4-flip-and-buffers.tsv`: S2 against S3, and the userspace interface.
- `t5-first-test.tsv`: the ranked first-test steps.
- `t6-risks.tsv`: the risks and how to avoid them.
- `0001-arm64-dts-apple-t7001-add-disp0.patch`: the device-tree patch (t7001.dtsi and t7001-j81.dts).
- `0002-drm-adbe-give-the-a8x-its-own-panel-size.patch`: optional; the A8X panel size (driver, binding, t7001.dtsi), on top of 0001.
