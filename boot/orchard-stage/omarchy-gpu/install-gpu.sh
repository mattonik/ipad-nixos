#!/bin/sh
# Install the J81 GPU kernel beside the stock one in a running Omarchy A (Orchard, J81): own boot entry, own module directory
# (the kernel's release carries a "-gpu" suffix, so nothing of the stock kernel is replaced), own initrd, GPU firmware, A8X Mesa ICD.
# Run as root ON the iPad with the staged directory at /tmp/gpu (Image.gz, t7001-j81.dtb, initrd, modules/, RELEASE, fw/, a8vk/).
# The stage is built on the Mac: artifacts/live/omarchy-gpu2/stage (private, git-ignored: fw/ holds Apple's firmware).
set -eu
S=${1:-/tmp/gpu}
REL=$(cat "$S/RELEASE")
case "$REL" in *-gpu-*) ;; *) echo "release $REL has no -gpu suffix: refusing (it would collide with the stock modules)"; exit 1;; esac
[ ! -e /usr/lib/modules/$REL ] || rm -rf /usr/lib/modules/$REL
mountpoint -q /boot || mount /boot
ENT=$(ls /boot/loader/entries/*.conf | grep -v gpu-test | head -1)
echo "boot entry template: $ENT"; cat "$ENT"
TOK=gpu-test
mkdir -p /boot/$TOK
cp "$S/Image.gz" /boot/$TOK/Image.gz
cp "$S/t7001-j81.dtb" /boot/$TOK/t7001-j81.dtb
cp "$S/initrd" /boot/$TOK/initrd
sed -e "s#^title.*#title Omarchy A (GPU kernel $REL)#" \
    -e "s#^linux.*#linux /$TOK/Image.gz#" \
    -e "s#^initrd.*#initrd /$TOK/initrd#" \
    -e "s#^devicetree.*#devicetree /$TOK/t7001-j81.dtb#" \
    -e "s#^sort-key.*#sort-key zz-gpu-test#" "$ENT" > /boot/loader/entries/$TOK.conf
echo "---- new entry"; cat /boot/loader/entries/$TOK.conf
cp -R "$S/modules" /usr/lib/modules/$REL
depmod "$REL"
mkdir -p /usr/lib/firmware/apple
cp "$S/fw/gfx-t7001.bin" "$S/fw/gfx-t7001-border.bin" /usr/lib/firmware/apple/
echo 'options powervr exp_hw_support=1' > /etc/modprobe.d/powervr-j81.conf
rm -rf /opt/a8vk; cp -R "$S/a8vk" /opt/a8vk
sed -i "s#\"library_path\"[^,]*#\"library_path\": \"/opt/a8vk/lib/libvulkan_powervr_mesa.so\"#" /opt/a8vk/lib/powervr_icd.json
cat /opt/a8vk/lib/powervr_icd.json
sync
echo DONE
