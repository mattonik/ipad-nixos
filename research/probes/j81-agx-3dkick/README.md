# J81 AGX 3D doorbell snapshot (stage 1)

## Purpose

This is a one-shot, temporary iPadOS probe for the J81 3D stall (request 66; the plan is in `research/j81-proposal-clock-capture/`). At iPadOS's first 3D job, it reports:

- Apple's GPU clock modes (CLK_CTRL);
- which units are clocked (CLK_STATUS);
- MMU idleness (SIDEKICK_IDLE);
- EVENT_STATUS;
- the doorbell's arguments, and the 3D ring entry and channel block words that stage 2 needs.

**Linux batch CK reads the same four registers at our stall.** If Apple has ISP, TSP, PBE or IPP on AUTO or ON where we have OFF, that is the cause.

It replaces the single instruction `mov w9, #0x11` at the exact 19H394 `com.apple.AGXG4G` site `0xfffffff006690ff8`. That instruction comes right before the 3D MTS doorbell store `str w9, [x8, #0xb00]`, in the lane class's vtable slot `0x148` (vtable `0xfffffff006f2de28`; TA `0x140`, compute `0x150`).

The replacement is a plain `b` to a 30-word cave. The cave:
- reads R0 + `0x0000`, `0x0004`, `0x0008`, `0x000c`, `0x03c8` and `0x0130` first;
- then reads the ring entry the kext has just written (`[x19+0x2d8]`/`[x19+0x2e0]`);
- then reads the channel block pointer `[x23+0x120]` and five block words (`+0x140`, `+0x200`–`+0x20c`, only if the pointer is non-zero);
- then deliberately faults on `0x3d00`, with `brk #0x3d00` as a fallback.

**It makes no store, MMIO write, call or system-register write**, and it never returns, so the 3D doorbell is never rung. The panic report's register dump carries every value.

| Capture result | Meaning |
| --- | --- |
| `far` = `0x3d00`, `pc` in the cave | a full snapshot; decode with `decode_panic.py` |
| `far` ≠ `0x3d00`, `pc` in the cave | a pointer read faulted (the faulting address is `far`); x0–x5 (the register reads) are still valid |
| a panic elsewhere, or a normal boot | the patch did not run, or something else failed first; no conclusion |

The planned panic is the expected outcome. iPadOS stops at its first 3D job, early in the UI start, then reboots. A hard reset returns the iPad to normal iPadOS, because the patch exists only for this palera1n boot.

## The site, checked against our 19H394 kernelcache (UUID `CC26BE6A-292B-3759-9ED0-290BCF18B090`)

| Unslid address | Word | Instruction |
| --- | --- | --- |
| `…0fec` | `34000160` | `cbz w0, …1018` |
| `…0ff0` | `f940d668` | `ldr x8, [x19, #0x1a8]` |
| `…0ff4` | `f9468908` | `ldr x8, [x8, #0xd10]` (R0) |
| `…0ff8` | `52800229` | `mov w9, #0x11`: **patched to `b cave`** |
| `…0ffc` | `b90b0109` | `str w9, [x8, #0xb00]` (the doorbell; never reached) |
| `…1000` | `a9457bfd` | `ldp x29, x30, [sp, #0x50]` |

- **The 6-word signature occurs once in the whole kernelcache.** The TA and compute doorbells differ in the `mov` immediate (`0x10`, `0x12`).
- **Every path to the doorbell passes `…0ff0`,** including the Fender-retry path at `…1044`.
- **The displaced instruction needs no relocation.** It is not PC-relative, and the cave never returns.
- **At the patch point:**
  - `x8` = R0;
  - `x19` = the lane object;
  - `x23` = the doorbell's `x1`, the channel object. It is the second argument of the ring-entry writer `0xfffffff00668a6f8`, which writes entry `{1, FW VA of [x23+0x120], x2}` and advances the 8-bit producer.
  - `x20`–`x22` = the doorbell's `x4`, `x3`, `x2` (`x2` is the job's stamp value). The writer does not use `x3`/`x4`; their meaning is unknown.

