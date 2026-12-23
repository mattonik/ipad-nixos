# Orchard's Mesa (the imagination Vulkan driver for Apple's GPUs, plus Zink for OpenGL) built by overriding nixpkgs' mesa recipe.
# Options follow OrchardLinux/packages packages/mesa (aarch64), without the drivers this tablet cannot use.
{ lib, mesa, fetchurl, wayland-protocols, vulkan-loader, src }:
let
  # Mesa 27 needs wayland-protocols 1.49; the pinned nixpkgs has 1.47.
  newerProtocols = wayland-protocols.overrideAttrs (old: {
    version = "1.49";
    doCheck = false; # its tests need a newer wayland
    # Without wayland-scanner it installs the protocol XML only, which is all Mesa reads; 1.24's scanner cannot generate its headers.
    nativeBuildInputs = builtins.filter (p: (p.pname or "") != "wayland-scanner") old.nativeBuildInputs;
    src = fetchurl {
      url = "https://gitlab.freedesktop.org/wayland/wayland-protocols/-/releases/1.49/downloads/wayland-protocols-1.49.tar.xz";
      hash = "sha256-7EyPdJQtbf96zotM5HZPDvn/YYqTXZdOp37e4q0kCxQ=";
    };
  });
in
mesa.overrideAttrs (old: {
  buildInputs = map (p: if (p.pname or "") == "wayland-protocols" then newerProtocols else p) old.buildInputs;
  version = "27.0.0-devel-${src.shortRev or "4c65dd2"}";
  inherit src;
  patches = map (name: ../../mesa/patches-a8 + "/${name}")
    (builtins.attrNames (lib.filterAttrs (n: _: lib.hasSuffix ".patch" n) (builtins.readDir ../../mesa/patches-a8)));
  # nixpkgs' recipe compares headers against its own Mesa version and moves tools and OpenCL that are not built here.
  # nixpkgs keeps clang's libraries apart from LLVM's; mesa_clc only looks next to LLVM's.
  postPatch = ''
    patchShebangs .
    substituteInPlace meson.build --replace-fail "dirs : llvm_libdir" \
      "dirs : [llvm_libdir, '${lib.getLib mesa.llvmPackages.clang-unwrapped}/lib']"
  '';
  # Meson's own defaults for unnamed features: nixpkgs' "enable all of them" asks for Windows and Android ones.
  mesonAutoFeatures = "auto";
  mesonFlags = [
    "--sysconfdir=/etc"
    "-Dplatforms=wayland,x11"
    "-Dvulkan-drivers=imagination"
    "-Dgallium-drivers=zink,llvmpipe,softpipe"
    "-Dvulkan-layers="
    "-Dopengl=true"
    "-Dgles1=disabled"
    "-Dgles2=enabled"
    "-Degl=enabled"
    "-Dgbm=enabled"
    "-Dglx=dri"
    "-Dglvnd=enabled"
    "-Dlibgbm-external=true"
    "-Dllvm=enabled"
    "-Dmesa-clc=enabled"
    "-Dinstall-mesa-clc=false"
    "-Dvideo-codecs="
    "-Dtools="
    "-Dbuild-tests=false"
    "-Dgallium-va=disabled"
    "-Dgallium-rusticl=false"
    "-Dlmsensors=disabled"
    "-Dvalgrind=disabled"
    "-Dlibunwind=disabled"
    "-Dteflon=false"
  ];
  # Every output the recipe declares must exist.
  postInstall = ''
    mkdir -p $opencl $spirv2dxil ''${cross_tools:-}
  '';
  postFixup = ''
    for js in $out/share/glvnd/egl_vendor.d/*.json; do
      substituteInPlace "$js" --replace-fail '"libEGL_' '"'"$out/lib/libEGL_"
    done
    rm -f $out/lib/pkgconfig/dri.pc
    patchShebangs --host --update $out/bin || true
    patchelf --add-rpath ${vulkan-loader}/lib $out/lib/libgallium*.so
  '';
})
