#!/usr/bin/env python3
"""Send PongoOS shell commands over USB (device 05ac:4141) and print the replies. usage: pongo_cmd.py "peek 0x20e029000" ["poke ..." ...]
Commands run in the order given, one reply printed per command. Nothing is filtered: poke/reset really write/reset the device."""
import sys, time
import usb.core

dev = usb.core.find(idVendor=0x05AC, idProduct=0x4141)
if dev is None:
    raise SystemExit("PongoOS USB device 05ac:4141 not found (iPad must be in the Pongo shell, palera1n closed)")
dev.set_configuration()
c = dev.ctrl_transfer


def command(cmd, limit=10):
    c(0x21, 4, 0xFFFF, 0, b"", timeout=3000)
    c(0x21, 4, 1, 0, b"", timeout=3000)
    c(0x21, 3, 0, 0, (cmd + "\n").encode(), timeout=3000)
    out, end = bytearray(), time.monotonic() + limit
    while time.monotonic() < end:
        st = bytes(c(0xA1, 2, 0, 0, 1, timeout=3000))
        out += bytes(c(0xA1, 1, 0, 0, 0x1000, timeout=3000))
        if st == b"\0":
            break
    return out.decode("utf-8", "replace")


for cmd in sys.argv[1:]:
    print(">>", cmd)
    try:
        print(command(cmd).strip())
    except usb.core.USBError as e:   # e.g. after `reset` the device disappears
        print("(usb error: %s)" % e)
