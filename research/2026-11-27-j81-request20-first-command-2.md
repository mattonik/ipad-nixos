# Research request 20: why the J81 firmware ignores our first device-control command (run 69), and what exactly wakes its ring poll

Same stock 19H394 J81 kernelcache and kexts as requests 6-19. Offline only; tag claims code / adt / capture / inferred / orchard. Overnight task. Follow-up to request 19 (its result may still be pending: if so, answer this one on top of whatever you found there).

## What we did (run 69, 2026-11-26; log `context/notes/2026-11-22-j81-gpu-f1-f2-result.md`, "Run 69")
Firmware boots to alive (event record type 0, +4 = idle PC 0x80009c14, +8 = 0x8000a2c8; event ring write idx 1; we drain it by advancing read idx at event ctl +0). Then, in state 1 (Fender +0x1000 = 0x11 done, request 1 complete), from the host:
1. wrote state block +0x1020 = 0 (so a PerfCtrSamplerCommitCounterList has an empty list);
2. wrote ONE 20-byte entry {type=8, arg=0, 0, 0, 0} at device-control buffer (root ring 3) + prod*20 (prod 0), wmb;
3. wrote producer index 1 at DEVCTL ctl +0x10 (uncached DMA memory, consumer index is ctl +0), wmb;
4. wrote Fender +0x14 = 7, then RGX 0xb00 = 0x10 (Orchard's TA kick value; we used it because we found no DC-specific kick).
Result: consumer index stayed 0 for 3 s (12 x 250 ms), no event record, no BIF fault, no heap change besides the earlier alive. Firmware threads: T0 running idle loop (PC samples earlier), T1 not started by us (cfg +0x2f0 = 0x8000b3c8_20000000 only recorded).

## Questions
Q1. **What wakes the firmware's ring processing.** In the firmware's idle loop (alive PC 0x80009c14, +8 = 0x8000a2c8): does it poll ring producer indices on a timer/tick, or sleep until an interrupt/doorbell (which MTS/SW-interrupt register, which bit, which value per ring, esp. device-control)? Apple's J81 host doorbell code (kext) is the primary source: list every register write the host does to wake the firmware for each ring (TA, 3D, CL, DEVCTL), with value computed from what. Is the kick `RGX 0xb00 = 0x10` right for the DC ring, and are other writes needed (an MTS_SCHEDULE register, META SW interrupt, Fender `+0x14`, AIC SW-int page 0x20e104000 which we mapped for the firmware)?
Q2. **Does the firmware need thread 1 or a started timer?** Config +0x2f0 holds thread 1 {sp high, pc low}. Is the second META thread (the one that runs ring processing / scheduler) started by the HOST (T1ENABLE/T1 SP/PC writes), by the firmware itself, or by the first kick? What does the host write (core regs, TXENABLE bits) between state-1 and the first command in Apple's J81 sequence? Our slave-port access stalls (PM/META protect flags), so tell us if a Fender/MTS route exists.
Q3. **Ring entry and index encoding.** Confirm control block layout for DEVCTL on J81: read idx offset, write idx offset (we use +0 consumer, +0x10 producer), size/mask fields the firmware reads (are they in the root block, state block, or the ctl block itself, and did we leave them zero?), entry stride and whether prod/cons count entries or bytes, wrap rule, and whether type 8 / arg 0 is a valid first command or must carry a heap pointer (fwaddr) in the arg field.
Q4. **Preconditions the firmware may be waiting on.** Anything the idle loop requires before consuming ring entries: a "host ready"/init-done flag in state block or root (offsets), power-state handshake (+0x1000..?), POLICY or perf-state flags, the log/trace buffer enable. Give offsets and values and mark which we already set (blob f: root/state/config/POLICY/perf table/hardware objects as in context notes).
Q5. **Next experiments**, one variable per boot, exact values for the first two (for example a different kick value or the SW-interrupt write, T1 start with specific SP/PC, a re-send after a delay), plus what to read back to distinguish "never woken" from "woken, entry rejected" (which memory words change, which event type appears).

## Constraints
No Apple binary content beyond addresses, offsets, field names and small constants; quoting Orchard's public docs is fine. Tables as TSV with sources. Reply into `from-builder/2026-11-27-j81-f3a-first-command-2-result/` (RESULT.md plus tsv files).
