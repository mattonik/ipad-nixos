#!/bin/sh
# Benchmarks (2026-12-04): GPU time per frame from the runner's loop mode ("jobs ended after X us" = submit to fence, first frame dropped: it can pay the firmware restart), display copy off.
rm -f /tmp/j81-show
bench() {   # name file frames pixels triangles
  timeout 300 a8-gpu-drm compute $2 $3 2>&1 | grep 'jobs ended' | awk -v name="$1" -v px="$4" -v tri="$5" '
    NR>1 { t=$(NF-1); n++; s+=t; if(min==""||t<min)min=t; if(t>mx)mx=t }
    END { avg=s/n; printf "%-34s frames %4d avg %8.0f us  min %8.0f  max %8.0f", name, n, avg, min, mx;
          if(px>0) printf "  %7.0f Mpx/s", px/avg; if(tri>0) printf "  %6.2f Mtri/s", tri/avg; printf "\n" }'
}
D=${1:-/tmp}; J=/usr/share/j81
echo "--- per-job floor"
bench "compute store1 (1 dword)" $J/compute.rpl 300 0 0
bench "render 32x32 Gouraud (1.4k px)" $J/s2.rpl 300 1024 0
echo "--- fill rate, full panel 3145728 px (one triangle covers every pixel)"
bench "flat colour" $J/full.rpl 100 3145728 0
bench "position ramp (ALU)" $J/s3b-full.rpl 100 3145728 0
bench "Gouraud (iterated colour)" $D/bCov2.rpl 100 3145728 0
bench "texture nearest" $D/bCovT2.rpl 100 3145728 0
bench "texture bilinear" $D/bCovT3.rpl 100 3145728 0
echo "--- depth/overdraw, full panel"
bench "two tri depth LESS (D1 full)" $J/sD1-full.rpl 100 688128 0
echo "--- triangle rate, small textured depth-tested triangles on the full panel"
bench "100 triangles" $D/sS100.rpl 100 0 100
bench "500 triangles" $D/sS500.rpl 100 0 500
bench "1500 triangles" $D/sS1500.rpl 100 0 1500
bench "3000 triangles" $D/sW3000.rpl 50 0 3000
bench "10000 triangles" $D/sW10000.rpl 30 0 10000
echo "--- compute store bandwidth (blgrad: 12 MiB of stores per job)"
bench "compute gradient 12 MiB" $J/grad.rpl 100 3145728 0
echo "--- vertex fetch rotation (cube, 36 vertices, 12 tris, no display copy)"
bench "cube 90 frames (UBO rewrite)" $D/sCube-full.rpl 90 0 12
touch /tmp/j81-show
