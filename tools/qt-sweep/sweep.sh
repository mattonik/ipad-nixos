#!/bin/bash
# inside mesa-a8-build: build the pvr ICD + drm-shim of /mesa (ro) into /out/shim, then create a pipeline for every Qt spec on the shimmed A8X
set -u
cd /out
if [ ! -f shim/build.ninja ]; then
  meson setup shim /mesa --buildtype=release -Dvulkan-drivers=imagination -Dgallium-drivers= -Dplatforms= -Dglx=disabled -Degl=disabled -Dgbm=disabled -Dllvm=enabled -Dmesa-clc=enabled -Dinstall-mesa-clc=false -Dvulkan-layers= -Dtools=drm-shim > shim-setup.log 2>&1 || { tail -20 shim-setup.log; exit 1; }
fi
ninja -C shim > shim-ninja.log 2>&1 || { tail -20 shim-ninja.log; exit 1; }
gcc -O1 -o pipe /q/pipe.c -lvulkan 2>&1 | head
rm -rf specs; python3 /q/mkspec.py /q/spv specs
SHIM=$(find shim -name 'libpowervr_noop_drm_shim.so' | head -1); ICD=$(find shim -name 'powervr_mesa_devenv_icd*.json' | head -1)
echo "shim=$SHIM icd=$ICD"
: > results.txt
for s in specs/*.spec; do
  b=$(basename $s .spec)
  out=$(LD_PRELOAD=$PWD/$SHIM VK_DRIVER_FILES=$PWD/$ICD PVR_I_WANT_A_BROKEN_VULKAN_DRIVER=1 PVR_SHIM_DEVICE_BVNC=7.5.8.3 MESA_DEBUG=warn timeout 120 ./pipe $s 2>&1)
  echo "### $b" >> results.txt; echo "$out" >> results.txt
done
grep -c 'PIPE-OK' results.txt | sed 's/^/pipelines ok: /'; grep -c 'PIPE-FAIL' results.txt | sed 's/^/pipelines failed: /'
