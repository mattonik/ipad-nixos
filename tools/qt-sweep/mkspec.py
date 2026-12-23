#!/usr/bin/env python3
# Pairs Qt Quick scenegraph vertex+fragment shaders, writes one spec per pair for pipe.c (reflection from spirv-cross --reflect JSON).
import json, glob, os, re, sys
d = sys.argv[1]; out = sys.argv[2]; os.makedirs(out, exist_ok=True)
vs = {os.path.basename(f)[:-9] for f in glob.glob(d + '/*.vert.spv')}
VERT_FOR = {'24bittextmask': 'textmask', '32bitcolortext': 'textmask', '8bittextmask': 'textmask', '8bittextmask_a': 'textmask'}
def vert_of(base):
    if base in vs: return base
    if base in VERT_FOR: return VERT_FOR[base]
    b = re.sub(r'(_a)?(_fwidth)?$', '', base)
    if b in vs: return b
    return None
FMT = {'float': 'R32_SFLOAT', 'vec2': 'R32G32_SFLOAT', 'vec3': 'R32G32B32_SFLOAT', 'vec4': 'R32G32B32A32_SFLOAT'}
n = 0; unpaired = []
for f in sorted(glob.glob(d + '/*.frag.spv')):
    base = os.path.basename(f)[:-9]; v = vert_of(base)
    if not v: unpaired.append(base); continue
    vj = json.load(open(f'{d}/{v}.vert.json')); fj = json.load(open(f'{d}/{base}.frag.json'))
    lines = [f'name {base}', f'vs {d}/{v}.vert.spv', f'fs {f}']
    for i in sorted(vj.get('inputs', []), key=lambda i: i['location']):
        lines.append(f"attr {i['location']} {FMT.get(i['type'], 'R32G32B32A32_SFLOAT')}")
    seen = {}
    for j in (vj, fj):
        for k, ty in (('ubos', 'ubo'), ('textures', 'tex')):
            for r in j.get(k, []): seen[(r['set'], r['binding'])] = ty
    for (s, b), ty in sorted(seen.items()): lines.append(f'{ty} {s} {b}')
    open(f'{out}/{base}.spec', 'w').write('\n'.join(lines) + '\n'); n += 1
print(n, 'specs; unpaired fragment shaders:', unpaired)
