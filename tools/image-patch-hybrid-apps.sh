#!/bin/bash
# Make the hybrid GPU desktop keep QT_QUICK_BACKEND=software for the apps the launcher starts, in a CLONE of the Omarchy A image.
#   tools/image-patch-hybrid-apps.sh CLONE.img
# Why: Omarchy's /usr/share/omarchy/bin/uwsm-app does `[[ $WLR_RENDERER != gles2 ]] || unset QT_QUICK_BACKEND` (apps draw on the GPU on a
# GPU desktop). In the hybrid mode of arch-ipad-login-session the compositor is gles2 but the apps must stay software, so every
# Qt Quick app (Calculator) went to Qt's GL path on zink and never showed a window (2026-12-07, measured on a J81).
# Edit 1: login session exports OMARCHY_IPAD_SOFT_APPS=1 in the hybrid branch. Edit 2: uwsm-app skips the unset when it is set and, for
# the same marker, drops the compositor's zink override and forces software GL (Firefox drew a black/transparent window on zink; with
# `env -u MESA_LOADER_DRIVER_OVERRIDE LIBGL_ALWAYS_SOFTWARE=1 firefox` it runs and loads pages, J81 2026-12-07).
# Originals are kept as FILE.before-hybridapps. Same journal/fsck method as tools/image-install-mesa.sh. Never run it on a served disk.
set -euo pipefail
IMG=$(cd "$(dirname "$1")" && pwd)/$(basename "$1")
[ -f "$IMG" ] || { echo "usage: $0 CLONE.img"; exit 2; }
if pgrep -f "orchard launch.*--disk $IMG" >/dev/null; then echo "an orchard launch serves $IMG: refusing"; exit 1; fi
export PATH=$HOME/.local/bin:$PATH
W=$(mktemp -d "$HOME/.hybridapps.XXXXXX")
cat > "$W/apply.sh" <<'EOS'
set -eu
apt-get update -qq >/dev/null 2>&1; apt-get install -y -qq e2fsprogs fuse2fs python3 >/dev/null 2>&1
mkdir -p /work
dd if=/disk.img of=/work/root.ext4 bs=1M skip=$ROOT_OFFSET_MIB count=$ROOT_SIZE_MIB conv=sparse status=none
if dumpe2fs -h /work/root.ext4 2>/dev/null | grep -q "needs_recovery"; then e2fsck -fy /work/root.ext4 >/work/fsck0.log 2>&1 || true
else tune2fs -f -O ^has_journal /work/root.ext4 >/dev/null; fi
e2fsck -fy /work/root.ext4 >/work/fsck1.log 2>&1 || true
e2fsck -fn /work/root.ext4 2>&1 | tail -2
cp --sparse=always /work/root.ext4 /work/root.ref
mkdir -p /m; fuse2fs -o rw /work/root.ext4 /m
S=/m/usr/libexec/arch-ipad-login-session; U=/m/usr/share/omarchy/bin/uwsm-app
[ "$(grep -c '^ *export QT_QUICK_BACKEND=software GSK_RENDERER=cairo$' $S)" = 1 ] || { echo "login session: expected line not found once"; exit 1; }
[ "$(grep -c '^\[\[ \${WLR_RENDERER:-} != gles2 \]\] || unset QT_QUICK_BACKEND$' $U)" = 1 ] || { echo "uwsm-app: expected line not found once"; exit 1; }
cp -p $S $S.before-hybridapps; cp -p $U $U.before-hybridapps
sed -i 's/^\( *export QT_QUICK_BACKEND=software GSK_RENDERER=cairo\)$/\1 OMARCHY_IPAD_SOFT_APPS=1/' $S
sed -i 's/^\[\[ \${WLR_RENDERER:-} != gles2 \]\] || unset QT_QUICK_BACKEND$/[[ ${WLR_RENDERER:-} != gles2 || -n ${OMARCHY_IPAD_SOFT_APPS:-} ]] || unset QT_QUICK_BACKEND\nif [[ -n ${OMARCHY_IPAD_SOFT_APPS:-} ]]; then unset MESA_LOADER_DRIVER_OVERRIDE PVR_I_WANT_A_BROKEN_VULKAN_DRIVER; export LIBGL_ALWAYS_SOFTWARE=1; fi/' $U
grep -n "SOFT_APPS" $S $U
bash -n $S && bash -n $U && echo SYNTAX-OK
ls -la $S* $U*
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
rm -f "$W/apply.sh"; rmdir "$W"
