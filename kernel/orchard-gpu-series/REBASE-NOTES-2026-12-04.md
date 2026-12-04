# Rebase of the A8X series onto OrchardLinux/linux main (2026-12-04): attempted, stopped after 2 patches

Base of the series: 9eebaa9993c0c (2026-12-02). Upstream main: 56c992e91b717 (2026-12-04), 348 commits ahead, 45 in the series' files (drivers/gpu/drm/imagination, the apple,s8003-gpu binding, t7001*.dts*). `drivers/gpu/drm/imagination/pvr_apple_s8003.c` alone changed +339/-30 upstream (shared PM pools between VMs, per-device performance tables from the OPP/ADT, uncached firmware job records, phase-time accounting at record reuse, the A9 job-record layout switches dropped).

What happened (`git rebase origin/main` on a scratch branch, aborted; `j81-series` is untouched):
- patch 1 (layout table): one conflict, resolved (keep upstream's per-device `s->mhz`/`s->mv`/`perf_count` and our `fw->plat_*` offsets);
- patch 2 (layout by hash): one struct conflict, keep both;
- patch 3 (INIT/CONTROL/POLICY on the A9 writers): two conflicts, one needs a real decision: our patch deletes the A8-specific INIT writer block that upstream also edited, so upstream's edits (per-device perf tables and platform words) must be ported into the shared A9 writers by hand; the struct `soc` fields also differ (`nr_mhz`, `perf_states` vs upstream's `perf_count`).
- patches 4-15 not tried; later ones (PM set, geometry/fragment/compute jobs, 3D record tail) overlap upstream's PM-pool sharing and record-layout refactors, so they will conflict semantically, not just textually.

Practical consequences: a real rebase is a long, careful session, and each rebased stage must be re-verified on the iPad (the stage replays and payload recipe are in boot/orchard-stage). Worth doing as: (1) fork + push the old-base branch for safekeeping, (2) rebase in the order of the series with hardware checks after patches 3, 8 (compute), 13 (TA), 14 (3D), (3) then the display DT patch 15 (independent of the GPU patches; it applies to main with `git apply -C1` for t7001.dtsi and a hand-placed hunk in t7001-j81.dts), possibly as its own small PR first, since it is the easiest to review.
Local note: two netfilter headers (xt_CONNMARK.h, xt_MARK.h) show as modified on macOS because of a case-insensitive collision with xt_connmark.h; set `git update-index --skip-worktree` on them to keep `git rebase` happy.
