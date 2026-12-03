# Orchard A8X driver, stage C: PASS, the first compute jobs through the DRM driver (2026-12-03)

Payload `artifacts/live/private/stage-c-payload-20261203/linux.bin` (private; sha256 2ba4971c...b69): series patches 1-11 + 12a (`j81-series`, `t7001_submit_compute`), our m1n1 (0003), the real 19H394 LDR, Orchard's static DRM test program `a8-gpu-drm` and `compute.rpl` generated from our library job `store1` (`boot/orchard-stage/gen_j81_compute_rpl.py`: USC image at the PDS heap base 0x3_00000000, output relocated to 0x1_00116000, PDS HALT at +0x20, the command stream encoded as pvr_stream.c reads it). Boot as stage B (`j81-gpu-stage b`: A8X PMGR prepared, CORE_REVISION 0x00070500, firmware up and taking commands, renderD128), then `j81-gpu-stage c`.

Result (serial shell, `boot/j81_serial_shell.py`):
```
== compute job 1   submitting 1 compute job   jobs ended after 899 us
out[0..3] 0xcafe0001 0xdead0001 0xdead0001 0xdead0001
RESULT compute PASS 1/1 dwords 0xcafe0001 at 0x100116000      exit status 0
== compute job 2   ... jobs ended after 731 us   RESULT compute PASS ...  exit status 0
```
Both jobs ran through DRM_PVR (CREATE_VM_CONTEXT, CREATE_BO, VM_MAP, CREATE_CONTEXT, SUBMIT_JOBS, syncobj wait) and the GPU wrote the kernel's dword (0xcafe0001) into the user-mapped output BO, the rest of the page still at the sentinel 0xdead0001. The second job reuses the record (stamps 1 -> 2). No `stream rejected`, `timed out`, `refused`, `fault`, `hang` or `LOG control` line appeared in dmesg after the jobs, and the iPad stayed up. So the assumptions of the test (only the four main-stream fields in the compute command, PDS code/data fields as heap-relative offsets, no extra kernel arguments) hold, and patch 12a (A9 compute record with the A8X words: cluster mask 0xff, descriptor 0x00900004, the 50-copy padded microsequence with the CLK_STATUS poll, the A8 doorbell) works on the J81. The warn-once for LOG lanes 1-3 did not fire.
Not yet exercised: long kernels (the pad), many jobs, TA/3D (12b/12c), suspend/resume (autosuspend 10 s; power/control=on was set), scanout.
Next: more constant-output kernels through the same replay path (a long spin kernel for the pad/CLK_STATUS wait), then 12b (A9-form PM set + TA) and 12c (3D).
