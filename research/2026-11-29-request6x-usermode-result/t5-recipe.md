# Recipe: extract and decompile the A8X record builders (run locally; outputs stay private)

Our own commands and scripts only. Nothing here goes into Git: the decompiled output is Apple-derived. Flags marked *(check)* are from memory; confirm them with `--help` first.

## 0. Variables

```sh
IPSW=/path/to/the/19H394/iPad5,3/ipsw      # the archive copy; confirm with step 1
W=$HOME/j81-re/19H394                      # private work dir, outside every repo
GH=/path/to/ghidra                         # Ghidra 11.x/12.x (the A10 notes used 12.2 headless)
R62=/path/to/2026-11-29-j81-f3a-usermode-1-result
mkdir -p "$W"
```

## 1. Confirm the IPSW

```sh
ipsw info "$IPSW"                          # expect build 19H394, device iPad5,3 (and iPad5,4)
```

## 2. Kernel side (we already hold this kernelcache; repeat only to match the IPSW)

```sh
ipsw extract --kernel -o "$W/kc" "$IPSW"
ipsw kernel kexts "$W/kc"/*/kernelcache*  | grep -i -E 'AGX|IOAccel'   # expect com.apple.AGXG4G, AGXFirmwareKextG4G, IOAcceleratorFamily2
```

Ghidra on the whole kernelcache, **without auto-analysis**, decompiling only the listed functions (fast):

```sh
mkdir -p "$W/ghidra" "$W/out/kernel"
"$GH/support/analyzeHeadless" "$W/ghidra" kc19h394 \
    -import "$W/kc"/*/kernelcache* -noanalysis \
    -scriptPath "$R62/tools" -postScript DumpFunctions.java "$W/out/kernel" "$R62/tools/kernel-targets.txt"
```

If the Mach-O loader rejects the prelinked kernelcache, import it raw instead (one block, our addresses stay valid):
`-loader BinaryLoader -loader-baseAddr <the VA of file offset 0> -processor AARCH64:LE:64:v8A` *(check the base with `ipsw macho info`)*.

Already known (this request), to confirm in the decompiled output:
- `0xfffffff0066980d4` (vtable `0xfffffff006f2f070` slot `0x1a0`) writes W+`0x58`..`0x1d8` and `0x3a0`..`0x3c8` (t2);
- `0xfffffff00666c06c` (slot `0x108`) fills a kernel command object from the same command struct C;
- next: who calls slot `0x1a0` on this vtable (references to `0xfffffff006f2f070` give the constructor and the object type), whether the record is zeroed first, and which function writes W+`0x5b8`..`0x8a8` (the tail: `0x6b0`, `0x868`).

## 3. User side: the dyld shared cache

```sh
ipsw extract --dyld --dyld-arch arm64 -o "$W/dsc" "$IPSW"         # (check: --dyld-arch)
DSC=$(ls "$W/dsc"/*/dyld_shared_cache_arm64 | head -1)
ipsw dyld info --dylibs "$DSC" | grep -i -E 'AGX|IOAccelerator|Metal\.framework'
ipsw dyld split "$DSC" -o "$W/split"                              # macOS; uses Xcode's dsc_extractor
#   or: ipsw dyld extract "$DSC" AGXMetalA8X -o "$W/img"            (check)
M=$(find "$W/split" -name AGXMetalA8X -type f | head -1)
xcrun llvm-objdump -d --no-show-raw-insn "$M" > "$W/AGXMetalA8X.dis"
```

## 4. Find the command fill in AGXMetalA8X

```sh
python3 -I "$R62/tools/cfind.py" "$W/AGXMetalA8X.dis" --min 6 > "$W/cand.txt"     # default offsets = t3's C fields
python3 -I "$R62/tools/cfind.py" "$W/AGXMetalA8X.dis" --min 4 \
    --offsets 0x9c,0x338,0x348,0x3e0,0x3ea,0x418 > "$W/cand-pixel.txt"            # the pixel-output inputs only
head -20 "$W/cand.txt" "$W/cand-pixel.txt"
```

`cfind.py` allows one unknown base delta per function (the user record may sit at an offset from the kernel's C). Self-test: on the AGXG4G text with the W offsets it ranks the kext builder `0xfffffff0066980d4` with 11 of 16 at delta 0.

Then decompile the top candidates (addresses as printed, one per line in `$W/user-targets.txt`):

```sh
"$GH/support/analyzeHeadless" "$W/ghidra" agxmetala8x -import "$M" \
    -scriptPath "$R62/tools" -postScript DumpFunctions.java "$W/out/user" "$W/user-targets.txt"
```

(Full auto-analysis of one dylib is affordable; drop `-noanalysis` here so cross-references work.)

## 5. What to bring back (no code, values only)

For a plain one-attachment clear (BGRA8 or RGBA8, 32x32, 1 sample) and for a one-triangle draw:

| C field | value | condition in the code |
|---|---|---|
| `+0x9c` pixel width | | |
| `+0x418 & 3` | | |
| `+0x338` / `+0x348` partition base / stride | | when non-zero |
| `+0x340` / `+0x34c` / `+0x350` | | |
| `+0x3e0`, bytes `+0x3e5`, `+0x3ea`, `+0x3ec`, `+0x3ef` | | |
| `+0xa8` / `+0xb0` (table bases) | | bound for a clear? |

Plus, from the kernel decompile: whether W is zeroed before slot `0x1a0` runs, and the writer and values of W+`0x6b0` and W+`0x868`.
