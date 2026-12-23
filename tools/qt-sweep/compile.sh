#!/bin/bash
# inside the container: GLSL (Qt 6.10 scenegraph shaders_ng, Vulkan-style 440) -> SPIR-V + reflection JSON
set -u
apt-get update -qq >/dev/null 2>&1; apt-get install -y -qq spirv-cross >/dev/null 2>&1
mkdir -p /q/spv; cd /q
ok=0; bad=0
for f in qtdeclarative/src/quick/scenegraph/shaders_ng/*.vert qtdeclarative/src/quick/scenegraph/shaders_ng/*.frag; do
  b=$(basename $f)
  if glslangValidator -V --target-env vulkan1.1 -o spv/$b.spv $f > spv/$b.log 2>&1; then
    spirv-cross spv/$b.spv --reflect > spv/$b.json 2>/dev/null; ok=$((ok+1))
  else bad=$((bad+1)); echo "GLSL FAIL $b: $(grep -m1 -i error spv/$b.log)"; fi
done
echo "compiled ok=$ok failed=$bad"
