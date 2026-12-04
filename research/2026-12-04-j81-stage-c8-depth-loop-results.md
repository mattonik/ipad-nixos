# Stage C8 (2026-12-04): depth-tested multi-triangle scenes and a 100-frame loop on the A8X (requests 105, 106 A1)

Payload `artifacts/live/private/stage-c8-payload-20261204/linux.bin` (sha256 761ce212...d1e8). Replays from the researcher's `t5-depth-edit-lists.tsv`. One boot, no kernel change, no fault/timeout/reset in dmesg.

## Depth (request 105): ALL PASS, every count equals the prediction
| Variant | Result (32x32, A=0xff8040ff, B=0xff80ff40) |
|---|---|
| D0 (depth off) | A 92, B 120: draw order wins (B over A) |
| D1 (ISPA 0x00120f00, A near drawn first) | A 120, B 92; (13,13)=A, (15,15)=B, (7,7)=A: A stays on top |
| D1n (control ISPA 0x00320f00, writes off) | A 92, B 120: draw order wins, as predicted (request 91's value was LESS with writes off) |
| D2 (reverse draw order) | identical to D1: the depth test works |
| D3 (three interleaved) | A 75, B 60, (13,13) = C 0xff808080 |
| D1m / D2m (two INDEX_LIST blocks, nonzero INDEX_LIST4) | identical to D1: alternative B works too |
| D1-full | A 393216, B 294912 (exact) |
| D3-full | A 234666, B 208368 (exact) |
Probe note: the researcher's D3 probe points (8,16)=A and (16,8)=B read B and A at my twiddled indices 576 and 384, so either my index math or the notes' labelling is transposed; the counts and (13,13) match exactly, so the geometry is right. Check the panel image to settle it.
No ZLS buffer was needed: depth stays on chip, the background object clears it to 1.0.

## Frame loop (request 106 A1)
`a8-gpu-drm compute FILE N` (new runner mode: N submits in one VM/context, HWRT data index i&1): 100 frames of variant 2: avg 1.43 ms, max 3.4 ms, no fault; PM exhaustion did not occur in 100 frames.
**The ~520 ms is the autosuspend restart (confirmed):** `runtime_status` read `suspended` after ~10 s idle and the next job took 519850 us; after 5 s idle 3260 us. Earlier 520 ms runs all followed idle gaps. The first job after a suspend pays the firmware restart; an animation loop never idles that long.
