# J81 (A8X GPU, Orchard DRM driver) benchmarks, 2026-12-04

Method: `boot/orchard-stage/hardening/bench.sh` on the booted iPad (stage C9 payload, display copy off, GPU runtime-PM active). Time = the runner's submit-to-fence for the geometry+fragment (or compute) job, one VM/context looped N times, first frame dropped (it can pay the 0.5 s firmware restart). GPU clock/DVFS state is whatever the firmware leaves; thermal state not logged. One run each, spread is small (min/max within ~15%).

| Case | avg | min-max | derived |
|---|---|---|---|
| compute job, 1 dword store (per-job floor) | 0.63 ms | 0.56-0.71 | |
| render 32x32 Gouraud | 1.40 ms | 1.24-1.51 | |
| full panel 3.1 Mpx, flat colour (1 triangle covers everything) | 3.92 ms | 3.46-4.13 | 802 Mpx/s, 3.2 GB/s of target stores |
| full panel, position ramp (ALU) | 3.63 ms | 3.09-3.91 | 866 Mpx/s |
| full panel, Gouraud | 3.97 ms | 3.53-4.11 | 793 Mpx/s |
| full panel, texture nearest | 4.58 ms | 4.24-4.67 | 687 Mpx/s |
| full panel, texture bilinear | 4.56 ms | 4.10-4.75 | 690 Mpx/s (bilinear costs nothing over nearest) |
| full panel, two triangles + depth test (~0.69 Mpx shaded) | 3.76 ms | 3.47-4.06 | same cost as covering everything |
| 100 / 500 / 1500 small textured depth-tested triangles | 4.0 / 4.7 / 5.6 ms | | marginal ~1.7 then ~0.9 us per triangle |
| 3000 / 10000 triangles | 14.5 / 48.6 ms | | ~3.5-4.5 us per triangle (those triangles average ~8 kpx each, so this is shading/area bound, not setup bound) |
| compute gradient kernel, 12 MiB of 4-byte stores | 42.5 ms | 35.3-66.1 | ~0.3 GB/s: 11x slower than the pixel-output path for the same bytes |
| rotating cube frame (12 triangles, UBO rewrite) | 3.67 ms | 3.49-3.95 | ~270 fps possible from the GPU |

What it says:
- A full-panel frame costs ~3.5-4 ms whatever it draws: the floor is the tile traffic for the whole 12 MiB target (3072 tiles cleared by the background object and stored by the PBE), ~3.2-3.5 GB/s. Coverage (0.7 vs 3.1 Mpx) barely matters; a texture lookup adds ~0.6 ms per full-panel frame (~15%), bilinear is free.
- The GPU is not the bottleneck of our animation path: 3.7 ms per frame against ~13 ms for the CPU copy into /dev/fb0 (measured earlier: ~30 fps end to end). Direct scanout (request 107) removes the larger part.
- To go faster than ~270 fps full-panel you would render a smaller target or fewer tiles (damage rectangle / scissor), not optimise shaders.
- Compute stores are slow (un-coalesced single-word stores); use the pixel-output path for bulk fills.
- Per-job overhead is small: 0.6 ms compute, 1.4 ms for the smallest render.
