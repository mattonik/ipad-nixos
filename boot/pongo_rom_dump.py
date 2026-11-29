#!/usr/bin/env python3
"""Read-only dump of the A8X SecureROM through the PongoOS USB shell (device 05ac:4141, i.e. right after palera1n/checkm8, BEFORE load_m1n1).

usage: pongo_rom_dump.py [--base 0x100000000] [--size 0x80000] [--out DIR] [--mock]
One `physdump <phys>` per 16 KiB page (PongoOS maps the page at 0xc10000000 and hexdumps it). Stops at the first page that does not come
back complete (1024 lines of 16 bytes) or that is all 00/ff (unmapped). Writes DIR/securerom-<base>.bin, .sha256 and the raw transcript.
Nothing is written to the device; the only side effect is the mapping PongoOS itself makes for physdump.
"""
import argparse, hashlib, re, sys, time
from pathlib import Path

PAGE = 0x4000
LINE = re.compile(r"^0x([0-9a-f]+): ((?:[0-9a-f]{2} ){16})", re.M)


class Usb:
    def __init__(self):
        import usb.core
        self.err = usb.core.USBError
        self.dev = usb.core.find(idVendor=0x05AC, idProduct=0x4141)
        if self.dev is None:
            raise SystemExit("PongoOS USB device 05ac:4141 not found (iPad must be in the Pongo shell)")
        self.dev.set_configuration()

    def command(self, cmd, limit=30):
        c = self.dev.ctrl_transfer
        c(0x21, 4, 0xFFFF, 0, b"", timeout=3000)
        c(0x21, 4, 1, 0, b"", timeout=3000)
        c(0x21, 3, 0, 0, (cmd + "\n").encode(), timeout=3000)
        out, end = bytearray(), time.monotonic() + limit
        while time.monotonic() < end:
            st = bytes(c(0xA1, 2, 0, 0, 1, timeout=3000))
            out += bytes(c(0xA1, 1, 0, 0, 0x1000, timeout=3000))
            if st == b"\0":
                return out.decode("utf-8", "replace")
        raise SystemExit("USB command timeout: " + cmd)


class Mock:
    """Fake shell for the self-test: page n is bytes (i*7+n) & 0xff."""
    def command(self, cmd, limit=30):
        phys = int(cmd.split()[1], 16)
        data = bytes(((i * 7 + (phys >> 14)) & 0xff) or 1 for i in range(PAGE))
        return "".join("0xc10000%03x: %s |ascii|\n" % ((0x000 + i) & 0xfff, " ".join("%02x" % b for b in data[i:i + 16]) + " ")
                       for i in range(0, PAGE, 16))


def page(sh, phys, log):
    txt = sh.command("physdump %x" % phys)
    log.append("### physdump %x\n%s\n" % (phys, txt))
    rows = LINE.findall(txt)
    if len(rows) != PAGE // 16:
        raise SystemExit("page %#x: %d lines instead of %d (output truncated or the read faulted); stopping" % (phys, len(rows), PAGE // 16))
    data = b"".join(bytes.fromhex(r[1]) for r in rows)
    if len(set(data)) == 1 and data[0] in (0, 0xff):
        raise SystemExit("page %#x reads as all %02x: not mapped ROM; stopping" % (phys, data[0]))
    return data


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--base", type=lambda x: int(x, 0), default=0x100000000)
    a.add_argument("--size", type=lambda x: int(x, 0), default=0x80000)
    a.add_argument("--out", default="artifacts/live/private/securerom-t7001")
    a.add_argument("--mock", action="store_true")
    a = a.parse_args()
    sh = Mock() if a.mock else Usb()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    log, blob = [], bytearray()
    try:
        for off in range(0, a.size, PAGE):
            blob += page(sh, a.base + off, log)
            print("page %#x ok" % (a.base + off), flush=True)
    finally:
        tag = "%x" % a.base
        (out / ("transcript-%s.txt" % tag)).write_text("".join(log))
        if blob:
            (out / ("securerom-%s.bin" % tag)).write_bytes(bytes(blob))
            h = hashlib.sha256(bytes(blob)).hexdigest()
            (out / ("securerom-%s.bin.sha256" % tag)).write_text("%s  securerom-%s.bin\n" % (h, tag))
            print("wrote %d bytes, sha256 %s" % (len(blob), h))


main()