## Files

| File | What |
| --- | --- |
| `j81_agx3dkick_shell.S` | the cave; `-DJ81_AGX3DKICK_HOSTTEST` swaps the fault for a branch to the host harness |
| `j81_agx3dkick_capture.c` | the KPF component: UUID, Darwin 21.6 / XNU 8020.241.42~8 gate, exact single match in AGXG4G `__TEXT_EXEC,__text`, re-check at finish, branch range, device flag `J81_AGX3DKICK_DEVICE_BUILD` |
| `j81-agx3dkick-hosttest.c`, `j81-agx3dkick-hosttest-wrap.S` | native arm64 test with fake RGX, lane, ring, channel and block memory |
| `test_cave_contract.py` | static contracts: loads only, register reads first, bounded block reads, planned fault, exact patch |
| `decode_panic.py` | decodes a panic report (or `--self-test` on a synthetic one) |

## Offline checks (run on this Mac; they do not need the iPad)

```bash
cd research/probes/j81-agx-3dkick
clang -Wall -Wextra -O1 -DJ81_AGX3DKICK_HOSTTEST -o /tmp/agx3dkick-hosttest j81_agx3dkick_shell.S j81-agx3dkick-hosttest-wrap.S j81-agx3dkick-hosttest.c && /tmp/agx3dkick-hosttest
```

```bash
python3 -I research/probes/j81-agx-3dkick/test_cave_contract.py
```

```bash
python3 -I research/probes/j81-agx-3dkick/decode_panic.py --self-test
```

**Results on 2026-11-30:** all three pass.

**The host test was shown to fail.** Each of four mutations of the cave made it fail:
- reading `0x3c4` instead of `0x3c8`;
- the ring index off by one;
- the wrong entry word;
- the null-block guard removed (this one crashes the test).

**What these tests do not establish:** mocked memory says nothing about the real kernel objects, MMIO side effects, exception handling, or the panic report's exact format on 19H394.

## Before a device run (not done)

1. **Build in the Pongo environment used for the earlier probes** (reference checkout `e98323f8…`): component `j81_agx3dkick_capture`, `KPF_CFLAGS=-DJ81_AGX3DKICK_DEVICE_BUILD`. Store the module privately under `artifacts/live/private/j81-ios-agx-3dkick/` with its SHA-256.
2. **Run the native KPF harness** as for `j81-agx-postpower-panic`. It must:
   - accept the retained 19H394 kernel;
   - refuse an altered UUID, a missing site, a duplicated site, and the 19H422 image.

   It must also show the patched word is `b` to the cave, and that nothing else changed.
3. **Independent review of the cave and component.** Both earlier probe READMEs require this.

## Run (Martin; with the iPad in DFU)

```bash
cd /Users/martinp/Work/Sandbox/ipadlinux/ipad-nixos
```

```bash
shasum -a 256 -c artifacts/live/private/j81-ios-agx-3dkick/SHA256SUMS
```

```bash
sudo boot/vendor/palera1n-macos-arm64 --rootless --override-kpf artifacts/live/private/j81-ios-agx-3dkick/agx-3dkick-panic --debug-logging
```

Record any `J81_AGX3DKICK_EMIT` and `J81_AGX3DKICK_PATCH` lines from the palera1n output. After the reboot, unlock and reconnect the iPad, then retrieve the newest `panic-full-*.ips` report (Settings › Privacy › Analytics data, or `idevicecrashreport`) into a fresh private directory:

```bash
umask 077; mkdir -p artifacts/live/private/j81-ios-agx-3dkick-01
```

```bash
idevicecrashreport -e -k artifacts/live/private/j81-ios-agx-3dkick-01
```

```bash
python3 -I research/probes/j81-agx-3dkick/decode_panic.py artifacts/live/private/j81-ios-agx-3dkick-01/<panic-full-….ips>
```

**Keep the report private.** It is Apple and device data. Only the decoded register values and field names go into a research note.
