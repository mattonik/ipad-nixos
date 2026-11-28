#!/usr/bin/env python3
"""Request 45: pack and unpack Rogue csbgen words from Mesa's XML (src/imagination/csbgen/rogue/*.xml), as data.

It follows gen_pack_header.py's field rules: a struct is `length` 32-bit words, little-endian; a field covers bits
[start, end] of the whole struct; `address` fields hold (addr >> shift) at `start`; enum fields take an enum value's
name or a number; `mbo` fields are must-be-one bits; a field's `default` applies when not given. <condition> blocks
(if/else/endif) are evaluated against FEATURES below: every check not listed is FALSE, and the result says so.

usage:
  csbpack.py XMLDIR pack FILE STRUCT field=value ...   -> the words (hex)
  csbpack.py XMLDIR unpack FILE STRUCT word ...        -> the fields
  csbpack.py XMLDIR show FILE STRUCT                   -> the field list
Reads XML only; executes nothing from it.
"""
import sys
import xml.etree.ElementTree as ET

FEATURES = {}   # e.g. {'ROGUEXE': False}: unknown checks count as False (reported in 'show')


def num(s):
    s = s.strip()
    return int(s, 0)


class Model:
    def __init__(self, path):
        self.root = ET.parse(path).getroot()
        self.enums = {}
        for e in self.root.iter('enum'):
            self.enums[e.get('name')] = {v.get('name'): num(v.get('value')) for v in e.findall('value')}
        self.structs = {s.get('name'): s for s in self.root.iter('struct')}
        self.unknown_checks = set()

    def fields(self, sname):
        s = self.structs[sname]
        out, stack = [], [(True, True)]   # (active, condition value) per open if
        for el in s:
            if el.tag == 'condition':
                t, chk = el.get('type'), el.get('check')
                if t == 'if':
                    if chk not in FEATURES:
                        self.unknown_checks.add(chk)
                    c = bool(FEATURES.get(chk, False))
                    stack.append((stack[-1][0] and c, c))
                elif t == 'else':
                    _, c = stack.pop()
                    stack.append((stack[-1][0] and not c, not c))
                elif t == 'endif':
                    stack.pop()
            elif el.tag == 'field' and stack[-1][0]:
                out.append(el)
        return int(s.get('length')), out

    def value(self, f, v):
        ty = f.get('type')
        if isinstance(v, str):
            if ty in self.enums and v in self.enums[ty]:
                return self.enums[ty][v]
            if ty == 'bool':
                return {'true': 1, 'false': 0}.get(v.lower(), None) if not v[0].isdigit() else num(v)
            return num(v)
        return v

    def pack(self, sname, given):
        length, fields = self.fields(sname)
        word = 0
        names = {f.get('name') for f in fields}
        for k in given:
            if k not in names:
                raise SystemExit(f'{sname}: no field {k} (fields: {sorted(names)})')
        for f in fields:
            st, en, ty = int(f.get('start')), int(f.get('end')), f.get('type')
            width = en - st + 1
            if ty == 'mbo':
                word |= ((1 << width) - 1) << st
                continue
            if f.get('name') in given:
                v = self.value(f, given[f.get('name')])
            elif f.get('default') is not None:
                v = self.value(f, f.get('default'))
            else:
                continue
            if ty == 'address':
                v >>= int(f.get('shift'))
            if v >> width and ty != 'int':
                raise SystemExit(f'{sname}.{f.get("name")}: {v:#x} does not fit {width} bits')
            word |= (v & ((1 << width) - 1)) << st
        return [(word >> (32 * i)) & 0xFFFFFFFF for i in range(length)]

    def unpack(self, sname, words):
        length, fields = self.fields(sname)
        word = sum(w << (32 * i) for i, w in enumerate(words))
        res = []
        for f in fields:
            st, en, ty = int(f.get('start')), int(f.get('end')), f.get('type')
            v = (word >> st) & ((1 << (en - st + 1)) - 1)
            if ty == 'address':
                v <<= int(f.get('shift'))
            name = v
            if ty in self.enums:
                inv = {b: a for a, b in self.enums[ty].items()}
                name = f'{inv.get(v, "?")}({v})'
            res.append((f.get('name'), st, en, ty, name))
        return res


def main():
    d, cmd, fname, sname = sys.argv[1:5]
    m = Model(f'{d}/{fname}')
    if cmd == 'pack':
        given = dict(a.split('=', 1) for a in sys.argv[5:])
        print(' '.join(f'{w:08x}' for w in m.pack(sname, given)))
    elif cmd == 'unpack':
        for r in m.unpack(sname, [num(w) for w in sys.argv[5:]]):
            print(*r)
    elif cmd == 'show':
        length, fields = m.fields(sname)
        print(sname, 'length', length)
        for f in fields:
            print(f'  {f.get("name")} [{f.get("start")}:{f.get("end")}] {f.get("type")} default={f.get("default")} shift={f.get("shift")}')
    if m.unknown_checks:
        print('# conditions taken as false:', ', '.join(sorted(m.unknown_checks)), file=sys.stderr)


if __name__ == '__main__':
    main()
