#!/usr/bin/env python3
"""Request 57: G5, a one-triangle 3D job, built on request 45's g2-clear32.gfx (same target, TA and 3D records,
background clear red) by adding a draw to the TA job's VDM stream.

Sources per piece:
  draw order and PPP blocks   Orchard Mesa pvr_arch_g5p_gfx.c g5p_cmd_draw() steps 1-11 (the A8 runs the G5P path
                              with the apple_g4p feature), index list pvr_arch_g5p_vertex.c (A8: no split count)
  vertex kick (PDS)           our hardware-tested compute kernel kick (j81_kernel_library.kernel_pds without the
                              branch): DOUTW t0:t1 low -> unified r0 (control 0x80000000), DOUTU c0:1 end+cc, HALT;
                              the same shape as Orchard's A10 clear_vs_kick (pvr_arch_g9p_gfx.c)
  vertex program (USC)        A8 forms of our compute library (shift, mov_imm, iadd, U32 load + wait; all J81-tested)
                              + g5p_usc_vout (Orchard g5p_usc.c; A8 vertex programs = A9's, g5p_usc.h)
  fragment                    the background's own kick/clear program/DMA (request 45) with a green colour block
  device HALT                 16 zero bytes + HALT at +0x10 (Orchard pvr_arch_g5p.c)
Everything packed with Mesa's csbgen XML (csbpack.py).

usage: g5build.py XMLDIR g2-clear32.gfx OUTDIR"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from csbpack import Model  # noqa: E402

X, BASE, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
ppp, vdm = Model(f'{X}/ppp.xml'), Model(f'{X}/vdm.xml')

PG = 0x1000                     # programs page offset from the PDS/USC base 0x3_00000000 (VA 0x3_00001000)
VDM_VA = 0x231000
O = dict(vkick_data=0x400, vkick_code=0x420, col_data=0x440, colour=0x460, halt_data=0x480, halt_code=0x490,
         vs_usc=0x500, vtx=0xC00)
# existing request 45 offsets in the page
KICK_DATA, DMA_CODE = 0x000, 0x040
DOUTD, DOUTW, DOUTU, DATA, TEMPS, HALT = 0, 1, 2, 0, 2, 0xD3000000


def pds_dout_a8(typ, src64, space, ctrl, end=False, cc=False):
    return 0xF0000000 | (1 << 26 if end else 0) | (1 << 27 if cc else 0) | ctrl << 16 | (space << 5 | src64) << 8 | typ


# ---- A8 USC forms (j81_kernel_library.py, hardware-tested in compute)
def mov_imm(dst, imm):
    imm &= 0xFFFFFFFF
    w0 = 0x0198 | ((imm >> 9) & 1) << 13
    w2 = 0x0101 | (imm & 0x3F) << 1
    w3 = (0x0120 | ((imm >> 6) & 7) << 1 | ((imm >> 10) & 1) << 4 | ((imm >> 14) & 1) << 6 |
          ((imm >> 15) & 1) << 7 | ((imm >> 11) & 7) << 12)
    words = [w0, 0x0300 | 2 * dst, w2, w3]
    if imm >> 16:
        words[3] |= 1 | ((imm >> 24) & 1) << 15
        words.append(0x0100 | ((imm >> 16) & 0xFF) | ((imm >> 25) & 0x7F) << 9)
    return words + [0x0154, 0x0038]


def shift_imm(dst, a, n):
    return [0x119A, 0x8000 | 0x0300 | 2 * dst, 0x0101 | a << 10, 0x0120, 0x0101 | (n & 31) << 1, 0x0120, 0x14F0]


def iadd(dst, a, b):
    return [0x3199, 0x0300 | 2 * dst, 0x0100 | a << 2 | b << 10, 0xA1]


def add_imm(dst, src, imm):
    assert 0 <= imm < 0x40
    return [0x1199, 0x0300 | 2 * dst, 0x0101 | imm << 1 | src << 10, 0x0120, 0x09A1, 0x0070]


def load_u32(reg, pair):
    return [4 << 11 | 0x0510, 0x0500 | reg << 1, 0x0100 | pair << 1, 0x0020]


WAIT = [0x004D]


def vout(src_half, slot, temp, last):      # Orchard g5p_usc_vout
    b1 = 0x15 if temp else 0x11
    if last:
        raw = [0x5E, b1, src_half, 0xC1, slot, 0]
    elif slot == 0 and src_half == 0:
        raw = [0x1E, 0x14 if temp else 0x10]
    elif slot == 0:
        raw = [0x1E, b1, src_half, 0]
    else:
        raw = [0x1E, b1, src_half, 1, slot, 0]
    return bytes(raw)


def words_b(ws):
    return struct.pack(f'<{len(ws)}H', *ws)


def vs_program(temp):
    vtx_lo = PG + O['vtx']                          # VA 0x3_00001C00: (x, y) f32 pairs, 8 bytes per vertex
    code = b''.join(words_b(w) for w in (
        shift_imm(1, 0, 3),                         # r1 = vertex index (r0, from the DOUTW) * 8
        mov_imm(2, vtx_lo),                         # r2 = vertex data low
        iadd(2, 2, 1),                              # r2 += r1
        mov_imm(3, 3),                              # r3 = 3 (VA bits 32+)
        load_u32(4, 2), WAIT,                       # r4 = x
        add_imm(2, 2, 4),
        load_u32(5, 2), WAIT,                       # r5 = y
        mov_imm(6, 0),                              # z = 0
        mov_imm(7, 0x3F800000)))                    # w = 1.0
    code += vout(8, 0, temp, False) + vout(10, 1, temp, False) + vout(12, 2, temp, False) + vout(14, 3, temp, True)
    end = (len(code) + 2 + 63) // 64 * 64
    code += words_b([0xC000] * ((end - len(code)) // 2)) + words_b([0x8000])
    return code


def ppp_block(header_fields, body):
    return [ppp.pack('STATE_HEADER', header_fields)[0]] + body


def main():
    lines = open(BASE).read().splitlines()
    kv = {l.split(' ', 1)[0]: l.split(' ', 1)[1] for l in lines if ' ' in l}
    pg = bytearray.fromhex(kv['prog_hex'])
    vp = bytearray.fromhex(kv['vdm_hex'])
    assert len(pg) == 0x1000 and len(vp) == 0x1000
    rt_w, rt_h = int(kv['rt_w']), int(kv['rt_h'])
    put = lambda buf, off, *ws: struct.pack_into(f'<{len(ws)}I', buf, off, *ws)
    for k, v in O.items():
        assert not any(pg[v:v + 16]), f'programs page +{v:#x} ({k}) not free'

    # vertex kick: data {USC offset, temps 0x10 (8 registers), DOUTW control, 0}, code at data + 0x20
    put(pg, O['vkick_data'], PG + O['vs_usc'], 0x10, 0x80000000, 0)
    put(pg, O['vkick_code'], pds_dout_a8(DOUTW, 0, TEMPS, 2), pds_dout_a8(DOUTU, 0, DATA, 0, end=True, cc=True), HALT)
    # green colour for the triangle's fragments: DMA data {colour address, the clear DMA's control, 0}
    ctrl4 = struct.unpack_from('<I', pg, 0x060 + 8)[0]            # the background clear DMA's DOUTD control word
    cva = 0x300000000 + PG + O['colour']
    put(pg, O['col_data'], cva & 0xFFFFFFFF, cva >> 32, ctrl4, 0)
    struct.pack_into('<4f', pg, O['colour'], 0.0, 1.0, 0.0, 1.0)
    # device HALT: 16 zero bytes, HALT at +0x10
    put(pg, O['halt_code'], HALT)
    # vertex data: one triangle covering the whole target (NDC (-1,-1), (3,-1), (-1,3))
    struct.pack_into('<6f', pg, O['vtx'], -1.0, -1.0, 3.0, -1.0, -1.0, 3.0)

    variants = {}
    for name, temp in (('g5', False), ('g5t', True)):
        p = bytearray(pg)
        code = vs_program(temp)
        assert O['vs_usc'] + len(code) <= O['vtx']
        p[O['vs_usc']:O['vs_usc'] + len(code)] = code
        variants[name] = (p, code)

    # PPP blocks in the VDM page from +0x100, 16-byte aligned
    blocks, at = [], 0x100

    def add_block(words):
        nonlocal at
        off = at
        put(vp, off, *words)
        blocks.append((off, len(words)))
        at = (at + 4 * len(words) + 15) // 16 * 16
        return off, len(words)

    b_vary = add_block(ppp_block({'pres_varying_word0': 1, 'pres_varying_word1': 1, 'pres_varying_word2': 1}, [0, 0, 0]))
    b_frag = add_block(ppp_block({'pres_pds_state_ptr0': 1, 'pres_pds_state_ptr1': 1}, [
        ppp.pack('STATE_PDS_SHADERBASE', {'addr': PG + KICK_DATA})[0],
        ppp.pack('STATE_PDS_TEXUNICODEBASE', {'addr': PG + DMA_CODE})[0],
        ppp.pack('STATE_PDS_SIZEINFO1', {'pds_uniformsize': 1})[0],
        ppp.pack('STATE_PDS_SIZEINFO2', {'usc_sharedsize': 1})[0],
        ppp.pack('STATE_PDS_VARYINGBASE', {'addr': PG + O['halt_code']})[0]]))
    b_unif = add_block(ppp_block({'pres_pds_state_ptr3': 1}, [ppp.pack('STATE_PDS_UNIFORMDATABASE', {'addr': PG + O['col_data']})[0]]))
    b_outs = add_block(ppp_block({'pres_outselects': 1}, [ppp.pack('OUTPUT_SEL', {'vtxsize': 4, 'rhw_pres': 1})[0]]))
    ispa_f = ppp.pack('STATE_ISPA', {'objtype': 'TRIANGLE', 'passtype': 'OPAQUE', 'dwritedisable': 1, 'dfbztestenable': 1,
                                     'dcmpmode': 'ALWAYS', 'pointlinewidth': 15})[0]
    ispa_b = ppp.pack('STATE_ISPA', {'objtype': 'TRIANGLE', 'passtype': 'OPAQUE', 'dfbztestenable': 1, 'pointlinewidth': 15})[0]
    b_isp = add_block(ppp_block({'pres_ispctl': 1, 'pres_ispctl_fa': 1, 'pres_ispctl_fb': 1, 'pres_ispctl_ba': 1,
                                 'pres_ispctl_bb': 1}, [
        ppp.pack('STATE_ISPCTL', {'upass': 15, 'bpres': 1})[0], ispa_f,
        ppp.pack('STATE_ISPB', {'scmpmode': 'ALWAYS'})[0], ispa_b, 0]))
    vpw = struct.unpack('<6I', struct.pack('<6f', rt_w / 2, rt_w / 2, rt_h / 2, rt_h / 2, 0.0, 1.0))
    b_clip = add_block(ppp_block({'pres_region_clip': 1, 'pres_viewport': 1}, [
        ppp.pack('REGION_CLIP0', {'mode': 'OUTSIDE', 'left': 0, 'right': (rt_w + 31) // 32 - 1})[0],
        ppp.pack('REGION_CLIP1', {'top': 0, 'bottom': (rt_h + 31) // 32 - 1})[0], *vpw]))
    b_wcl = add_block(ppp_block({'pres_wclamp': 1, 'pres_ppp_ctrl': 1}, [
        0x1E3CE508, ppp.pack('STATE_PPP_CTRL', {'clip_mode': 'FRONT_REAR', 'drawclippededges': 1, 'wclampen': 1,
                                                'flatshade_vtx': 'VTX_VERTEX_0'})[0]]))
    b_dbsc = add_block(ppp_block({'pres_ispctl_dbsc': 1}, [ppp.pack('STATE_ISPDBSC', {'dbindex': 0, 'scindex': 0})[0]]))
    b_so = add_block(ppp_block({'pres_stream_out_size': 1, 'pres_stream_out_program': 1}, [
        ppp.pack('STATE_STREAM_OUT0', {'stream0_ta_output': 1})[0], 0x11,
        ppp.pack('STATE_STREAM_OUT2', {'pds_data_addr': PG + O['halt_data']})[0]]))
    assert at <= 0x400

    def ppp_state(block):
        off, n = block
        va = VDM_VA + off
        return [vdm.pack('PPP_STATE0', {'word_count': n, 'addrmsb': va >> 32})[0],
                vdm.pack('PPP_STATE1', {'addrlsb': va & 0xFFFFFFFF})[0]]

    old = struct.unpack_from('<3I', vp, 0)        # PPP_STATE0/1 of the terminate block, STREAM_TERMINATE
    stream = [vdm.pack('VDM_STATE0', {'vs_other_present': 1, 'cam_size': 95})[0],
              vdm.pack('VDM_STATE3', {'vs_pds_code_base_addr': PG + O['vkick_code']})[0],
              vdm.pack('VDM_STATE4', {'vs_output_size': 4})[0],
              vdm.pack('VDM_STATE5', {'vs_pds_data_size': 2, 'vs_pds_temp_size': 2, 'vs_usc_unified_size': 4})[0],
              *ppp_state(b_vary),
              vdm.pack('VDM_STATE0', {'vs_data_addr_present': 1, 'cam_size': 95})[0],
              vdm.pack('VDM_STATE2', {'vs_pds_data_base_addr': PG + O['vkick_data']})[0],
              *ppp_state(b_frag), *ppp_state(b_unif), *ppp_state(b_outs), *ppp_state(b_isp), *ppp_state(b_clip),
              *ppp_state(b_wcl), *ppp_state(b_dbsc), *ppp_state(b_so),
              vdm.pack('INDEX_LIST0', {'index_count_present': 1, 'index_instance_count_present': 1,
                                       'index_offset_present': 1, 'index_size': 'B8', 'primitive_topology': 'TRI_LIST'})[0],
              3, 0, 0,
              *old]
    assert 4 * len(stream) < 0x100
    # the terminate block stays at +0x40: move the stream past it? it fits before +0x40 only if short
    vp2 = bytearray(vp)
    # put the stream at 0, the terminate PPP block (3 words at +0x40) moves to +0x800 if overlapped
    term = struct.unpack_from('<3I', vp, 0x40)
    if 4 * len(stream) > 0x40:
        tva = VDM_VA + 0x800
        stream[-3] = vdm.pack('PPP_STATE0', {'word_count': 3, 'addrmsb': tva >> 32})[0]
        stream[-2] = vdm.pack('PPP_STATE1', {'addrlsb': tva & 0xFFFFFFFF})[0]
        vp2[0x40:0x4C] = bytes(12)
        put(vp2, 0x800, *term)
    put(vp2, 0, *stream)
    os.makedirs(OUT, exist_ok=True)
    for name, (p, code) in variants.items():
        res = []
        for l in lines:
            k = l.split(' ', 1)[0]
            if k == 'name':
                l = f'name {name}'
            elif k == 'prog_hex':
                l = f'prog_hex {p.hex()}'
            elif k == 'vdm_hex':
                l = f'vdm_hex {vp2.hex()}'
            res.append(l)
        res.insert(2, 'change one full-target triangle in the TA job (green), vertex output from ' +
                   ('temps (vout 0x15 form)' if name.endswith('t') else 'registers (vout 0x11 form)'))
        open(f'{OUT}/{name}.gfx', 'w').write('\n'.join(res) + '\n')
        n = rt_w * rt_h
        open(f'{OUT}/{name}.gfx.expect', 'w').write(
            f'# G5: a full-target triangle; its fragments write green, the background red\n'
            f'rt_words {n} all green (0.0, 1.0, 0.0, 1.0 packed as the clear packs red; anything other than 0xdead0001 is progress)\n'
            f'region_headers changed after the TA (g2rgn): the TA binned a primitive\n')
        print(name, 'vs', len(code), 'bytes')
    with open(f'{OUT}/g5-words.txt', 'w') as f:
        f.write('VDM stream (VA 0x231000):\n' + ' '.join(f'{w:08x}' for w in stream) + '\n')
        for (off, n), nm in zip(blocks, ('varying', 'fragment', 'uniform', 'outsel', 'isp', 'clip+viewport',
                                         'wclamp+ctrl', 'dbsc', 'stream out')):
            f.write(f'PPP {nm} at +{off:#x}: ' + ' '.join(f'{w:08x}' for w in struct.unpack_from(f"<{n}I", vp2, off)) + '\n')
        f.write('vertex kick data: ' + ' '.join(f'{w:08x}' for w in struct.unpack_from('<4I', pg, O['vkick_data'])) + '\n')
        f.write('vertex kick code: ' + ' '.join(f'{w:08x}' for w in struct.unpack_from('<3I', pg, O['vkick_code'])) + '\n')
        for name, (p, code) in variants.items():
            f.write(f'{name} vertex USC ({len(code)} bytes): {code.hex()}\n')
        f.write('colour DMA data: ' + ' '.join(f'{w:08x}' for w in struct.unpack_from('<4I', pg, O['col_data'])) + '\n')
        f.write('vertex data: ' + ' '.join(f'{w:08x}' for w in struct.unpack_from('<6I', pg, O['vtx'])) + '\n')


main()
