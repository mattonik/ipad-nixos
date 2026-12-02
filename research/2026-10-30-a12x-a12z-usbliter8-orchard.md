# A12X/A12Z, usbliter8 and OrchardLinux assessment

Date: 2026-10-30

## Bottom line

There is now a credible *research path* to Linux on the A12X iPad Pro, but
there is still no public, runnable A12X/A12Z boot chain.

The situation has improved since the September assessment in
`research/t7001-handoff-options.md`:

- `usbliter8` proves its SecureROM technique on A12/T8020 and A13/T8030, and
  explicitly says A12X/A12Z support is theoretically possible, but its source
  still has no T8027/CPID `0x8027` target.
- `l41ka` is a newer A12/A13 Pongo loader. It contains the beginnings of a
  T8027 target, including USB, DART and SRAM addresses, but the target returns
  immediately and is not dispatched. Its public README says T8027 support is
  in progress; neither the public branch nor the recently active forks
  complete it.
- `badapple` now demonstrates a substantial mainline-Linux stack on A12/T8020,
  including display, touch, USB, storage, SMP, cpufreq, Wi-Fi and Bluetooth.
  This is the closest Linux reference for an A12X/T8027 port, but it is not a
  drop-in A12X device tree or kernel.
- OrchardLinux's `hardware` repository is a software catalogue of device
  profiles and boot/runtime resources, not exploit hardware. Its current
  profiles use `checkm8-pongo` and cover A7-A10-era devices; it has no T8027,
  A12X, `usbliter8` or iPad8 profile. Orchard is useful as the eventual
  packaging/orchestration layer, not as the missing entry point.

The first go/no-go gate is therefore a stable T8027 SecureROM exploit. Until
that exists, kernel work and Orchard integration cannot be validated on the
device.

## Target identity

A12X and A12Z iPad Pros use the T8027 SecureROM target, CPID `0x8027`, and the
same listed SecureROM revision. This makes a shared exploit target plausible,
while board support remains model-specific.

The public catalog lists the following retail iPad Pro boards on T8027. The
Developer Transition Kit is also T8027, but is not an iPad target.

| Generation | SoC | Models | Boards / DFU BDIDs |
|---|---|---|---|
| iPad Pro 11-inch (1st generation) | A12X | iPad8,1--iPad8,4 | J317 `0x0c`, J317x `0x1c`, J318 `0x0e`, J318x `0x1e` |
| iPad Pro 12.9-inch (3rd generation) | A12X | iPad8,5 through iPad8,8 | J320/J320x/J321/J321x |
| iPad Pro 11-inch (2nd generation) | A12Z | iPad8,9 and iPad8,10 | J417 `0x3c`, J418 `0x3e` |
| iPad Pro 12.9-inch (4th generation) | A12Z | iPad8,11 and iPad8,12 | J420 `0x38`, J421 `0x3a` |

