# Storage on the Mac and the NAS archives (2026-12-05)

The Mac was at 10 GB free for weeks. Where the space went, what moved to the NAS, and how to keep it from filling again.

## What is archived (NAS: `/Volumes/martin-1/Projects/Archive/ipad-nixos/`)

`private-captures-20261205/` holds the old contents of `artifacts/live/private` (device captures, iOS logarchives, old experiment results, 31 GB raw, about 15 GB compressed), one tarball per family, each tested with `zstd -t` and compared by entry count before the local copy was removed:

| Archive | Contents | Compressed |
|---|---|---|
| `gpu-offline.tar.zst` | offline GPU analysis | 4.5 GB |
| `ios-logarchive.tar.zst` | iPadOS log archives of the J81 | 4.7 GB |
| `j81-ios.tar.zst` | iPadOS-side GPU/PMGR captures (3dkick, page5, ...) | 3.4 GB |
| `j81-entry.tar.zst` | J81 entry-point results | 1.0 GB |
| `wifi.tar.zst` | Wi-Fi bring-up runs | 1.0 GB |
| `rest.tar.zst`, `j81-linux`, `f3a-blob`, `j81-gpu-run` | everything else | < 0.4 GB |

Restore one family: `zstd -dc FAMILY.tar.zst | tar -xf - -C artifacts/live/private`.

`old-work-20261205/` (second batch): `orchard-trees.sparsebundle.tar.zst` (the old kernel trees of the touch work, from `~/projects/OrchardLinux`) and `builder-nixos.qcow2.pre-repair.zst` (the Linux-builder data disk from just before the 2026-12-05 whiteout repair).

Still local in `artifacts/live/private`: the stage payloads (`stage-*`), `lib36` (the generators read `lib36/payloads/store1.payload`), `firmware-19h422`, `a9tools-j81-19h394`.

The tool: `tools/archive-private-captures.sh` (families, tarball + verify + delete; `KEEP_LOCAL=1` to keep). Why tarballs: the NAS is an SMB share reached over Tailscale; 48,000 small files copied at about 1 MB/s, one stream at about 52 MB/s.

## Where the space was, and what gives it back

| Item | Was | Do this |
|---|---|---|
| podman machine disk (`~/.local/share/containers/podman/machine/libkrun/*.raw`) | 18.4 GB for 5 GB of images | `podman machine ssh 'sudo fstrim -av'` after big container builds: 18.4 GB to 6.3 GB. The file grows back as builds write and never shrinks by itself. |
| Colima (`~/.colima`) | 9.3 GB | `colima ssh -- sudo fstrim -v /var/lib/docker` after removing images: 5.7 GB. It is the Docker for the other projects (their images); do not delete it unasked. |
| Nix store on the Mac | 19 GB | `nix store gc` (the Mac side only; never on the builder VM by hand). Old `artifacts/live/gcroot-*` links pin it: 186 experiment links removed 2026-12-05. |
| Builder VM disk (`nixos.qcow2`, 40 GB sparse) | 33 GB | stays; see docs/build-infrastructure.md. A compressed copy costs about 9 GB. |
| Stray `~/nixos.qcow2`, `~/store-*.img`, `~/vzvm.json` | 4 GB | leftovers of the 2026-09-10 wrong-VM mistake (a bare `nix run ...linux-builder-vz` outside the repo): removed. |
| `~/Library/Developer` (Xcode, simulators), Application Support, Caches | 30 GB, 23 GB, 5 GB | not touched; Martin's. `xcrun simctl delete unavailable` and DerivedData are the usual safe wins. |

Rule of thumb: the builder refuses below 15 GB free on the Mac; the nix store GC, the two `fstrim`s and the archive tool above bring it back without touching anything in use.
