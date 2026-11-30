"""Static contracts for the stage 1 cave and its KPF component (no device needed)."""
import re
from pathlib import Path

here = Path(__file__).parent
s = (here / 'j81_agx3dkick_shell.S').read_text()
c = (here / 'j81_agx3dkick_capture.c').read_text()
body = s.split('_j81_agx3dkick_entry:', 1)[1].split('_j81_agx3dkick_end:', 1)[0]
device = re.sub(r'#ifdef J81_AGX3DKICK_HOSTTEST.*?#else', '', body, flags=re.S).replace('#endif', '')
ins = [l.split()[0] for l in device.splitlines() if l.strip() and not l.strip().endswith(':') and not l.strip().startswith(('/*', '*', '#'))]

# 1. the device path only loads: no store, no system-register write, no call, no return
assert not any(i in ('str', 'stp', 'stlr', 'stxr', 'stlxr', 'msr', 'bl', 'blr', 'ret', 'br') for i in ins), ins
# 2. the six RGX reads, through x8 only, come before any pointer dereference
reads = re.findall(r'ldr w(\d), \[x8(?:, #(0x[0-9a-f]+))?\]', device)
assert [(int(r), int(o or '0', 16)) for r, o in reads] == [(0, 0), (1, 4), (2, 8), (3, 0xc), (4, 0x3c8), (5, 0x130)], reads
first_deref = device.index('[x23, #0x120]')
assert all(device.index(f'[x8, #{o}]') < first_deref for o in ('0x4', '0x8', '0xc', '0x3c8', '0x130'))
# 3. only the allow-listed register offsets are read (no other x8-relative access)
assert len(re.findall(r'\[x8\b', device)) == 6
# 4. x18-x30 and sp are never written
assert not re.search(r'^\s*\w+\s+(?:w|x)(?:1[89]|2\d|30)\b', device, re.M), 'writes a preserved register'
assert not re.search(r'\bsp\b', device)
# 5. the block reads are guarded by a null check and bounded to the first 0x210 bytes
assert 'cbz x6, Lno_block' in device
assert max(int(o, 16) for o in re.findall(r'\[x6, #(0x[0-9a-f]+)\]', device)) == 0x20c
# 6. the planned fault: marker in x17, a load from it, then brk as fallback; no loop back
assert 'mov x17, #0x3d00' in device and 'ldr wzr, [x17]' in device and 'brk #0x3d00' in device
assert 'b _j81_agx3dkick_fault' not in device
# 7. the KPF component: one exact signature, word 3 = mov w9, #0x11, plain b, UUID and version gate, device flag
assert '0x34000160, 0xf940d668, 0xf9468908, 0x52800229, 0xb90b0109, 0xa9457bfd' in c
assert '#define SITE_WORD 3' in c and '0x14000000U' in c and '0x94000000U' not in c
assert 'count == 1' in c and 'memcmp(site, expected' in c
assert '0xcc, 0x26, 0xbe, 0x6a' in c and 'xnuMinor != 241' in c
assert 'J81_AGX3DKICK_DEVICE_BUILD' in c and '"com.apple.AGXG4G", "__TEXT_EXEC", "__text"' in c
print('PASS: loads only, register reads first, bounded block reads, planned fault, exact single-site patch')
