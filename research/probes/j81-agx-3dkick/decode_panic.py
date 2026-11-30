#!/usr/bin/env python3
"""Decode the stage 1 planned panic (j81-agx-3dkick) from an iPadOS panic report.

usage: decode_panic.py PANIC.ips        decode a report (the .ips JSON, or its panicString pasted as text)
       decode_panic.py --self-test      run on a synthetic report built here (no Apple data)

Reads the panicked CPU's saved registers. Our layout (j81_agx3dkick_shell.S): x0/x1 CLK_CTRL, x2/x3 CLK_STATUS,
x4 SIDEKICK_IDLE, x5 EVENT_STATUS, x6 channel block, x7/x10/x11 ring entry, x12-x16 block words, x17/far 0x3d00.
Field names from the upstream pvr_rogue_cr_defs.h. Keep real reports private (artifacts/live/private/); this
script prints decoded fields only.
"""
import json
import re
import sys

CLK_CTRL = [  # (name, shift); two bits each: 0 OFF, 1 ON, 2 AUTO
    ('ISP', 0), ('TSP', 2), ('TE', 4), ('GPP', 6), ('PM', 8), ('VDM', 10), ('PDS', 12), ('UVS', 14),
    ('SLC', 16), ('TLA', 18), ('USC', 20), ('TPU', 24), ('MCU_L0', 26), ('TPU_MCU_DEMUX', 28),
    ('BIF', 40), ('BIF_SIDEKICK', 42), ('SIDEKICK', 44), ('CDM', 46), ('MCU_L1', 48), ('PBE', 50),
    ('USCS', 52), ('FB_TLCACHE', 54), ('FBDC', 56), ('FBC', 58), ('IPP', 60), ('BIF_TEXAS', 62)]
CLK_STATUS = {0: 'ISP', 1: 'TSP', 2: 'TE', 3: 'GPP', 4: 'PM', 5: 'VDM', 6: 'PDS', 7: 'UVS', 8: 'SLC', 9: 'TLA',
              10: 'USC', 12: 'TPU', 13: 'MCU_L0', 14: 'TPU_MCU_DEMUX', 20: 'BIF', 21: 'BIF_SIDEKICK',
              22: 'SIDEKICK', 23: 'CDM', 24: 'MCU_L1', 25: 'PBE', 26: 'USCS', 27: 'FB_TLCACHE', 28: 'FBDC',
              29: 'FBC', 30: 'IPP', 31: 'BIF_TEXAS', 32: 'MCU_FBTC'}
SIDEKICK_IDLE = {0: 'SOCIF', 1: 'HOSTIF', 2: 'GARTEN', 3: 'TLA', 5: 'MMU', 6: 'FB_CDC'}
EVENT = {0: 'TLA_COMPLETE', 1: 'KERNEL_FINISHED', 2: 'COMPUTE_FINISHED', 3: 'PIXELBE_END_RENDER',
         4: 'ISP_END_MACROTILE', 5: 'TA_FINISHED', 6: 'TA_TERMINATE', 7: 'PM_OUT_OF_MEMORY', 8: 'PM_3D_MEM_FREE',
         9: 'MMU_PAGE_FAULT', 10: 'POWER_COMPLETE', 11: 'POWER_ABORT', 12: 'GPIO_REQ', 13: 'GPIO_ACK',
         14: 'ZLS_FINISHED', 15: 'USC_TRIGGER'}
MODE = {0: 'OFF', 1: 'ON', 2: 'AUTO', 3: '3?'}
PIXEL_UNITS = ('ISP', 'TSP', 'PBE', 'IPP')
WORKING_UNITS = ('USC', 'PDS', 'CDM', 'VDM', 'TE', 'PM')


def panic_text(raw):
    """The panicString from an .ips (header line + JSON body), or the raw text itself."""
    for chunk in (raw, raw.split('\n', 1)[-1]):
        try:
            j = json.loads(chunk)
        except ValueError:
            continue
        if isinstance(j, dict) and 'panicString' in j:
            return j['panicString']
    return raw


def registers(text):
    regs = {}
    for name, val in re.findall(r'\b(x\d{1,2}|fp|lr|sp|pc|cpsr|esr|far):\s*(0x[0-9a-fA-F]+)', text):
        regs.setdefault(name, int(val, 16))	# the first dump is the panicked CPU's saved state
    return regs


def bits(value, names):
    return [n for b, n in sorted(names.items()) if value >> b & 1]


