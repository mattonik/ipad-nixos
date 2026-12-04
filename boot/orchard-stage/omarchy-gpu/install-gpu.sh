#!/bin/sh
# Install the J81 GPU kernel + firmware + A8X Mesa ICD into a running Omarchy A (Orchard, J81) and add a boot entry for it.
# Run as root ON the iPad (the Omarchy system), with the staged directory copied to /tmp/gpu (kernel Image.gz, t7001-j81.dtb,
# modules/, fw/, a8vk/). Nothing of Apple's is in git: fw/ comes from artifacts/live/omarchy-gpu/stage (private, git-ignored).
# usage: install-gpu.sh /tmp/gpu
set -eu
S=${1:-/tmp/gpu}
REL=$(ls "$S/modules/lib/modules" 2>/dev/null || ls "$S/modules")
[ -f "$S/Image.gz" ] && [ -f "$S/t7001-j81.dtb" ] || { echo "missing Image.gz or DTB in $S"; exit 1; }
mountpoint -q /boot || mount /boot
ENT=$(ls /boot/loader/entries/*.conf | head -1)
echo "boot entry template: $ENT"; cat "$ENT"
TOK=gpu-test
mkdir -p /boot/$TOK
cp "$S/Image.gz" /boot/$TOK/Image.gz
cp "$S/t7001-j81.dtb" /boot/$TOK/t7001-j81.dtb
# the initrd of the stock entry (storage modules for the root) is reused
INITRD=$(sed -n 's/^initrd[[:space:]]*//p' "$ENT" | head -1)
cp "/boot$INITRD" /boot/$TOK/initrd 2>/dev/null || cp "$INITRD" /boot/$TOK/initrd
# the entry: same options as the stock one, our kernel and DTB
sed -e "s#^title.*#title Omarchy A (GPU test kernel)#" \
    -e "s#^linux.*#linux /$TOK/Image.gz#" \
    -e "s#^initrd.*#initrd /$TOK/initrd#" \
    -e "s#^devicetree.*#devicetree /$TOK/t7001-j81.dtb#" \
    -e "s#^sort-key.*#sort-key zz-gpu-test#" "$ENT" > /boot/loader/entries/$TOK.conf
echo "---- new entry"; cat /boot/loader/entries/$TOK.conf
# modules: same release string as the stock kernel, so keep the stock set aside and put ours in
if [ ! -d /usr/lib/modules/$REL.stock ]; then mv /usr/lib/modules/$REL /usr/lib/modules/$REL.stock; fi
rm -rf /usr/lib/modules/$REL
cp -R "$S/modules/lib/modules/$REL" /usr/lib/modules/$REL 2>/dev/null || cp -R "$S/modules/$REL" /usr/lib/modules/$REL
depmod "$REL" 2>/dev/null || true
# GPU firmware
mkdir -p /usr/lib/firmware/apple
cp "$S/fw/gfx-t7001.bin" "$S/fw/gfx-t7001-border.bin" /usr/lib/firmware/apple/
# powervr: the A8X needs exp_hw_support=1 at its first load
echo 'options powervr exp_hw_support=1' > /etc/modprobe.d/powervr-j81.conf
# our Vulkan ICD (the A8X device entry) beside the distribution's Mesa
rm -rf /opt/a8vk; cp -R "$S/a8vk" /opt/a8vk
sed -i "s#\"library_path\"[^,]*#\"library_path\": \"/opt/a8vk/lib/libvulkan_powervr_mesa.so\"#" /opt/a8vk/lib/powervr_icd.json
cat /opt/a8vk/lib/powervr_icd.json
sync
echo DONE
