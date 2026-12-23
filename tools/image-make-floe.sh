#!/bin/bash
# Make a NixOS disk image for `orchard launch --disk` from a donor Orchard image and a root archive
# (nix build .#packages.aarch64-linux.ipad-air2-floe-disk-root).
#   tools/image-make-floe.sh DONOR.img root.tar.zst OUT.img SRC_ENTRY KERNEL_RELEASE [NEW_ENTRY]
# The donor is only read. OUT keeps its partition table and boot partition; the root partition becomes a new ext4 holding the NixOS
# closure plus, from the donor, /lib/modules/KERNEL_RELEASE and the private /lib/firmware. OUT therefore holds private firmware:
# never commit or publish it. SRC_ENTRY is the donor's boot entry whose kernel matches KERNEL_RELEASE.
set -euo pipefail
[ $# -ge 5 ] || { sed -n 2,8p "$0"; exit 2; }
abs() { echo "$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"; }
DONOR=$(abs "$1"); TAR=$(abs "$2"); OUT=$(abs "$3"); SRC=$4; KREL=$5; NEW=${6:-floe}
[ -f "$DONOR" ] && [ -f "$TAR" ] || { echo "missing input"; exit 1; }
[ ! -e "$OUT" ] || { echo "$OUT exists: refusing to overwrite"; exit 1; }
# 4096-byte-sector GPT as `orchard install --disk` writes it: boot at 1 MiB, root from 1025 MiB.
ROOT_OFFSET_MIB=1025; ROOT_SIZE_MIB=29492
W=$(mktemp -d "$HOME/.floe-image.XXXXXX"); trap 'rm -rf "$W"' EXIT
cat > "$W/apply.sh" <<'EOS'
set -euo pipefail
apt-get update -qq >/dev/null; apt-get install -y -qq e2fsprogs mtools zstd python3 >/dev/null
python3 - <<'PY'
import struct, uuid, os
with open('/donor.img','rb') as h:
    h.seek(4096); hdr=h.read(92); assert hdr[:8]==b'EFI PART'
    lba,n,size=struct.unpack('<QII',hdr[72:88]); h.seek(lba*4096+size); e=h.read(size)
first,last=struct.unpack('<QQ',e[32:48])
assert first*4096==int(os.environ['ROOT_OFFSET_MIB'])<<20 and (last-first+1)*4096==int(os.environ['ROOT_SIZE_MIB'])<<20, 'unexpected root partition'
open('/w/partuuid','w').write(str(uuid.UUID(bytes_le=e[16:32])))
PY
dd if=/donor.img of=/scratch.ext4 bs=1M skip=$ROOT_OFFSET_MIB count=$ROOT_SIZE_MIB conv=sparse status=none
mkdir -p /root-new
tar --zstd -xpf /root.tar.zst -C /root-new
mkdir -p /root-new/lib/modules /root-new/lib/firmware
debugfs -R "rdump /usr/lib/modules/$KREL /root-new/lib/modules" /scratch.ext4
debugfs -R "rdump /usr/lib/firmware /tmp" /scratch.ext4
cp -a /tmp/firmware/. /root-new/lib/firmware/
test -f /root-new/lib/modules/$KREL/modules.dep || { echo "no modules for $KREL in the donor"; exit 1; }
test -d /root-new/lib/firmware/brcm || { echo "no firmware in the donor"; exit 1; }
rm /scratch.ext4
mkfs.ext4 -q -L floe-root -d /root-new /new.ext4 ${ROOT_SIZE_MIB}M
# A fresh image: partition table, boot partition and backup table from the donor, everything else zero until the new root lands.
total=$(stat -c %s /donor.img)
truncate -s $total /out/$OUT_NAME
dd if=/donor.img of=/out/$OUT_NAME bs=1M count=$ROOT_OFFSET_MIB conv=notrunc,sparse status=none
tail_at=$(( (ROOT_OFFSET_MIB + ROOT_SIZE_MIB) << 20 ))
dd if=/donor.img of=/out/$OUT_NAME bs=4096 skip=$((tail_at / 4096)) seek=$((tail_at / 4096)) conv=notrunc status=none
dd if=/new.ext4 of=/out/$OUT_NAME bs=1M seek=$ROOT_OFFSET_MIB conv=notrunc,sparse status=none
export mtools_skip_check=1
M=/out/$OUT_NAME@@1048576
mtype -i $M ::/loader/entries/$SRC.conf > /w/src.conf
# Keep the source entry's kernel options (display and GPU parameters); only init= is ours.
grep -q "^options .*root=PARTUUID=$(cat /w/partuuid)" /w/src.conf || { echo "$SRC does not boot this root"; exit 1; }
sed -e "s|^title.*|title NixOS ($NEW)|" -e "s|^sort-key.*|sort-key zz-$NEW|" -e "s| init=[^ ]*||" -e "s|^options.*|& init=$(cat /root-new/etc/floe-init)|" /w/src.conf > /w/new.conf
mcopy -o -i $M /w/new.conf ::/loader/entries/$NEW.conf
mtype -i $M ::/loader/entries/$NEW.conf
echo IMAGE-DONE
EOS
# The work happens on the container's own disk; only the finished image is written to the Mac.
podman run --rm -v "$DONOR":/donor.img:ro -v "$TAR":/root.tar.zst:ro -v "$W":/w:rw -v "$(dirname "$OUT")":/out:rw \
  -e ROOT_OFFSET_MIB=$ROOT_OFFSET_MIB -e ROOT_SIZE_MIB=$ROOT_SIZE_MIB -e OUT_NAME="$(basename "$OUT")" -e SRC="$SRC" -e KREL="$KREL" -e NEW="$NEW" \
  docker.io/library/debian:trixie bash /w/apply.sh
echo "Boot it with: orchard launch --disk $OUT --entry $NEW"
