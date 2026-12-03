# Orchard A8X driver, stage B: PASS, the first real driver boot of the A8X (2026-12-03)

Payload `artifacts/live/private/stage-b-payload-20261203/linux.bin` (private: contains Apple's 19H394 LDR; sha256 77f8d208...b35a): the stage A recipe (`boot/orchard-stage/`) with the real LDR (sha256 55018c7e...092c2f, verified inside the initramfs) and the 0x800 zero border file. Series branch `j81-series` patches 1-10 + the request-99 fixes, our m1n1 with `boot/m1n1/patches/0003`. PongoOS -> `boot/load_m1n1.py` -> USB serial shell -> `j81-gpu-stage b` (= `modprobe powervr exp_hw_support=1 dyndbg=+p`).

Result (dmesg, `boot/j81_serial_shell.py`):
```
powervr 201000000.gpu: A8X: PMGR prepared for the power domain
powervr 201000000.gpu: A8X GPU: CORE_REVISION 0x00070500 CORE_ID 0x011b0803
powervr 201000000.gpu: [drm] Running on unsupported hardware; you may encounter bugs!
powervr 201000000.gpu: GFX firmware is up (power state 1)
powervr 201000000.gpu: GFX firmware takes commands
[drm] Initialized powervr 1.0.0 for 201000000.gpu on minor 1
```
`/dev/dri/card1` and `/dev/dri/renderD128` exist; powervr (+ drm_gpuvm, drm_exec, gpu_sched) loaded; about a minute later no errors, no reset. Timeline: modprobe at ~7.7 s (module load), PMGR prepared 7.70 s, core ID read 8.12 s (0.41 s: genpd-free power-on, bridges, Fender wake), firmware alive and taking commands at 8.33 s, DRM initialized 8.33 s. The "unsupported hardware" line is the experimental BVNC 7.5.8.3 (`exp_hw_support=1`).

What this proves: patches 1-10 and the request-99 power model (no power-domains; the driver owns PS_GFX), the PMGR pre-power stores in the module's order, the bridge settings forwarded from the ADT (528-byte `apple,bridge-settings`, written with the 0xc1000 region), the SLC word, the LDR-derived image layout and the hash-keyed layout, the 19H394 firmware boot to the alive event and the first DC command, all on the real J81 with Orchard's powervr driver instead of our experiment module. The dyndbg lines added nothing beyond these (the A8X path logs little at debug level).
Not yet exercised: jobs (`no_jobs` = true until patch 12: A9-form TA/3D/compute records, PM control, the 0x628/0xfd8 words), the ring lane stride (lanes 1-3 unused), runtime suspend/resume (autosuspend 10 s: no message seen), scanout.
Next: patch 11 (ring lane, keep 0x30), patch 12 (records so a compute job and then the 1536x2048 triangle run through the DRM render node), then Mesa.
