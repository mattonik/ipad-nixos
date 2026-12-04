#!/usr/bin/env bash
# build.sh: stage everything the payload needs beside the kernel (all git-ignored build outputs):
#  - rootfs/lib/firmware/apple/gfx-t7001.bin  a harmless DUMMY (random bytes, not Apple's file: the driver must refuse it by hash)
#                                             and gfx-t7001-border.bin (0x800 zero bytes). The real LDR for stages b/c is private:
#                                             copy it over gfx-t7001.bin only in a private payload.
#  - rootfs/usr/bin/a8-gpu-drm                Orchard's static DRM test program (src/a8-gpu-drm.c, GPL-2.0-only OR MIT) compiled
#                                             against the series' uapi headers with the Orchard toolchain container (podman)
#  - rootfs/usr/share/j81/compute.rpl         our store1 compute job as a replay (gen_j81_compute_rpl.py) for `j81-gpu-stage c`
#  - rootfs/usr/share/j81/clear.rpl           an empty TA + 3D clear of a 32x32 target (gen_j81_clear_rpl.py) for `j81-gpu-stage r`
#  - rootfs/usr/share/j81/ta.rpl              our empty TA job (gen_j81_ta_rpl.py) for `j81-gpu-stage t`
#   usage: build.sh [KERNEL_SRC=~/Work/Sandbox/orchardlinux/linux-main-gpu] [LIB_PAYLOAD=.../lib36/payloads/store1.payload]
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
ksrc=${1:-$HOME/Work/Sandbox/orchardlinux/linux-main-gpu}
lib=${2:-$here/../../../artifacts/live/private/lib36/payloads/store1.payload}
mkdir -p "$here/rootfs/lib/firmware/apple" "$here/rootfs/usr/bin" "$here/rootfs/usr/share/j81"
python3 - "$here/rootfs/lib/firmware/apple" <<'P'
import random, sys
d = sys.argv[1]
r = random.Random(2026)
open(d + "/gfx-t7001.bin", "wb").write(bytes(r.randrange(256) for _ in range(0x1cbb4)))
open(d + "/gfx-t7001-border.bin", "wb").write(bytes(0x800))
P
PATH=$HOME/.local/bin:$PATH podman run --rm --network none -v "$ksrc":/src:ro -v "$here":/work:rw \
  localhost/orchard-hardware-kernel-toolchain:bookworm \
  clang-19 --target=aarch64-linux-gnu -O2 -Wall -Werror -ffreestanding -fno-builtin -nostdlib -static \
    -fno-pic -fno-pie -fno-stack-protector -fno-asynchronous-unwind-tables -mgeneral-regs-only -D__user= -D__EXPORTED_HEADERS__ \
    --ld-path=/usr/bin/ld.lld-19 -Wl,--build-id=none -I/src/arch/arm64/include/uapi -I/src/include/uapi \
    -o /work/rootfs/usr/bin/a8-gpu-drm /work/src/a8-gpu-drm.c
PATH=$HOME/.local/bin:$PATH podman run --rm --network none -v "$here":/work:rw \
  localhost/orchard-hardware-kernel-toolchain:bookworm \
  clang-19 --target=aarch64-linux-gnu -O2 -Wall -Werror -ffreestanding -fno-builtin -nostdlib -static \
    -fno-pic -fno-pie -fno-stack-protector -fno-asynchronous-unwind-tables \
    --ld-path=/usr/bin/ld.lld-19 -Wl,--build-id=none \
    -o /work/rootfs/usr/bin/touchcube /work/src/touchcube.c
