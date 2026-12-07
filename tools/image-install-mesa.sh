#!/bin/bash
# Install a built Mesa Vulkan driver (libvulkan_powervr_mesa.so) into a CLONE of the Omarchy A disk image, offline, and add a boot
# entry that is a copy of an existing one (same kernel) under a new name.
#   tools/image-install-mesa.sh CLONE.img LIB.so SRC_ENTRY NEW_ENTRY
# Same method and rules as tools/image-stage-kernel.sh (read the root partition into the container, edit with fuse2fs, write back
# only the changed 1 MiB chunks). Never run it on a disk an iPad is booted from. The old library is kept as
# /usr/lib/libvulkan_powervr_mesa.so.before-NEW_ENTRY.
set -euo pipefail
IMG=$(cd "$(dirname "$1")" && pwd)/$(basename "$1"); LIB=$(cd "$(dirname "$2")" && pwd)/$(basename "$2"); SRC=$3; NEW=$4
[ -f "$IMG" ] && [ -f "$LIB" ] || { echo "usage: $0 CLONE.img LIB.so SRC_ENTRY NEW_ENTRY"; exit 2; }
if pgrep -f "orchard launch.*--disk $IMG" >/dev/null; then echo "an orchard launch serves $IMG: refusing"; exit 1; fi
export PATH=$HOME/.local/bin:$PATH
W=$(mktemp -d "$HOME/.mesa-install.XXXXXX"); cp "$LIB" "$W/lib.so"
cat > "$W/apply.sh" <<'EOS'
set -eu
apt-get update -qq >/dev/null 2>&1; apt-get install -y -qq e2fsprogs fuse2fs mtools python3 >/dev/null 2>&1
mkdir -p /work
dd if=/disk.img of=/work/root.ext4 bs=1M skip=$ROOT_OFFSET_MIB count=$ROOT_SIZE_MIB conv=sparse status=none
# The reference copy is taken BEFORE any repair, so every repair (journal replay, counters) is written back with the edit:
# a reference taken after the first fsck left that fsck's repairs out of the image (2026-12-07), a pending journal over edited blocks.
cp --sparse=always /work/root.ext4 /work/root.ref
# fuse2fs edits leave the journal's old transactions behind with needs_recovery clear; e2fsck -fy would then "run the journal anyway" and
# roll the bitmaps back (2026-12-07: a library copy landed on a module's blocks). So: replay only a journal that is really pending;
# otherwise drop the journal for the edit and put a fresh one back afterwards.
if dumpe2fs -h /work/root.ext4 2>/dev/null | grep -q "needs_recovery"; then e2fsck -fy /work/root.ext4 >/work/fsck0.log 2>&1 || true
else tune2fs -f -O ^has_journal /work/root.ext4 >/dev/null; fi
e2fsck -fy /work/root.ext4 >/work/fsck1.log 2>&1 || true
e2fsck -fn /work/root.ext4 2>&1 | tail -2
mkdir -p /m; fuse2fs -o rw /work/root.ext4 /m
cp -p /m/usr/lib/libvulkan_powervr_mesa.so /m/usr/lib/libvulkan_powervr_mesa.so.before-$NEW
cp /w/lib.so /m/usr/lib/libvulkan_powervr_mesa.so; chmod 755 /m/usr/lib/libvulkan_powervr_mesa.so
ls -la /m/usr/lib/libvulkan_powervr_mesa.so*
sync; umount /m
tune2fs -O has_journal /work/root.ext4 >/dev/null 2>&1 || true
e2fsck -fy /work/root.ext4 >/work/fsck1b.log 2>&1 || true   # the new journal inode's bitmap bits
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
MI="mtools_skip_check=1"
mtype -i /disk.img@@1048576 ::/loader/entries/$SRC.conf > /work/e.conf
sed -e "s#^title.*#title Omarchy A ($NEW: $SRC kernel, A8X ISP_ZLS_PIXELS Mesa)#" -e "s#^sort-key.*#sort-key zz-$NEW#" /work/e.conf > /work/n.conf
mcopy -o -i /disk.img@@1048576 /work/n.conf ::/loader/entries/$NEW.conf
mtype -i /disk.img@@1048576 ::/loader/entries/$NEW.conf
echo APPLY-DONE
EOS
podman run --rm -v "$IMG":/disk.img:rw -v "$W":/w:rw -e ROOT_OFFSET_MIB=1025 -e ROOT_SIZE_MIB=29492 -e SRC="$SRC" -e NEW="$NEW" \
  --privileged docker.io/library/debian:trixie bash -c 'bash /w/apply.sh'
rm -f "$W/apply.sh" "$W/lib.so"; rmdir "$W"
