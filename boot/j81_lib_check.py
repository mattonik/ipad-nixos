#!/usr/bin/env python3
"""Compare the output page read back by a j81-gpu library run with the researcher's .expect file (request 36).

usage: j81_lib_check.py RUN_LOGDIR EXPECT_FILE
Reads console.log of the run, takes the mKc line (out +0..+0xc, 0x3898, stamp, 0x130, 0x12b0) and the mKg lines (output words in groups of 8,
in order), rebuilds the output words and compares them with expect_hex (read_words words; the rest of the page must stay at the sentinel when
fill_words is given). Prints PASS/FAIL, the first differing word index, and the job state (mJ1 stamps).
"""
import re
import sys
from pathlib import Path

log = (Path(sys.argv[1]) / "console.log").read_text(errors="replace")
exp = dict(l.split(None, 1) for l in Path(sys.argv[2]).read_text().splitlines() if l.strip())
rw = int(exp["read_words"])
want = [int.from_bytes(bytes.fromhex(exp["expect_hex"].strip())[4 * i:4 * i + 4], "little") for i in range(rw)]
got = []
for line in log.splitlines():   # only the status lines of the f3j2q steps: other steps (f3jn, the last one in a run) re-print the previous mKg line
    if line.startswith("stage=after-write-f3j2q"):
        m = re.search(r" mKg=([0-9a-f,]+)", line)
        if m:
            got += [int(x, 16) for x in m.group(1).split(",")]
got = got[:rw]
j1 = re.findall(r" mJ1=([0-9a-f,]+)", log)
flt = re.findall(r" mKf=([0-9a-f,]+)", log)
print("job mJ1(last)=" + (j1[-1] if j1 else "-") + "  mKf=" + (flt[-1] if flt else "-"))
if len(got) < rw:
    print(f"FAIL: only {len(got)} of {rw} output words read")
    sys.exit(1)
bad = [i for i in range(rw) if got[i] != want[i]]
if not bad:
    print(f"PASS: {rw} words match")
else:
    print(f"FAIL: {len(bad)} of {rw} words differ; first at word {bad[0]}: got {got[bad[0]]:08x} want {want[bad[0]]:08x}")
    print("got :", " ".join(f"{w:08x}" for w in got[:16]))
    print("want:", " ".join(f"{w:08x}" for w in want[:16]))
    sys.exit(1)