chmod 755 "$here/rootfs/usr/bin/touchcube"
python3 "$here/../gen_j81_compute_rpl.py" "$lib" "$here/rootfs/usr/share/j81/compute.rpl" 1
python3 "$here/../gen_j81_clear_rpl.py" "$here/../../../research/2026-11-28-j81-request45-graphics-words-result/payloads/g2-clear32.gfx" "$here/rootfs/usr/share/j81/clear.rpl"
python3 "$here/../gen_j81_clear_rpl.py" "$here/../../../research/2026-11-28-j81-request45-graphics-words-result/payloads/g2-clear32.gfx" "$here/rootfs/usr/share/j81/clear2.rpl" --pairs 2
python3 "$here/../gen_j81_clear_rpl.py" "$here/../../../research/2026-11-29-j81-request59-binning-result/payloads/g5i.gfx" "$here/rootfs/usr/share/j81/tri.rpl" --tri
python3 "$here/../../../boot/j81_gfx_resize.py" "$here/../../../research/2026-11-29-j81-request59-binning-result/payloads/g5i.gfx" /tmp/g5i-full.gfx g5ifull 1536x2048 --wide-grid --cover
python3 "$here/../gen_j81_clear_rpl.py" /tmp/g5i-full.gfx "$here/rootfs/usr/share/j81/full.rpl" --full
E="$here/../../../research/2026-12-04-j81-request103-shaded-triangle-result/t5-edit-lists.tsv"
G="$here/../../../research/2026-11-29-j81-request59-binning-result/payloads/g5i.gfx"
for v in 3a 3b-32 2; do python3 "$here/../gen_j81_clear_rpl.py" $G "$here/rootfs/usr/share/j81/s$v.rpl" --tri --variant $v --edits $E; done
python3 "$here/../gen_j81_clear_rpl.py" /tmp/g5i-full.gfx "$here/rootfs/usr/share/j81/s3a-full.rpl" --full --variant 3a --edits $E
python3 "$here/../gen_j81_clear_rpl.py" /tmp/g5i-full.gfx "$here/rootfs/usr/share/j81/s3b-full.rpl" --full --variant 3b-full --edits $E
TE="$here/../../../research/2026-12-04-j81-request104-texture-result/t5-texture-edit-lists.tsv"
for v in T1:tw T2:tw T2L:lin T3:tw T3c:tw T2:alt; do n=${v%%:*}; m=${v##*:}; [ $m = alt ] && n2=T2alt || n2=$n; python3 "$here/../gen_j81_clear_rpl.py" $G "$here/rootfs/usr/share/j81/s$n2.rpl" --tri --variant $n --edits $TE --tex $m; done
python3 "$here/../../../boot/j81_gfx_resize.py" $G /tmp/g5i-full-nc.gfx g5ifullnc 1536x2048 --wide-grid
for v in T2 T3; do python3 "$here/../gen_j81_clear_rpl.py" /tmp/g5i-full-nc.gfx "$here/rootfs/usr/share/j81/s$v-full.rpl" --full --variant $v --edits $TE --tex tw; done
DE="$here/../../../research/2026-12-04-j81-request105-depth-result/t5-depth-edit-lists.tsv"
for v in D0 D1 D2 D1n D3 D1m D2m; do python3 "$here/../gen_j81_clear_rpl.py" $G "$here/rootfs/usr/share/j81/s$v.rpl" --tri --variant $v --edits $DE; done
for v in D1 D3; do python3 "$here/../gen_j81_clear_rpl.py" /tmp/g5i-full-nc.gfx "$here/rootfs/usr/share/j81/s$v-full.rpl" --full --variant $v --edits $DE; done
AE="$here/../../../research/2026-12-04-j81-request106-animation-result/t6-animation-edits.tsv"
GEN="python3 $here/../gen_j81_clear_rpl.py"; OUT="$here/rootfs/usr/share/j81"
$GEN $G $OUT/sA2a.rpl --tri --variant A2a --edits $AE --motion slide:6:48
$GEN /tmp/g5i-full-nc.gfx $OUT/sA2a-full.rpl --full --variant A2a --edits $AE --motion slide:300:60
$GEN $G $OUT/sA2.rpl --tri --variant A2 --edits $AE --motion rot:72
$GEN /tmp/g5i-full-nc.gfx $OUT/sA2-full.rpl --full --variant A2 --edits $AE --motion rot:120
$GEN $G $OUT/sA2T.rpl --tri --variant A2T --edits $AE --tex tw --motion rot:72
$GEN /tmp/g5i-full-nc.gfx $OUT/sA2T-full.rpl --full --variant A2T --edits $AE --tex tw --motion rot:120
$GEN $G $OUT/sA1dA.rpl --tri --variant T3 --edits $TE --tex tw --motion tex:21
$GEN $G $OUT/sA1dB.rpl --tri --variant T3 --edits $TE --tex tw --motion tex:20
$GEN $G $OUT/sA1dnA.rpl --tri --variant T2 --edits $TE --tex tw --motion tex:21
$GEN $G $OUT/sA1dnB.rpl --tri --variant T2 --edits $TE --tex tw --motion tex:20
$GEN $G $OUT/sCube.rpl --tri --variant T2 --edits $TE --tex chk --motion cube:90
$GEN /tmp/g5i-full-nc.gfx $OUT/sCube-full.rpl --full --variant T2 --edits $TE --tex chk --motion cube:90
for n in 100 500 1500; do $GEN /tmp/g5i-full-nc.gfx $OUT/sStress$n-full.rpl --full --variant T2 --edits $TE --tex chk --motion stress:$n; done
for n in 3000 10000 20000 30000 40000; do $GEN /tmp/g5i-full-nc.gfx $OUT/sStressW$n-full.rpl --full --variant T2 --edits $TE --tex chk --motion stressw:$n; done
$GEN $G $OUT/hFragPbe.rpl --tri --variant 2 --edits $E --poke prog:0x104:0x0000007f
$GEN $G $OUT/hFragUsc.rpl --tri --variant 2 --edits $E --poke prog:0x6c0:0x00100000
$GEN $G $OUT/hGeomUsc.rpl --tri --variant 2 --edits $E --poke prog:0x400:0x00100000
$GEN $G $OUT/hLoop.rpl --tri --variant 2 --edits $E --motion hang:20:10
$GEN $G $OUT/sA1c.rpl --tri --motion col:21
$GEN $G $OUT/sA1cb.rpl --tri --variant A1c-bypass --edits $AE --motion col:21
python3 "$here/../../j81_blit_library.py" payload blgrad /tmp/blgrad.payload
python3 "$here/../gen_j81_compute_rpl.py" /tmp/blgrad.payload "$here/rootfs/usr/share/j81/grad.rpl" --grad
python3 "$here/../gen_j81_ta_rpl.py" "$here/../../../research/2026-11-28-j81-request45-graphics-words-result/payloads/g1-empty-ta.gfx" "$here/rootfs/usr/share/j81/ta.rpl"
chmod 755 "$here/rootfs/usr/bin/a8-gpu-drm"
ls -l "$here/rootfs/lib/firmware/apple" "$here/rootfs/usr/bin" "$here/rootfs/usr/share/j81"