Source: public [ipsw.me device catalog](https://api.ipsw.me/v4/devices),
queried 2026-12-02.

The exact model and BDID should be captured from DFU before choosing a board
device tree. The exploit layer should be developed for T8027 first; the first
Linux board target should be only the device actually owned, rather than all
six boards.

Source: [The Apple Wiki SecureROM table](https://theapplewiki.com/wiki/SecureROM).

## usbliter8 audit

The original repository is no longer available at its old URL. The surviving
source mirrors agree on the current scope:

- supported targets are A12/T8020, A13/T8030 and S4/S5/T8006;
- A12X/A12Z support is described as theoretically possible but unimplemented;
- the exploit requires low-level malformed USB SETUP traffic, so it runs from
  an RP2350 board rather than a normal host USB stack;
- `exploit.c` dispatches only CPIDs `0x8020`, `0x8006` and `0x8030`;
- T8020 uses target-specific heap, SRAM, ROM, USB, ROP and shellcode offsets.

Adding `case 0x8027` is therefore not a port. T8027 needs its own SecureROM
analysis, memory layout, overwrite location, gadgets, USB controller setup,
payload offsets and cleanup path.

I also checked the changed `exploit.c` files in 27 modified forks from the
largest visible mirror network. None added T8027, CPID `0x8027`, A12X or A12Z
support.

Source: [JoshAtticus/usbliter8 mirror](https://github.com/JoshAtticus/usbliter8).

## RP2350 hardware

The simplest appropriate development board is the Waveshare RP2350-USB-A:

- RP2350A with a dedicated USB-A PIO port;
- USB full-speed host/device support;
- it is the reference board used by the public usbliter8 and l41ka work;
- Waveshare documents removal of R13 when USB host hot-plug is required. That
  modification also prevents using the PIO port as a USB device.

Because the iPad Pro is USB-C, the conservative physical setup is the USB-A
receptacle board and a known-good USB-A-to-USB-C data cable. This is an
engineering inference from the board interface and iPad connector, not a
demonstrated T8027 configuration. Avoid treating the stock usbliter8 UF2 as
A12X-capable: it can identify an unsupported DFU target, but it cannot pwn it.

Buying the board does not create T8027 support. It is justified only as an
inexpensive development platform for contributing to the missing target, or
after working T8027 firmware appears.

Sources: [Waveshare RP2350-USB-A product page](https://www.waveshare.com/product/rp2350-usb-a.htm),
[board wiki and R13 note](https://www.waveshare.com/wiki/RP2350-USB-A).

## l41ka: the best current exploit-side lead

`0cyn/l41ka` independently loads Pongo on A12 and A13 using an RP2350. Its
public T8027 scaffold is the strongest concrete sign of ongoing A12X/A12Z
work. It records:

- payload physical address `0x19c384000`;
- SRAM base `0x19c000000`;
- USB complex `0x25d000000` and DWC2 `0x25d100000`;
- DART base `0x25d028000` and stream mask `0xf`.

However, `T8027()` ends with `return 0` without preparing, writing or booting
the payload, and the public payload dispatcher handles only T8020 and T8030.
The device database knowing all iPad8 board IDs does not change that. Four
recently active forks checked on 2026-10-30 retain the same inert stub.

This is the most sensible project to watch or contribute T8027 work to. It is
not evidence that a private or nearly finished exploit exists, and the public
repository gives no delivery date.

Sources: [l41ka](https://github.com/0cyn/l41ka),
[public T8027 scaffold](https://github.com/0cyn/l41ka/blob/public/src/rom-patcher/iBootPatcherSetup.cpp),
[device database](https://github.com/0cyn/l41ka/blob/public/src/control/AppleDeviceDatabase.cpp).

## badapple: the closest Linux reference

`kieroid/badapple` is more relevant than Orchard for the post-exploit port.
It boots mainline Linux on an iPhone XS Max (A12/T8020) through:

1. usbliter8 SecureROM execution;
2. a patched iBSS;
3. device tree and trust cache loading;
4. m1n1 in place of the restore kernelcache;
5. a 16 KiB-page Linux kernel and initramfs.

Its kernel and m1n1 work cover many of the blocks T8027 will need: AIC, DART,
SART, ANS/NVMe, USB, display, touch, PCIe, Wi-Fi, thermals and cpufreq. A12X
shares the Vortex/Tempest generation, so this is a strong sibling reference,
but T8027 addresses, interrupt topology, CPU layout, ADT data and board
peripherals still need measurement and validation. A T8020 device tree must
not be booted unchanged on T8027.

Source: [kieroid/badapple](https://github.com/kieroid/badapple).

## OrchardLinux assessment

OrchardLinux is useful, but at the end of this path rather than the beginning.
Its current `hardware` tree consists of device manifests, patches and boot
resources. Every current manifest declares the `checkm8-pongo` method, with
CPIDs from A7 through A10-era targets. There is no iPad8/T8027 manifest and no
usbliter8 boot method.

The repository has already started absorbing this project's J81/Air 2 work,
which makes it a credible long-term home for a working A12X profile. It does
not supply any of the three missing foundations:

1. stable T8027 SecureROM execution;
2. a T8027-capable pre-boot/m1n1 chain;
3. a T8027 plus J320/J321/J420/J421 Linux platform port.

Only after a minimal kernel boots should Orchard gain a new usbliter8/l41ka
method, T8027 device manifests and the matching payload/kernel resources.

Sources: [OrchardLinux/hardware](https://github.com/OrchardLinux/hardware),
[current J81 manifest](https://github.com/OrchardLinux/hardware/blob/main/devices/j81/device.toml),
[J81 integration commit](https://github.com/OrchardLinux/hardware/commit/4bf26bac34b2270660ad71eb59c005266dd4f3d2).

## Recommended path and gates

### Gate 0: identify the owned board

Capture CPID, BDID, SRTG, product type and board config in normal/DFU mode.
Expected CPID is `0x8027`; the other values decide whether the first board
port is J320/J321 or J420/J421. This step is read-only.

### Gate 1: T8027 pwned DFU

Work upstream with l41ka or usbliter8 rather than creating a third exploit
fork. A pass requires repeatable code execution after cold DFU entries and a
reliable arbitrary read/write/execute primitive or equivalent pwned-DFU
state. A device merely being identified by USB is not a pass.

Stop here if that primitive cannot be made stable. No Orchard or kernel work
can compensate for this gate.

### Gate 2: minimal pre-boot execution

Use the proven badapple structure as the primary reference: patched iBSS to
m1n1, initially with no storage writes. A pass is a repeatable serial or USB
console from a small known payload with the correct T8027 memory and DART
setup.

### Gate 3: minimal T8027 Linux

Port only the owned board. Bring up one CPU, RAM, interrupt controller, timer,
USB console and a RAM-only initramfs first. Add SMP, cpufreq, display, storage,
touch, Wi-Fi and charging one subsystem at a time, reusing badapple drivers
only where the hardware and ADT evidence agree.

Keep internal NVMe read-only until the IOMMU, storage and shutdown paths are
repeatably stable. Do not modify SEP, restore, activation or Face ID data.

### Gate 4: Orchard integration

Once the same minimal kernel can be booted manually on repeated cold starts,
add an Orchard T8027 profile and boot method. Orchard then becomes valuable
for reproducible artifact selection, installation and user-facing workflow.

## Decision

Proceed only as an exploit and platform-port research project, not as a
short-term way to install Omarchy on the iPad.

The smallest sensible investment is one RP2350-USB-A board and a data-capable
USB-A-to-C cable, but purchasing even that can wait until someone is ready to
work on Gate 1. The highest-value next action is to coordinate with l41ka's
author around the public T8027 scaffold. Do not fork Orchard first.

Compared with September, the outlook has moved from "no practical path" to
"a credible but difficult path with two unproven gates": T8027 SecureROM
execution and a T8027 Linux/board port. Neither is publicly complete today.

## Rejected leads

Two repositories found during the search were not treated as evidence:

- `failbr34k/USBurst` identifies A12Z with the wrong CPID, calls the target
  controller DWC3 while the relevant public work uses DWC2, and labels x86-64
  bytes as ARM64 shellcode. It is not a demonstrated exploit.
- `Cyber-Scholar/usbliter8` is an iBoot patchfinder, not a SecureROM entry
  exploit. Its A12X/A12Z claims do not provide pwned DFU and have no published
  device validation artifacts.

These may contain ideas worth independently checking, but they do not change
any gate above.

## December 2026 update: a bounded contributor brief

A fresh public check still finds no demonstrated T8027 pwned-DFU state or
custom-OS boot. The original usbliter8 code continues to list A12X/A12Z as
theoretical rather than implemented. A newer third-party iBoot patchfinder
does contain A12X/A12Z offsets for specific iPadOS builds. That is useful
static post-exploit work, but it does not provide the missing SecureROM entry
primitive or a hardware boot report.

Sources: [usbliter8 mirror](https://github.com/TequilaDash/usbliter8-backup),
[A12X/A12Z iBoot offsets](https://github.com/Trussh/usbliter8/blob/main/OFFSETS.md).

### Scope

This is a public-artifact, software-only contribution plan. It deliberately
does not attempt live exploitation, signature bypass delivery, restoration,
activation bypass, SEP work, or writes to an iPad. Its output is a dossier an
upstream maintainer can use to decide whether T8027 enablement is tractable.

### Stage 0 result: target inventory (2026-12-02)

The first evidence pass corrected a gap in the earlier note: its table named
only the 12.9-inch iPads, while the same T8027 target also covers the 11-inch
A12X and A12Z models above. The local Orchard catalog has pinned public IPSW
metadata for the six 12.9-inch boards, but does not yet inventory J317/J318 or
J417/J418. It is therefore not sufficient to select the user's owned device.

The user identified the physical model as **A1876**, the Wi-Fi 12.9-inch
third-generation iPad Pro family.  That is enough to rule out cellular and
11-inch boards, but it does *not* uniquely identify a board configuration:

| Capacity | product type | board config | BDID |
|---|---|---|---:|
| 64/256/512 GB | iPad8,5 | J320AP | `0x08` |
| 1 TB | iPad8,6 | J320xAP | `0x18` |

The user confirmed their A1876 is the **256 GB Wi-Fi model**.  The target is
therefore exactly **J320 / iPad8,5 / J320AP / BDID `0x08`**, not J320x.  The
J320 findings below are now board-matched evidence for the owned iPad.  Keep
J320x separate for any future 1-TB model rather than treating the two boards
as binary-equivalent.

### Stage 1 result: J320 public-boot-image and platform inventory (2026-12-02)

This is an offline, public-artifact result.  It establishes board facts and
does **not** establish a usable T8027 SecureROM exploit, code execution, or a
bootable custom image.

#### Provenance

The local Orchard catalog pins this Apple restore image and its boot members:

| item | value |
|---|---|
| IPSW | iPadOS 18.6.2, build `22G100`, [Apple CDN restore image](https://updates.cdn-apple.com/2025SummerFCS/fullrestores/093-21358/FEA95F7D-FC7C-4E21-AAE8-942625B9980F/iPad_Pro_A12X_A12Z_18.6.2_22G100_Restore.ipsw) |
| IPSW SHA-256 | `0deb40dd41973bb078c519d8ac2b52cff9caeee32613dbdf52cde432da7926cf` |
| BuildManifest SHA-256 | `8e39e98e2cf69b1235103c29738dd0a1f11165ecbcb7e554cff77ba87a221dbe` |
| J320 iBSS member / SHA-256 | `Firmware/dfu/iBSS.j320.RELEASE.im4p` / `bb885a8b180de69b0a0b71f1c28d04e8d395643df2b14ba2ef32a3bab6740ff8` |
| J320 iBEC member / SHA-256 | `Firmware/dfu/iBEC.j320.RELEASE.im4p` / `5a4bbc04d8ef80abbbc05bb5698b7815be042319a283f57dc048766b82da143c` |
| J320 DeviceTree member / SHA-256 | `Firmware/all_flash/DeviceTree.j320ap.im4p` / `72436ab3e586af6a1479b3fb39e31f72eba886b6d1c20cda4e6b528b43df44df` |

Only 1.6 MB of the public IPSW was range-read to verify and recover the J320
iBEC member.  Its IM4P payload is 2,207,936 bytes, SHA-256
`80adf9424eb93b1ff74e75bc182b37c6bc8a2a1c94e553946d91e9c19b377c1a`.
It contains the direct strings `iBoot for j320` and `iBoot-11881.140.96`.
That verifies this artifact is a J320 iBoot-stage input; it says nothing about
an exploitability claim or a way to alter its verified-boot policy.

#### Direct J320 DeviceTree observations

The same exact IPSW's board DeviceTree supplies the following observations.
They are deliberately recorded at the compatible/property level where a
driver port can reproduce them, without guessing a register meaning from a
similar SoC.

| block | direct J320 observation | porting value |
|---|---|---|
| Interrupt controller | `aic` has `compatible = aic,1`, `aic-version = 2`, and `#main-cpus = 8` | T8027 needs its own AIC/CPU-topology validation, not an assumed T8020 layout. |
| USB | `usb3-phy` is `usb3-phy,t8027`; `usb-drd0` is `usb-drd,t8027`, with a dedicated `dart-usb0` | USB is explicitly board-described and has its own DMA boundary. |
| PCIe | `apcie` is `apcie,t8027`, has four ports, and exposes an MSI address/vector-offset property | A future port must use this controller's data, rather than reuse the Air 2 PCIe route. |
| PCIe DART | `dart-apcie0` names `dart,t8020`, has `manual-availability`, `vm-offset`, `vm-base`, `vm-size`, and a DeviceTree `page-size` value of `0x1000` | `dart,t8020` is a generic driver-compatible, not a claim that the board is T8020.  The DART page setting must not be conflated with T8027's 16 KiB CPU page size. |
| Storage | `ans` is `iop,ascwrap-v2` and is paired with `sart-ans` | ANS/NVMe needs a board-specific ASC/SART bring-up path. |
| Wi-Fi / Bluetooth | PCIe port 0 contains separate `wlan` and `bluetooth-pcie` functions, both declaring `wlan-pcie,bcm4377`; the board `wlan` node says `module-instance = pinocchioa` | The radio is a PCIe endpoint with two functions.  Future Wi-Fi and Bluetooth work starts from this exact topology, not a USB-radio assumption. |
| Bluetooth control node | `bluetooth` is `compatible = bluetooth,n88`, `transport-encoding = 7`, and supplies power/bootstrap functions | Its control transport and power sequencing must be recovered from the J320 software/ADT path. |
| Touch | SPI3 child is `multi-touch,j320` with `hid-transport,spi` | Touch firmware/configuration is board-specific; do not use a J81 payload. |
| Display | internal and external DisplayPort nodes are `displayport,t8027`; their DARTs are separately named | Display is a separate large porting track, not a prerequisite for proving the early boot chain. |

This closes the *identity and platform-inventory* part of Stage 1 for a
non-1-TB A1876.  It does not close Gate 1: no public result here demonstrates
T8027 pwned DFU.  The next safe software-only unit is an exact J320 iBoot
comparison against an A12 reference, retaining `unknown` where public images
do not expose a defensible answer.

#### Initial A12 reference check

As a deliberately narrow comparison baseline, the public A12 D321 iPhone XS
restore image for iOS 18.7.10 (`22H374`) supplied its iBEC member
`Firmware/dfu/iBEC.d321.RELEASE.im4p` (SHA-256
`79a103466ff2fbc411bb8b79c188c5053bbf3159b9a1493f3b6a1ed3497315cd`).
Its recovered payload identifies itself as `iBoot for d321` and
`iBoot-11881.140.96.700.4`; J320 identifies itself as
`iBoot-11881.140.96`.  The two images both contain the static interface names
`secure-boot`, `chosen/iBoot`, `iboot-handoff`, `secure-boot-hashes`,
`arm-io/dart-%s`, `dart-tunables-instance-%d`, `dart-ane`, `dart-aop`, and
`dart-sio`.

This supports one limited conclusion: an A12 iBoot is a sensible *semantic*
reference for how these named handoff and DART concepts fit together.  It
does **not** establish equal code, binary offsets, load addresses, DART
register addresses, or SecureROM behaviour.  The T8027 image has explicit
`t8027`, `j320`, and `j320x` identifiers where the A12 reference names
`t8020` and `d321`; every such machine-specific value remains T8027 work.

#### J320 versus J320x scope check

The A1876 model number spans J320 and the 1-TB J320x, so both board
DeviceTrees from the same `22G100` IPSW were compared as raw property maps.
The result is unusually clean: both have **305 node paths**, with no
node-only-on-one-board case, and only **10** properties differ.  The changes
are the root identity (`J320AP`/`iPad8,5` versus `J320xAP`/`iPad8,6`), build
timestamp/product identifier, PMP DRAM capacity, and memory-related XNU
defaults (`kern.max_task_pmem`, `kern.maxvnodes`, and
`device-perf-memory-class`).

Therefore the Stage 1 USB, PCIe, DART, ANS, radio, touch, and display
*topology* above applies to either capacity variant for this image.  Memory
configuration and every boot component remain board-specific: a future
J320x implementation must use its `j320x` boot images and retain its own
memory settings rather than treating the two boards as binary-equivalent.

### Stage 2 result: public T8027 scaffold audit against J320 (2026-12-02)

This audit tests the hardware-location *claims* in l41ka's public T8027
scaffold against the exact J320 public DeviceTree/iBEC above.  It does not
run the scaffold, send DFU traffic, modify the iPad, or infer an exploit from
an address match.

#### What the public scaffold actually implements

The source has a `T8027()` function which declares a payload location and a
USB/DART offset record, then returns success immediately.  The public payload
dispatcher and uploaded-payload-address selector have cases only for CPID
`0x8020` and `0x8030`; `0x8027` reaches `NOT_SUPPORTED`.  Its separate device
database does correctly identify J320 as `iPad8,5`, BDID `0x08`, CPID `0x8027`.

So the database and the constants are a **scaffold**, not an executable T8027
path.  In particular, there is no public T8027 payload preparation, transfer,
control-flow handoff, or result report to qualify on hardware.

Sources: [T8027 declaration and immediate return](https://github.com/0cyn/l41ka/blob/public/src/rom-patcher/iBootPatcherSetup.cpp#L189-L208),
[public dispatcher](https://github.com/0cyn/l41ka/blob/public/src/rom-patcher/iBootPatcherSetup.cpp#L302-L337),
and [J320 database entry](https://github.com/0cyn/l41ka/blob/public/src/control/AppleDeviceDatabase.cpp#L128-L139).

#### Constant-by-constant evidence ledger

| public scaffold claim | exact J320 public-artifact observation | disposition |
|---|---|---|
| USB DART at `0x25d028000` | The J320 `dart-usb0` register ranges include the corresponding bus window, and `defaults/pmap-io-ranges` contains a 16 KiB `TRADDART` protected-I/O range beginning exactly at physical `0x25d028000`. | **Verified as a J320 hardware range.** This does not verify the scaffold's programming sequence. |
| USB complex at `0x25d000000` | J320 has `usb-drd0`, `usb3-phy`, and `dart-usb0` in the expected `0x25d…` physical region; the exposed USB-DRD subranges begin at `0x25d010000`. | **Compatible, not exact.** The public DeviceTree exposes children rather than a semantic `usb_complex` parent register. |
| DART stream mask `0xf` | `dart-usb0` has `sids = 0x0f`. | **Numerically compatible only.** A DeviceTree SID value does not by itself prove the scaffold's TLB-mask interpretation. |
| SRAM base `0x19c000000` | This 64-bit literal occurs five times in the recovered J320 iBEC, and also in the A12/D321 reference. | **Observed but unassigned.** Static occurrence is not proof that this is the required ROM-stage scratch/SRAM contract. |
| USB clock location | The claimed clock literal occurs once in the J320 iBEC and once in the A12 reference. | **Observed but unassigned.** It is not tied to a named clock operation by this pass. |
| USB PHY, DWC2, and payload locations | The exact literals are not present as whole 64-bit DeviceTree/iBEC values, aside from the USB-region evidence above. | **Unknown, not contradicted.** These belong to the pre-iBoot/ROM contract and may not be represented in an iBoot-supplied DeviceTree. |
| T8027 delivery/control flow | The target function returns before using its record, and the public dispatcher rejects CPID `0x8027`. | **Contradicted as an executable-path claim.** It is not a runnable T8027 implementation. |

#### Go/no-go conclusion

The audit strengthens, but sharply bounds, the lead: at least the USB-DART
location is independently correct for the user's exact board, and the board
is correctly enumerated.  It does **not** reduce the central blocker.  The
missing work is the target-specific SecureROM/DFU execution and a validated
handoff contract; it cannot be supplied by a Linux device tree, iBoot strings,
or by adding a J320 entry to a device database.

The appropriate next software-only contribution is an upstream-facing
evidence packet containing this ledger and the raw J320 provenance.  Do not
turn the declared constants into an iPad test until an upstream-maintained
T8027 execution path exists and its author specifies a safe qualification
procedure.

### Stage 3 result: bounded safe static search (2026-12-02)

The static search continued after the scaffold audit.  Its scope was public,
read-only material only: Apple IPSW members, public source trees and public
SecureROM-reference collections.  It did not execute an image, communicate
with the iPad, or look for a way to bypass verified boot.

| question | result | confidence and limit |
|---|---|---|
| Has a visible l41ka fork added an executable T8027 path? | **No visible evidence.** All 17 forks returned by GitHub's public fork API had the same SHA-256 (`d58943a…2c3f140`) for `src/rom-patcher/iBootPatcherSetup.cpp` as upstream.  None had a `case 0x8027` in its public dispatcher. | Strong for that file on each fork's default `public` branch at the time checked.  It says nothing about private, deleted or unpushed work. |
| Is a public T8027 SecureROM dump available in the searched reference collections? | **Not found.** The public SecureROM collection found in the search lists A11, A10, A8X and older ROMs, not T8027. | Bounded negative result, not a claim that no copy exists anywhere.  Search terms were `T8027 SecureROM dump`, `T8027 bootrom`, and A12X/J320 GitHub variants. |
| Can public J320 IPSW files substitute for a SecureROM dump? | **No.** They provide iBSS/iBEC and the iBoot-supplied DeviceTree, which execute *after* SecureROM. | Direct artifact-boundary observation.  They are valuable for board mapping but cannot reveal ROM-only heap/DFU control flow or a ROM vulnerability. |
| Is the USB-DART evidence independently corroborated? | **Yes, at the location level only.** A public T8027 iBoot/fsboot log also names its USB bulk DART at `0x25d028000`, matching the J320 DeviceTree result. | Corroborates a hardware mapping; it does not demonstrate T8027 code execution. |

Sources: [public SecureROM collection inventory](https://github.com/userlandkernel/ios-unstripped-kexts),
[public T8027 fsboot log](https://gist.github.com/networkextension/44d8b9d12b66a18f3f1475a822f12c3d), and
[l41ka fork network](https://github.com/0cyn/l41ka/network/members).

#### What remains useful without touching hardware

There is still productive static work, but it has a different purpose from
finding an exploit:

1. Compare J320 iBoot/DeviceTree across several public iPadOS releases to
   separate stable SoC facts from build-specific configuration.
2. Make the J320 evidence packet reproducible (artifact URLs, hashes,
   extraction commands and the limited conclusions above) for an upstream
   maintainer.
3. Re-run this bounded fork/artifact survey when a relevant public T8027
   update appears.

None of those steps can answer the ROM-only questions that block Gate 1.  The
safe static ceiling is now clear: it can make a future T8027 researcher faster
and prevent unsafe guesses, but a verified T8027 DFU execution result must
come from new upstream security research, not from further IPSW inspection.

### Stage 4 result: J320 cross-release platform stability (2026-12-02)

To distinguish stable board facts from one-build configuration, the public
J320 DeviceTree member was read from three Apple restore images:

| iPadOS build | DeviceTree IM4P SHA-256 | parsed nodes |
|---|---|---:|
| 12.4.1 (`16G102`) | `abb5ff0b2252978a23175776acb7473613c504605a95d0fb2a010c2d46518ecb` | 236 |
| 15.7 (`19H12`) | `04da6b47b3ad19d781c9cc4897d908223a5a84a9897eb343bc6d4ad804c06522` | 288 |
| 18.6.2 (`22G100`) | `72436ab3e586af6a1479b3fb39e31f72eba886b6d1c20cda4e6b528b43df44df` | 305 |
| 26.7.3 (`23H131`, currently signed) | `5ae180c8dc6689963299dc31dafb4c5998f555f4be871e17f5dfb48f4336bc9c` | 316 |

These independent public images agree on the following J320 facts:

| platform fact | result across all three releases |
|---|---|
| Interrupt controller | `aic,1` |
| PCIe controller | `apcie,t8027`, four ports, and byte-identical MSI address/vector-offset properties |
| PCIe DART | `dart,t8020`; `page-size`, `vm-offset`, `vm-base`, `vm-size`, and `manual-availability` properties are byte-identical |
| USB-DART physical mapping | `pmap-io-ranges` contains `0x25d028000` in every release |
| Storage controller | `ans` remains `iop,ascwrap-v2` |
| Wi-Fi board identity | `module-instance = pinocchioa` |
| Bluetooth control | `bluetooth,n88`, transport encoding `7` |
| Touch | `multi-touch,j320` plus `hid-transport,spi` |
| Internal display | `displayport,t8027` |

Two apparent changes are documentation traps rather than evidence of new
hardware.  iOS 12's tree does not expose the later-named `usb3-phy`,
`usb-drd0`, and `dart-usb0` nodes, yet it still carries the same USB-DART
physical mapping.  And `sart-ans` changes compatible string from `sart,t8020`
to `sart,coastguard` after iOS 12.  A future port must preserve stable
register/topology evidence and treat a single OS version's node names as
driver-interface detail, not silicon identity.

The matching J320 iBEC members were also obtained without downloading full
IPSWs.  Only the iOS 18 payload is directly recognizable as readable ARM64
code (`iBoot-11881.140.96` after IM4P extraction).  The ordinary iOS 12 and
iOS 15 extracted payloads are opaque rather than recognizable code or an
identified compression stream, so this pass does **not** claim a cross-version
iBoot-code comparison or attempt decryption.  That limitation is itself why
the DeviceTree is the appropriate stable public evidence source.

This considerably raises confidence in the J320 platform inventory and is
useful to any later Linux port.  The currently signed iPadOS 26 image grows
the tree to 316 nodes but preserves every board-critical property in the
table; it was read by a 0.1 MB range request, without downloading the IPSW.
This does not alter the Gate 1 conclusion: stable post-SecureROM hardware
mappings do not reveal or validate a T8027 DFU execution path.

### Inputs to collect

Use one exact, publicly downloadable IPSW for the owned board and one known
T8020 or T8030 reference IPSW from the same iPadOS generation. Record only
public metadata and hashes:

| Artifact | Record | Do not include |
|---|---|---|
| IPSW | URL, build number, product type, SHA-256 | Apple account material or device tickets |
| BuildManifest | component names, board configuration, chip/board identifiers | ECID or activation material |
| iBSS/iBEC/iBoot | filename, encrypted/plain status, file hash, load address and public symbol/offset findings | patched boot images or signing bypasses |
| DeviceTree | public node names, compatibles, `reg`, interrupt and clock records | a copied sibling tree presented as T8027 evidence |
| Kernelcache | version, hash, kext inventory relevant to USB, DART, AIC, storage, display and Wi-Fi | decrypted private assets |

### Dossier template

Fill the following for one board only. `Unknown` is a valid result; do not
infer a value from a different iPad board.

```text
# T8027 target dossier — <product type / board config / IPSW build>

## Provenance
- IPSW URL:
- Build number:
- Product type and board config:
- Source-file SHA-256 values:

## Identity
- CPID (expected 0x8027):
- BDID / board config source:
- SecureROM version string (if publicly visible):
- Connector / DFU transport observations:

## Boot images
| image | filename | encrypted? | load address | SHA-256 | analysis status |
|---|---|---:|---:|---|---|

## Static iBoot comparison
| capability | T8020/T8030 reference | T8027 finding | evidence | confidence |
|---|---|---|---|---|
| image verification path | | | | |
| device-tree handoff | | | | |
| restore-kernel handoff | | | | |
| DART setup | | | | |
| boot-argument parser | | | | |

## Platform inventory
| block | T8027 / board evidence | closest A12 reference | porting implication |
|---|---|---|---|
| CPUs / memory | | | |
| AIC | | | |
| USB | | | |
| DART / SART | | | |
| ANS / NVMe | | | |
| display | | | |
| touch | | | |
| Wi-Fi / Bluetooth | | | |

## Open questions and stop conditions
-
```

### Work order

1. **Reproduce the claimed iBoot offsets offline.** Confirm each candidate
   against the exact public binary and label it direct, inferred or rejected.
   A mismatch is valuable; do not paper over it with a nearby offset.
2. **Make the board-specific ADT/platform inventory.** Compare each record
   with badapple's T8020 references, but preserve the T8027 values as the
   source of truth.
3. **Write a target-difference report.** The report should say exactly which
   inputs a future pre-boot maintainer still needs: SecureROM layout, USB/DART
   assumptions, payload placement, and a hardware reliability report. It must
   not claim that an iBoot offset establishes exploitability.
4. **Send the concise evidence packet upstream.** Prefer a documentation or
   analysis pull request to the existing l41ka/usbliter8 work over a new
   exploit fork. Ask maintainers which missing target facts are actionable.

### Definition of done

The offline dossier is complete when it lets another researcher identify the
exact A12X/Z board/build, reproduce every claimed iBoot offset, and see the
platform differences from its A12 reference without owning the device. It is
not a claim that T8027 code execution exists.

Only an upstream-maintained, repeatable pwned-DFU result on a sacrificial,
backed-up T8027 device opens Gate 2. Until then, stop at documentation and
static comparison; kernel/Orchard packaging has no executable target.
