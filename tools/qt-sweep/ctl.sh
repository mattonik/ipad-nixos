#!/bin/bash
# positive control: shaders using forms the control build is known to refuse
cd /out; mkdir -p ctl; cd ctl
glslangValidator -V --target-env vulkan1.1 -o zctl.vert.spv /q/ctl/zctl.vert >/dev/null && glslangValidator -V --target-env vulkan1.1 -o zctl.frag.spv /q/ctl/zctl.frag > /dev/null || exit 1
printf 'name zctl\nvs /out/ctl/zctl.vert.spv\nfs /out/ctl/zctl.frag.spv\nattr 0 R32G32B32A32_SFLOAT\nattr 1 R32G32_SFLOAT\ntex 0 1\n' > zctl.spec
SHIM=/out/shim/src/imagination/drm-shim/libpowervr_noop_drm_shim.so; ICD=/out/shim/src/imagination/vulkan/powervr_mesa_devenv_icd.aarch64.json
LD_PRELOAD=$SHIM VK_DRIVER_FILES=$ICD PVR_I_WANT_A_BROKEN_VULKAN_DRIVER=1 PVR_SHIM_DEVICE_BVNC=7.5.8.3 MESA_DEBUG=warn /out/pipe zctl.spec 2>&1 | grep -v border
