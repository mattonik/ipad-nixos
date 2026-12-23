# Offline Qt Quick shader sweep for the A8X (2026-12-23)

Question: does Orchard's Mesa refuse any shader Qt Quick's scenegraph needs? No iPad needed; everything runs in the `mesa-a8-build` podman image on the Mac.

1. `compile.sh` (container, Qt 6.10 `qtdeclarative/src/quick/scenegraph/shaders_ng` checked out next to it): glslang to SPIR-V, spirv-cross reflection. 57 shaders, all compile.
2. `sweep.sh` (container, `/mesa` = Mesa tree read-only, `/out` = work dir, `/q` = this directory plus `spv/`): builds the pvr ICD and drm-shim, then `pipe.c` creates a graphics pipeline for each of the 37 vertex/fragment pairs (`mkspec.py`) on the shimmed A8X (`PVR_SHIM_DEVICE_BVNC=7.5.8.3`). Refusals show up as `G5P refuses` and `pipeline admitted without programs`.
3. `ctl.sh`: positive control, a shader pair with a no-perspective varying, an offset sample and a gradient sample. Without it a silent harness would look the same as a clean result.

Limits: glslang's SPIR-V, not what Zink produces from Qt's GL ES shaders; colour-only pipeline with premultiplied blend, no depth, no MSAA, no draw-time checks. A clean sweep means the shader compile does not refuse, not that Qt works.
