#!/bin/bash
# Install boot/orchard-stage/omarchy-gpu/uwsm-app-hybrid-shim as /usr/local/bin/uwsm-app in a CLONE of the Omarchy A disk image, offline.
#   tools/image-install-hybrid-shim.sh CLONE.img
# Why and what it does: see the header of the shim. It changes no file that Omarchy's packages own. Idempotent: an existing
# /usr/local/bin/uwsm-app is saved as uwsm-app.before-hybridshim once. Same journal/fsck method as tools/image-install-mesa.sh.
# Never run it on a disk an iPad is booted from.
set -euo pipefail
HERE=$(cd "$(dirname "$0")/.." && pwd)
IMG=$(cd "$(dirname "$1")" && pwd)/$(basename "$1"); SHIM=$HERE/boot/orchard-stage/omarchy-gpu/uwsm-app-hybrid-shim
[ -f "$IMG" ] && [ -f "$SHIM" ] || { echo "usage: $0 CLONE.img"; exit 2; }
if pgrep -f "orchard launch.*--disk $IMG" >/dev/null; then echo "an orchard launch serves $IMG: refusing"; exit 1; fi
export PATH=$HOME/.local/bin:$PATH
W=$(mktemp -d "$HOME/.hybridshim.XXXXXX"); cp "$SHIM" "$W/shim"
cat > "$W/apply.sh" <<'EOS'
set -eu
apt-get update -qq >/dev/null 2>&1; apt-get install -y -qq e2fsprogs fuse2fs python3 >/dev/null 2>&1
mkdir -p /work
dd if=/disk.img of=/work/root.ext4 bs=1M skip=$ROOT_OFFSET_MIB count=$ROOT_SIZE_MIB conv=sparse status=none
# The reference copy is taken BEFORE any repair, so every repair (journal replay, counters) is written back with the edit:
# a reference taken after the first fsck left that fsck's repairs out of the image (2026-12-07), a pending journal over edited blocks.
cp --sparse=always /work/root.ext4 /work/root.ref
if dumpe2fs -h /work/root.ext4 2>/dev/null | grep -q "needs_recovery"; then e2fsck -fy /work/root.ext4 >/work/fsck0.log 2>&1 || true
else tune2fs -f -O ^has_journal /work/root.ext4 >/dev/null; fi
e2fsck -fy /work/root.ext4 >/work/fsck1.log 2>&1 || true
e2fsck -fn /work/root.ext4 2>&1 | tail -2
mkdir -p /m; fuse2fs -o rw /work/root.ext4 /m
T=/m/usr/local/bin/uwsm-app
[ -e $T ] && [ ! -e $T.before-hybridshim ] && cp -p $T $T.before-hybridshim
cp /w/shim $T; chmod 755 $T; chown 0:0 $T
bash -n $T && echo SYNTAX-OK; ls -la /m/usr/local/bin/
sync; umount /m
tune2fs -O has_journal /work/root.ext4 >/dev/null 2>&1 || true
e2fsck -fy /work/root.ext4 >/work/fsck1b.log 2>&1 || true
e2fsck -fn /work/root.ext4 >/work/fsck2.log 2>&1 || { tail -30 /work/fsck2.log; echo "FSCK-NOT-CLEAN: not writing back"; exit 1; }
e2fsck -fn /work/root.ext4 2>&1 | tail -2
python3 - <<'PY'
import os
CH=1<<20
a=open('/work/root.ref','rb'); b=open('/work/root.ext4','rb'); d=os.open('/disk.img',os.O_WRONLY)
off=int(os.environ['ROOT_OFFSET_MIB'])<<20; n=0; pos=0
while True:
    x=a.read(CH); y=b.read(CH)
    if not y: break
    if x!=y: os.pwrite(d,y,off+pos); n+=1
    pos+=len(y)
os.fsync(d); print("chunks written:",n)
PY
echo APPLY-DONE
EOS
podman run --rm -v "$IMG":/disk.img:rw -v "$W":/w:rw -e ROOT_OFFSET_MIB=1025 -e ROOT_SIZE_MIB=29492 \
  --privileged docker.io/library/debian:trixie bash -c 'cp /w/apply.sh /apply.sh; bash /apply.sh'
rm -f "$W/apply.sh" "$W/shim"; rmdir "$W"
