# Stage C4 result (2026-12-03, payload stage-c4, patch 14 amended)

- b, c, t: pass, FAULT_LINES=0.
- r (clear x3): run 1 renders; the firmware then stops serving the DC ring (consumer 9 / producer 10); runs 2/3 fail. op 0xf/0x14 insertion, RGX 0xb08/0xb00 pokes: no effect.
- Runtime-PM reset (`echo auto > /sys/bus/platform/devices/201000000.gpu/power/control`, wait ~14 s, status "suspended") restarts the firmware without DFU; next job boots it.
- r2 (two pairs, one VM): both runs report PASS 1024/1024, but FAULT_LINES=22 and the second batch takes ~5.7 s (DC timeout recovery).
- tri (after PM reset): run 1 RESULT PASS counts (904 x 0xff0000ff, 120 x 0xff00ff00): **the triangle renders through the DRM path**. Run 2 FAIL (same post-3D wedge, fragment stamps "0 1", DC consumer 1 / producer 2, slot tag seen 0x0, VM attach -71).
- Open: post-3D wedge. Remaining separators: TAKEN=1 in PM list, skip park, PLATFORM +0x254, mirror stamp wait, park VM lacks PM/aux mappings.
