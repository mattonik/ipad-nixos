#!/bin/bash
# Install a staged GPU kernel (stage dir: Image.gz, t7001-j81.dtb, initrd, modules/, RELEASE, fw/, a8vk/ as built for
# boot/orchard-stage/omarchy-gpu/install-gpu.sh) into a CLONE of the Omarchy A disk image, offline, on the Mac.
#
#   tools/image-stage-kernel.sh CLONE.img STAGE_DIR BOOT_DIR ENTRY_NAME
#   e.g. tools/image-stage-kernel.sh ~/Work/Sandbox/orchardlinux/disks/omarchy-a-j81-gpumain.img \
#        artifacts/live/omarchy-gpumain/stage gpu-main gpu-main
#
# Never run it on the disk an iPad is booted from. Make the clone first (`cp -c`: an APFS clone, no space used; a clone of a
# live disk is crash-consistent: the journal is replayed here). Why this way: e2fsck "image?offset=N" cannot re-open the
# filesystem after replaying the journal, loop mounts fail in the podman VM, and extracting the 28 GB root partition to the
# Mac needs more free space than we keep. So: the root partition is read into the container's own sparse storage, repaired
# and edited there (fuse2fs), and only the 1 MiB chunks that differ are written back into the clone. The boot partition
# (FAT, 1 MiB..1025 MiB) gets /BOOT_DIR/{Image.gz,t7001-j81.dtb,initrd} and loader/entries/ENTRY_NAME.conf (copy of gpu-desktop.conf
# with the new paths and title). Needs podman (the machine running) and the debian:trixie image.
set -euo pipefail
IMG=$(cd "$(dirname "$1")" && pwd)/$(basename "$1"); STAGE=$(cd "$2" && pwd); BOOTDIR=$3; ENTRY=$4
[ -f "$IMG" ] && [ -f "$STAGE/RELEASE" ] || { echo "usage: $0 CLONE.img STAGE_DIR BOOT_DIR ENTRY_NAME"; exit 2; }
REL=$(cat "$STAGE/RELEASE")
case "$REL" in *-gpu*) ;; *) echo "release $REL has no -gpu* suffix: refusing"; exit 1;; esac
if pgrep -f "orchard launch.*--disk $IMG" >/dev/null; then echo "an orchard launch serves $IMG: refusing"; exit 1; fi
export PATH=$HOME/.local/bin:$PATH
ROOT_OFFSET_MIB=1025 ROOT_SIZE_MIB=29492   # root partition of the Omarchy A image (offset 1074790400)
cat > "$STAGE/.apply.sh" <<'EOS'
set -eu
apt-get update -qq >/dev/null 2>&1; apt-get install -y -qq e2fsprogs fuse2fs mtools python3 >/dev/null 2>&1
REL=$(cat /stage/RELEASE)
echo "== read the root partition (sparse, container storage)"
dd if=/disk.img of=/work/root.ext4 bs=1M skip=$ROOT_OFFSET_MIB count=$ROOT_SIZE_MIB conv=sparse status=none
# The reference copy is taken BEFORE any repair, so every repair (journal replay, counters) is written back with the edit:
# a reference taken after the first fsck left that fsck's repairs out of the image (2026-12-07), a pending journal over edited blocks.
cp --sparse=always /work/root.ext4 /work/root.ref
echo "== fsck (journal replay and counters), then keep a reference copy"
# fuse2fs edits leave the journal's old transactions behind with needs_recovery clear; e2fsck -fy would then "run the journal anyway" and
# roll the bitmaps back (2026-12-07: a library copy landed on a module's blocks). So: replay only a journal that is really pending;
# otherwise drop the journal for the edit and put a fresh one back afterwards.
if dumpe2fs -h /work/root.ext4 2>/dev/null | grep -q "needs_recovery"; then e2fsck -fy /work/root.ext4 >/work/fsck0.log 2>&1 || true
else tune2fs -f -O ^has_journal /work/root.ext4 >/dev/null; fi
e2fsck -fy /work/root.ext4 >/work/fsck1.log 2>&1 || true
e2fsck -fn /work/root.ext4 2>&1 | tail -2
echo "== install /usr/lib/modules/$REL"
mkdir -p /m; fuse2fs -o rw /work/root.ext4 /m
rm -rf "/m/usr/lib/modules/$REL"; cp -R /stage/modules "/m/usr/lib/modules/$REL"
mkdir -p /m/usr/lib/firmware/apple
cp /stage/fw/gfx-t7001.bin /stage/fw/gfx-t7001-border.bin /m/usr/lib/firmware/apple/ 2>/dev/null || true
sync; umount /m
tune2fs -O has_journal /work/root.ext4 >/dev/null 2>&1 || true
e2fsck -fy /work/root.ext4 >/work/fsck1b.log 2>&1 || true   # the new journal inode's bitmap bits
e2fsck -fn /work/root.ext4 >/work/fsck2.log 2>&1 || { tail -30 /work/fsck2.log; echo "FSCK-NOT-CLEAN: not writing back"; exit 1; }
e2fsck -fn /work/root.ext4 2>&1 | tail -2
echo "== write back the chunks that changed"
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
echo "== boot partition"
MI="mtools_skip_check=1"
mmd -i /disk.img@@1048576 "::/$BOOTDIR" 2>/dev/null || true
mcopy -o -i /disk.img@@1048576 /stage/Image.gz /stage/t7001-j81.dtb /stage/initrd "::/$BOOTDIR/"
mtype -i /disk.img@@1048576 ::/loader/entries/gpu-desktop.conf > /work/entry.conf
sed -e "s#^title.*#title Omarchy A (GPU desktop, merged main kernel $REL)#" \
    -e "s#^sort-key.*#sort-key zz-$ENTRY#" \
    -e "s#/gpu-test/#/$BOOTDIR/#g" /work/entry.conf > /work/new.conf
mcopy -o -i /disk.img@@1048576 /work/new.conf "::/loader/entries/$ENTRY.conf"
mtype -i /disk.img@@1048576 "::/loader/entries/$ENTRY.conf"
mdir -i /disk.img@@1048576 "::/$BOOTDIR"
echo APPLY-DONE
EOS
podman run --rm -v "$IMG":/disk.img:rw -v "$STAGE":/stage:rw -e ROOT_OFFSET_MIB=$ROOT_OFFSET_MIB -e ROOT_SIZE_MIB=$ROOT_SIZE_MIB -e BOOTDIR="$BOOTDIR" -e ENTRY="$ENTRY" \
  --privileged docker.io/library/debian:trixie bash -c 'mkdir -p /work; bash /stage/.apply.sh'
rm -f "$STAGE/.apply.sh"
