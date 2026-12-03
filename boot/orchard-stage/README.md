# Stage A/B payloads for the Orchard A8X GPU driver series

`j81-gpu-stage/` is an Orchard example (copy it to `orchard-gpu/examples/j81-gpu-stage` and run `./build.sh` first): `minimal-boot` + a USB serial shell + the kernel's modules (`powervr.ko`) + `/usr/bin/j81-gpu-stage a0|a1|b`. The firmware files are NOT in git: `build.sh` writes a harmless DUMMY `gfx-t7001.bin` (random bytes, hash differs from the real LDR) and a 0x800-byte zero `gfx-t7001-border.bin`; the real 19H394 LDR for stage B stays private.

Build (kernel = the series worktree, loader = our m1n1 with `boot/m1n1/patches/0003`):

    M=$(nix build .#m1n1 --no-link --print-out-paths)/m1n1.bin
    cd ~/Work/Sandbox/orchardlinux/orchard-gpu && PATH=$HOME/.local/bin:$PATH bin/orchard build --device j81 --kernel ~/Work/Sandbox/orchardlinux/linux-main-gpu --loader $M examples/j81-gpu-stage

Output `examples/j81-gpu-stage/out/apple-4k/linux.bin` (m1n1 + bootargs + all DTBs + Image.gz + initramfs): the same kind of file `boot/load_m1n1.py` uploads after the PongoOS step. A private copy is kept in `artifacts/live/private/stage-a-payload-20261203/` (sha256 in `SHA256`).

Stages (request 99): a0 = no `apple,bridge-settings` (a loader without 0003), a1 = our m1n1 + the dummy firmware: expect "unknown GFX firmware sha256 ..." / -ENODEV and no GPU or PMGR write; b = the real LDR + border file on a fresh boot without `j81-gpu.ko` (it holds the GFX domain on).

Stage B payload (private, 2026-12-03): built the same way with the real 19H394 LDR copied over `rootfs/lib/firmware/apple/gfx-t7001.bin` (hash checked in the initramfs: 55018c7e...), then the dummy restored; kept in `artifacts/live/private/stage-b-payload-20261203/` (never in git). `j81-gpu-stage b` loads powervr with `dyndbg=+p` so the driver's dev_dbg lines show.
