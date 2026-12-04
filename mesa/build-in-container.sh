#!/bin/bash
# Build Orchard's Mesa (A8 + our A8X device entry) imagination Vulkan driver and the a8vk bundle, inside an aarch64 Debian container.
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq build-essential meson ninja-build pkg-config python3-mako python3-yaml python3-ply python3-packaging glslang-tools \
  libdrm-dev libvulkan-dev libexpat1-dev zlib1g-dev libzstd-dev bison flex libwayland-dev wayland-protocols libx11-dev libxcb1-dev git ca-certificates binutils llvm-dev libclang-dev libclang-cpp-dev libclc-dev libllvmspirvlib-dev spirv-tools libspirv-tools-dev spirv-headers python3-pycparser >/dev/null
cd /out
rm -rf build; meson setup build /mesa --buildtype=release -Dvulkan-drivers=imagination -Dgallium-drivers= -Dplatforms= -Dglx=disabled -Degl=disabled -Dgbm=disabled -Dllvm=enabled -Dmesa-clc=enabled -Dinstall-mesa-clc=false -Dvulkan-layers= -Dtools= 2>&1 | tail -25
ninja -C build 2>&1 | tail -15
bash /vk/make-bundle.sh /out/build /out/bundle 2>&1 | tail -15
ls -la /out/bundle | head -20