def decode(regs):
    out, need = [], ['x0', 'x1', 'x2', 'x3', 'x4', 'x5', 'x17', 'far']
    missing = [r for r in need if r not in regs]
    if missing:
        return [f'not a stage 1 report, or truncated: missing {", ".join(missing)}']
    if regs['far'] != 0x3d00:
        out.append(f'far = {regs["far"]:#x}, not the 0x3d00 marker: a pointer read faulted first. Only x0-x5 '
                   '(the register reads) are trustworthy; the faulting address is far')
    ctrl = (regs['x1'] & 0xffffffff) << 32 | regs['x0'] & 0xffffffff
    status = (regs['x3'] & 0xffffffff) << 32 | regs['x2'] & 0xffffffff
    modes = {n: MODE[ctrl >> s & 3] for n, s in CLK_CTRL}
    out.append(f'CLK_CTRL {ctrl:#018x}: ' + ' '.join(f'{n}={m}' for n, m in modes.items()))
    out.append(f'CLK_STATUS {status:#x}: running ' + (', '.join(bits(status, CLK_STATUS)) or 'none'))
    out.append(f'SIDEKICK_IDLE {regs["x4"] & 0xffffffff:#x}: idle ' + (', '.join(bits(regs['x4'], SIDEKICK_IDLE)) or 'none'))
    out.append(f'EVENT_STATUS {regs["x5"] & 0xffffffff:#x}: ' + (', '.join(bits(regs['x5'], EVENT)) or 'none'))
    off = [u for u in PIXEL_UNITS if modes[u] == 'OFF']
    out.append('pixel units OFF under iPadOS: ' + (', '.join(off) if off else 'none')
               + ' | working-path units: ' + ' '.join(f'{u}={modes[u]}' for u in WORKING_UNITS))
    if 'x10' in regs:
        out.append(f'ring entry #{regs.get("x9", 0)}: word0 {regs["x10"]:#x} (expect 1), block FW VA {regs.get("x7", 0):#x}, '
                   f'stamp {regs.get("x11", 0):#x} (x22 = {regs.get("x22", 0):#x})')
    if regs.get('x6'):
        out.append(f'channel block kernel VA {regs["x6"]:#x}: +0x140 {regs.get("x12", 0):#x}, +0x200.. '
                   + ' '.join(f'{regs.get(f"x{i}", 0):#x}' for i in range(13, 17)))
    else:
        out.append('channel block pointer was 0: block words not read')
    out.append('doorbell args: x1 (channel) = x23 {:#x}, x2 = x22 {:#x}, x3 = x21 {:#x}, x4 = x20 {:#x}; lane x19 {:#x}'.format(
        *(regs.get(r, 0) for r in ('x23', 'x22', 'x21', 'x20', 'x19'))))
    return out


def synthetic(ctrl, status=0x2200001, far=0x3d00):
    """A made-up report in xnu's arm64 register-dump shape (no Apple data): CLK_CTRL = ctrl, CLK_STATUS = status."""
    r = {0: ctrl & 0xffffffff, 1: ctrl >> 32, 2: status & 0xffffffff, 3: status >> 32, 4: 0x5f, 5: 0,
         6: 0xfffffff1e0144000, 7: 0xc0144000, 8: 0xfffffff1e5000000, 9: 4, 10: 1, 11: 0x12, 12: 1,
         13: 0xc0144300, 14: 0xc0144400, 15: 0, 16: 0, 17: 0x3d00, 18: 0, 19: 0xfffffff1e0100000, 20: 0, 21: 0,
         22: 0x12, 23: 0xfffffff1e0120000}
    dump = ''.join(f'  x{i}: 0x{v:016x}' + ('\n' if i % 4 == 3 else '') for i, v in r.items())
    return ('panic(cpu 0 caller 0xfffffff0072a1234): Kernel data abort. at pc 0xfffffff00a000074\n' + dump +
            f'  pc: 0xfffffff00a000074  cpsr: 0x60400204  esr: 0x96000005  far: 0x{far:016x}\n')


ALL_AUTO = sum(2 << s for _, s in CLK_CTRL)


def self_test():
    lines = decode(registers(panic_text(synthetic(ALL_AUTO))))
    text = '\n'.join(lines)
    assert 'ISP=AUTO' in text and 'PBE=AUTO' in text and 'USC=AUTO' in text, text
    assert 'running ISP, BIF_SIDEKICK, PBE' in text, text
    assert 'pixel units OFF under iPadOS: none' in text, text
    assert 'not the 0x3d00 marker' not in text
    bad = decode(registers(synthetic(ALL_AUTO, far=0xfffffff1e0144140)))
    assert 'not the 0x3d00 marker' in bad[0]
    off = decode(registers(synthetic(ALL_AUTO & ~(3 << 50))))
    assert 'pixel units OFF under iPadOS: PBE' in '\n'.join(off), off
    wrapped = '{"bug_type":"210"}\n' + json.dumps({'panicString': synthetic(ALL_AUTO)})
    assert decode(registers(panic_text(wrapped))) == lines
    print('PASS: decode, marker check, PBE-off detection, .ips wrapping')


if __name__ == '__main__':
    if sys.argv[1:] == ['--self-test']:
        self_test()
    elif len(sys.argv) == 2:
        print('\n'.join(decode(registers(panic_text(open(sys.argv[1], encoding='utf-8', errors='replace').read())))))
    else:
        sys.exit(__doc__)
