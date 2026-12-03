#!/usr/bin/env bash
# build.sh: stage the firmware files of stage A. The gfx-t7001.bin is a harmless DUMMY (not Apple's file): the driver must
# refuse it by hash. The border file is 0x800 zero bytes (stage B; a zero table was enough for the module's blob).
# The real LDR for stage B is private: copy it to rootfs/lib/firmware/apple/gfx-t7001.bin only in a private payload.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$here/rootfs/lib/firmware/apple"
python3 - "$here/rootfs/lib/firmware/apple" <<'P'
import random, sys
d = sys.argv[1]
r = random.Random(2026)
open(d + "/gfx-t7001.bin", "wb").write(bytes(r.randrange(256) for _ in range(0x1cbb4)))
open(d + "/gfx-t7001-border.bin", "wb").write(bytes(0x800))
P
ls -l "$here/rootfs/lib/firmware/apple"
