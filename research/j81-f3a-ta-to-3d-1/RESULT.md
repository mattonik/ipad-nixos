# Request 88 result: no real driver touches the PM between TA and 3D; our unchanged PM set is normal; the one TE-side field the 3D reloads from S and never sees non-zero is S+0x70 (-> 0x1420)

Offline only. Nothing touched the hardware.

## Sources

- **The context:**
  - the research log (PA, PB1–PB3, PC);
  - the PA check (S record and PM set at TA end, stall and after M);
  - my request 87 result;
  - module h114 (`f3_g1pm`, `f3_g1ta`, `f3_g2fr`).
- **Orchard Linux `9d08503bd9`:**
  - A9 path: `s8003_submit_geom`/`_frag`, `s8003_job_write`, `s8003_fill_ta`/`_3d`, `s8003_pm_build`/`_clean`/`_feedback`;
  - A8 path: `t7000_submit_geom`/`_frag`, `t7000_ta_write`/`_3d_write`, `t7000_pm_build`, `t7000_pm_feedback`, `t7000_joint`, the PLATFORM block.
- **Orchard docs:** `BRINGUP.md` §8 and `a9/HARD-PROBLEMS.md` J2, M8.
- **Our 19H394 decodes** (addresses and offsets only):
  - the 3D-side PM stack load `0x80009688`;
  - the side copies `0x80009768`/`0x8000986c`;
  - the scene load `0x10017a4c` (both variants);
  - the kernelcache's tunable-name strings.

## Tags

**code**, **fwdis**, **orchard**, **capture**, **inferred**. All readings used are post-`0x402`.

## Short answers

### 1. Host steps between TA and 3D (t1)

**Orchard does none that touch the PM, the lists, the control block or the records.** This holds for both the A9 and the A8 path (code, orchard).

**What the A9 path does:**
- it builds the set (only if it is new or not clean);
- the TA carries CMD_PM (tag 6);
- the 3D goes behind CMD_WAIT {4, TA stamp + 4, TA seq} and is submitted back to back with the TA (Apple's A9 kext does the same).

**What the A8 path adds:** the same barrier, optionally writing the 3D ring entry its TA's partial-render index names (a8_joint).

**Host reads:** stamps only. The PM usage feedback (list `+0x40`/`+0x60`) is read before the *next* geometry job.

**Our flow is the same.** Our TA and 3D microsequences match Orchard's A9 word for word: start/finish arguments, CMD_PM, CMD_WAIT, W+`0x868`. Our host wait for the TA stamp is extra, but harmless.

**The A8-only differences are:**
- the 3D record's dependency object is the TA channel's (W+`0x14`);
- the TA names its partial-render 3D entry;
- the 3D uses the VM's second slot (A9 only).

**So no missing host step was found.**

### 2. What a TA changes in the PM set (t2)

**On a real driver the firmware:**
- rebuilds the free list from the block list on a tag-6 TA;
- stores the PM context into S;
- writes the PM id;
- after a scene, writes usage feedback at list `+0x40` (and clears it at scene start).

**What the firmware leaves alone:** it saves the counters (`+0x20`/`+0x24`) back to the control block only on a PM-id switch (A8 note). With one PM id, our unchanged control block and our ascending, rebuilt free list are what a real driver shows too (inferred).

**What the 3D's scene load reloads from S:**
- `+0x10`/`+0x30`/`+0x90` → `0x1268`/`0x1270`/`0x1280`;
- `+0x50`/`+0x70`/`+0x98` → `0x1418`/`0x1420`/`0x1428`;
- `+0x00`/`+0x08` → two more registers;
- `+0xa0`/`+0xa8`.

**The one field that looks inconsistent is S+`0x70` → `0x1420`, the TE catalogue's companion.** It reads 0 in both scenes, though the triangle's TA allocated TE pages, while the VCE companion S+`0x50` = `0xc000` (capture, fwdis). Its meaning is unknown.

**No other expected-but-missing update was identified.** The feedback words are unread (t3 rank 1).

### 3. Ranked experiments (t3)

1. **Read RGX `0x1400`/`0x1408`/`0x1410` and `0x1418`/`0x1420`/`0x1428`** at TA end, H1 stall and after M, plus the feedback page `F3_PMSET+0x4040`.
2. **Host patch S+`0x70` (`F3_PMSET+0xf0`) ← `0x4000`**, or `0xc000`, with flag `0x80` and an SLC flush.
3. **The same for S+`0x98` (`F3_PMSET+0x118`).**
4. **Probe-write `0x1420`/`0x1428`** after the kick.
5. **The A8 dependency object:** 3D W+`0x14` ← TA channel + `0x1900`.
6. **Submit the 3D without the host TA wait** (the barrier only).
7. **Dump the TA/3D record write-backs.**
8. **A separate PM id for the 3D.**

## Not verified / unknown

- **What `0x1400`–`0x1428` and S+`0x50`/`+0x70`/`+0x98` mean.** No upstream names exist. The `0x14xx` targets and the S sources come from our firmware decode, and the disassembler leaves two targets (S+`0x00`/`+0x08`) unresolved.
- **Whether host reads of `0x14xx` are safe.**
- **When the firmware writes the list `+0x40` feedback** (TA end or scene end).
- **Whether the 19H394 firmware expects A8-form record links** (dependency object, partial-render index), when its offsets are A9's.
- **No A8 PLATFORM fragment tunables apply here.** None of Orchard's A8 PLATFORM fragment names (deferred opaque, max tiles per pipe, frg_vce_inval, frg_ks) appear among the 19H394 kext's tunable strings, so that route is not usable as is.

## Files

- `t1-host-steps-ta-to-3d.tsv`
- `t2-pm-set-after-ta.tsv`
- `t3-ranked-experiments.tsv`
