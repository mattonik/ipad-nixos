# Research request 67 result: Apple queues its first 3D job the way we do, but through META's uncached window; the record itself was never read and can be

Offline only. Nothing touched the hardware.

## Sources

- **The context:**
  - `notes/2026-11-30-j81-ipados-3d-capture-findings.md` and the battery log's run 23–29 sections (values from phone photos; digits marked uncertain stay uncertain);
  - `ipados/` (the print cave);
  - module h97 and `j81_f3a_build.py`.
- **Earlier decodes:**
  - request 22: the kext's firmware-address translator `0x6691704`, `(u32)(va + 0x40000000) | region`;
  - the META segment-2 reading (base `0x40000000`, limit `0x1ffff000`, buffer `+0`; META boots from `0x40000000`);
  - requests 61, 65 and 66.
- **Orchard Linux `9d08503bd9`** (request 61's context):
  - `s8003_meta_addr` ("the root memory is reached through META's uncached range, the rest through its cached one");
  - `S8003_ROOT_VA = 0xe1c3200000`, `S8003_SHARED_VA = 0xe1c0200000`;
  - `s8003_channel_init`, `s8003_publish`;
  - the A8 note "channel `0x43318200`, PM control `0x4331c000`" (uncached window).

## Tags

- **code**.
- **capture**.
- **orchard**.
- **inferred**.

## Short answer

### 1. Decoding the capture (t1)

**The ring entry is `{engine 1, META address of the channel head A, pointer-ring end 2}`.**
- **Word 1 is the kext translator's output with region `0x40000000`:** META segment 2, the uncached window.
  - `0xe1c3200080` → `(0xc3200080 + 0x40000000) | 0x40000000` = `0x43200080`. So "bit 31 cleared" is the window choice, not an encoding quirk.
  - A lies in Orchard's root memory (`0xe1c3200000`).
- **The three boots show three channel heads 0x80 apart:** three 3D channels, each on its first job.
- **Word 2 (the doorbell's `x2`) is the pointer-ring end in words,** as Orchard's `s8003_publish` writes it: one job = the pair {command, record}. So "stamp 2" means "first job of this channel", not a special job type.

**A is the 0x40-byte channel head, laid out like Orchard's** (`s8003_channel_init`):
- `+0x00`/`+0x04`/`+0x08` are the cached-window META addresses of B (control block), C (pointer ring) and D (stamps/TQ), all in Orchard's shared memory (`0xe1c0200000`).
- `+0x18` = `0xffffffff`, as Orchard and we write.
- **Unknown:** `+0x0c` (3 or 0; we write 4), `+0x14` = `0x24`, `+0x1c`/`+0x24`/`+0x38` = 1, and `+0x2c` = `0x43335e80`, an uncached pointer to another root object.

**B and C:**
- **B** holds the watermarks (`+0x10`, `+0x20` = 2) and the pointer-ring size at `+0x50` (`0x144`; ours is 16).
- **C** holds the first pointer pair **{command `0x432bc000`, record `0x43234000`}**: uncached addresses in root.

**The lane size table** is the per-engine record sizes rounded up to `0x40`:

| Size | What |
|---|---|
| `0x580` | TA (`0x560`) |
| `0x8c0` | 3D, the A9 form, as ours |
| `0x600` | unknown, a fourth engine (inferred) |
| `0x2c0` | compute (`0x290`) |
| `0x40` ×4 | commands |

**The channel object's `0x24 0x90 0x1440`** = 36-byte entries × 144 = `0x1440` bytes, for an unknown per-channel array.

### 2. Against our job (t2)

**Our queueing matches Apple's:** the same engine number, the same head shape, the same pointer pair, the same end index.

**The one systematic difference is the window (rank 1).**
- **Apple** reaches the channel head, the pointer pair, the command and the record through META's uncached window (`0x4…`). Orchard does the same for root memory, including the PM control block and its S record.
- **We** use the cached window (`0xc…`) for everything: builder `FW = 0xC0000000`, module `F3_META`.

**Why it could hold the pixel task (inferred):** the firmware reads, through its data cache, objects written behind its back by the host or by the GPU. The case that matters is the S record the TA's PM context store fills and the 3D start loads back.

**Against it:**
- the register values the start loads from our record read back right;
- `0x230` differs between empty and triangle scenes;

so it is not proven.

**Rank 2:** the unknown head words (`+0x0c`, `+0x14`, `+0x1c`, `+0x24`, `+0x2c`, `+0x38`). The lanes accept our head as it is.

**The record itself, the decisive comparison, was not captured.**

### 3. The stamp-2 job

**It is a channel's first job, not a recognised special type.**
- **The "nearly empty buffers" are B and C,** a control block and a pointer ring, which are near-empty by nature.
- **The job's record (`0x43234000`) and command (`0x432bc000`) were never dumped,** so whether it is a warm-up, a zero-tile render or a real first frame is **unknown**.
- **Request 65's decode of the 3D start shows one fresh-start path** gated only on four record words (`W+0x6d8`/`0x7f0`/`0x7f4`/`0x878`). Nothing there singles out a channel's first job.

### 4. The ring entry and address spaces

**Word 1 is a META address, not a GPU VA:**
- the translator `(u32)(va + 0x40000000) | region` (request 22);
- region `0x40000000` = segment 2 (base `0x40000000`, 512 MiB), over the same buffer as region `0xc0000000`.

**Our blob uses the same translator with region `0xc0000000`** for every pointer: the ring-entry channel address, the head's CTL/RING/TQ, the pointer pair, the microsequence arguments, the PM control block. **Our PM list pointers are cached, as Orchard's (correct).**

**Segment 2's outgoing address was never read** (`OUTA0`/`OUTA1`; on the read list of the 2026-11-26 first-boot result). That it covers our heap is inferred from META booting at `0x40000000` = buffer `+0` and from Apple's `0x432…` addresses. That is why experiment 1a comes first.

### 5. Experiments (t3, t4)

| Rank | What | Expected | Risk |
|---|---|---|---|
| 1a | uncached window, compute shot only (blob flag bit 6, `f3_root()` in place of `F3_META()` at five sites) | spin256prog still passes | medium: a META fault stops the firmware if segment 2 does not cover our heap |
| 1b | the same for the TA and 3D channels, the CMD_WAIT stamp and the PM control block / S record; g2-clear32, then g5i | 3D stamp 1 / target written = cache staleness was the blocker | medium |
| 2 | Apple's head words (`+0x0c` = 3, `+0x14` = `0x24`, `+0x1c` = `+0x24` = `+0x38` = 1) | any change in the stamp or g2ctx | low to medium |
| 3 | compute cut-off: request 63's CLK_STATUS bit 10 poll `{0x0000800a, 0x400, 0}` after the `0x4a0` poll, gated on batch CK's read-only CLK_STATUS samples | spin4096 without padding | medium (no timeout) |

### 6. The cheapest way to Apple's real record

**Read it in the existing 30-second window.** The capture already has everything needed: C's pair gives the record and command addresses, and A's kernel VA gives the root mapping.
- **Kernel VA of a root object** = kernel VA(A) + (low32(GPU VA) − low32(GPU VA of A)), where low32(GPU VA) = `(meta & 0x3fffffff) − 0x40000000` mod 2³². This assumes root is one contiguous kernel mapping (A's kernel VA is page offset `0x80`, like its GPU VA).
- **For run 26:** record = A + `0x33f80`, command = A + `0xbbf80`.
- **The print cave should compute this per boot from `[C]` and `[C+4]`, then print `0x8c0` + `0x40` bytes.** One boot that reaches the first doorbell gives the record, the decisive comparison.
- **A wrong assumption reads unmapped memory:** a kernel panic, the same class as before.

**Offline:** the dyld shared cache of the 19H394 iPad5,3 IPSW (on the NAS, request 62), image `/System/Library/Extensions/AGXMetalA8X.bundle/AGXMetalA8X`. It has the user-side command and streams, not the firmware record (request 62's recipe).

**Not found:** no boot-arg or debug path dumps the record (request 66). The ~30 s palera1n restart also happens with no patch, so its cause is outside our probe (unknown).

## Files

- `t1-field-decode.tsv`.
- `t2-diff.tsv`.
- `t3-experiments.tsv`.
- `t4-module-changes.md`.
- `SHA256SUMS`.
