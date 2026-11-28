#!/usr/bin/env python3
"""Request 45: the words for J81's first graphics jobs (G1 empty TA, G2 clear 32x32, G3 clear 64x64).

Packs every register and control word through csbpack.py (Mesa's csbgen XML as data), builds the PDS programs with
our hardware-tested A8 DOUT encoder (pds_dout_a8 from j81_kernel_library.py, compute runs 99-125), places the USC
programs (Mesa's A8 forms, request 43 t4), and writes text payloads with expected readbacks.

usage: gfx45.py XMLDIR OUTDIR     (prints the packed-word table; writes OUTDIR/*.gfx and *.gfx.expect)
"""
import os
import struct
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from csbpack import Model  # noqa: E402

X, OUT = sys.argv[1], sys.argv[2]
cr, pds, pbe, ppp, vdm = (Model(f'{X}/{n}.xml') for n in ('cr', 'pds', 'pbestate', 'ppp', 'vdm'))
ROWS = []


def row(word, struct_, fields, value, source, status):
    ROWS.append((word, struct_, fields, value, source, status))


def pk(m, s, **f):
    return m.pack(s, {k: (v if isinstance(v, str) else v) for k, v in f.items()})


def q(words):  # 2 dwords -> u64
    return words[0] | words[1] << 32


# ---------------------------------------------------------------- our tested A8 PDS DOUT encoder (library)
def pds_dout_a8(typ, src64, space, ctrl, end=False, cc=False):
    return 0xF0000000 | (1 << 26 if end else 0) | (1 << 27 if cc else 0) | ctrl << 16 | (space << 5 | src64) << 8 | typ


DOUTD, DOUTU, DATA, HALT = 0, 2, 0, 0xD3000000

# ---------------------------------------------------------------- the programs page (pipeline heap, PDS base 0x3_00000000)
HEAP = 0x3_00000000
PG = 0x1000                       # page offset in the heap: GPU VA 0x3_00001000 (t3)
O = dict(kick_data=0x000, kick_code=0x020, dma_code=0x040, clr_data=0x060, colour=0x080, eot_data=0x0C0, eot_code=0x0E0,
         eot_block=0x100, ta_data=0x140, ta_code=0x160, usc_clear=0x200, usc_eot=0x280, usc_ta=0x300)
USC_CLEAR = bytes.fromhex('8a0103010101a0010d01404104 01b000'.replace(' ', '')
                          + '8a0102010101a001090140410401b000' + '8a0101010101a001050140410401b000'
                          + '8a0100010101a001010140410401b000' + '1c2100090082' + '0080')
USC_EOT = bytes.fromhex('1e010070' + '00013c010000' + '00c0' * 27 + '0080')
USC_TA = bytes.fromhex('000140010000' + '00c0' * 29 + '5e0100a0')
assert len(USC_CLEAR) == 72 and len(USC_EOT) == 66 and USC_EOT[64:66] == b'\x00\x80' and len(USC_TA) == 68


def doutu_src0(off, temps=2):
    """DOUTU_SRC0 (pds.xml): exe_off = USC offset from the PDS heap base; temps 2 per 8 registers (our compute
    kernels' 0x10 per 8 registers in the high dword = temps field 2)."""
    return pds.pack('DOUTU_SRC0', {'exe_off': off, 'temps': temps})


def page(rt_va, rgba, w, h):
    pg = bytearray(0x1000)
    put = lambda off, *ws: struct.pack_into(f'<{len(ws)}I', pg, off, *ws)
    # clear kick: data {DOUTU src0}, code at data + 0x20 (PDS_BGRND0 shader_addr; "code = base + 2 x 128 bit")
    put(O['kick_data'], *doutu_src0(PG + O['usc_clear']), 0, 0)
    put(O['kick_code'], pds_dout_a8(DOUTU, 0, DATA, 0, end=True), HALT)
    # clear DMA (texunicode program): DOUTD src0 = dw0..1 (colour address), src1 = dw2 (control), end
    put(O['dma_code'], pds_dout_a8(DOUTD, 0, DATA, 2, end=True), HALT)
    ctrl4 = pds.pack('DOUT_FIELDS_DOUTD_SRC1', {'last': 1, 'dest': 'COMMON_STORE', 'a0': 0, 'bsize': 4})[0]
    cva = HEAP + PG + O['colour']
    put(O['clr_data'], cva & 0xFFFFFFFF, cva >> 32, ctrl4, 0)
    put(O['colour'], *struct.unpack('<4I', struct.pack('<4f', *rgba)))
    # end of tile: data {block address, control, 0, DOUTU src0, 0, 0}; code DOUTD (no end), DOUTU end, HALT
    bva = HEAP + PG + O['eot_block']
    put(O['eot_data'], bva & 0xFFFFFFFF, bva >> 32, ctrl4, 0, *doutu_src0(PG + O['usc_eot']), 0, 0)
    put(O['eot_code'], pds_dout_a8(DOUTD, 0, DATA, 2), pds_dout_a8(DOUTU, 2, DATA, 0, end=True), HALT)
    put(O['eot_block'], rt_va & 0xFFFFFFFF, rt_va >> 32, 0 << 16 | 2, 0)   # A8 form: packmode U8U8U8U8 << 16 | UNORM (2)
    # TA kick (the TA record's program slot): DOUTU of the TA end-of-stream program, as the clear kick
    put(O['ta_data'], *doutu_src0(PG + O['usc_ta']), 0, 0)
    put(O['ta_code'], pds_dout_a8(DOUTU, 0, DATA, 0, end=True), HALT)
    pg[O['usc_clear']:O['usc_clear'] + 72] = USC_CLEAR
    pg[O['usc_eot']:O['usc_eot'] + 66] = USC_EOT
    pg[O['usc_ta']:O['usc_ta'] + 68] = USC_TA
    return bytes(pg), ctrl4


# ---------------------------------------------------------------- words
def words(w, h, twiddled, rt_va):
    tx, ty = (w + 31) // 32, (h + 31) // 32
    mx, my = -(-(-(-tx // 4)) // 4) * 4, -(-(-(-ty // 4)) // 4) * 4
    mx = ((tx + 3) // 4 + 3) // 4 * 4
    my = ((ty + 3) // 4 + 3) // 4 * 4
    W = {}
    W['BGRND0'] = q(cr.pack('PDS_BGRND0_BASE', {'shader_addr': PG + O['kick_data'], 'texunicode_addr': PG + O['dma_code']}))
    W['BGRND1'] = q(cr.pack('PDS_BGRND1_BASE', {}))
    W['BGRND2'] = q(cr.pack('PDS_BGRND2_BASE', {'uniformdata_addr': PG + O['clr_data']}))
    W['BGRND3'] = q(cr.pack('PDS_BGRND3_SIZEINFO', {'pds_uniformsize': 1, 'usc_sharedsize': 1}))
    W['EVENT_PIXEL_PDS_DATA'] = cr.pack('EVENT_PIXEL_PDS_DATA', {'addr': PG + O['eot_data']})[0]
    W['EVENT_PIXEL_PDS_CODE'] = cr.pack('EVENT_PIXEL_PDS_CODE', {'addr': PG + O['eot_code']})[0]
    W['EVENT_PIXEL_PDS_INFO'] = cr.pack('EVENT_PIXEL_PDS_INFO', {'const_size': 2, 'usc_sr_size': 1, 'temp_stride': 0})[0]
    size = {32: 'SIZE_32_PIXEL', 64: '64_PIXEL'}
    lg = {32: 5, 64: 6}[w]
    if twiddled:
        w0 = pbe.pack('REG_WORD0', {'tilerelative': 1, 'memlayout': 'TWIDDLE_2D', 'swiz_chan0': 0, 'swiz_chan1': 1,
                                    'swiz_chan2': 2, 'swiz_chan3': 3})
        w1 = pbe.pack('REG_WORD1', {'size_x': lg, 'size_y': lg, 'maxclip_x': w - 1, 'maxclip_y': h - 1})
    else:
        w0 = pbe.pack('REG_WORD0', {'tilerelative': 1, 'memlayout': 'LINEAR', 'linestride': (w - 1) // 2, 'swiz_chan0': 0,
                                    'swiz_chan1': 1, 'swiz_chan2': 2, 'swiz_chan3': 3})
        w1 = pbe.pack('REG_WORD1', {'maxclip_x': w - 1, 'maxclip_y': h - 1})
    W['PBE_REG_WORD0'], W['PBE_REG_WORD1'] = q(w0), q(w1)
    W['PBE_EMPTY0'] = q(pbe.pack('REG_WORD0', {'minclip_x': 1}))
    W['PBE_EMPTY1'] = q(pbe.pack('REG_WORD1', {'minclip_y': 1}))
    W['ISP_CTL_A9'] = cr.pack('ISP_CTL', {'upass_start': 15, 'sample_pos': 1, 'process_empty_tiles': 1})[0] | 1 << 21
    W['ISP_CTL_A8'] = cr.pack('ISP_CTL', {'upass_start': 15, 'sample_pos': 1, 'process_empty_tiles': 1, 'pipe_enable': 7})[0]
    W['ISP_BGOBJDEPTH'] = cr.pack('ISP_BGOBJDEPTH', {'value': 0x3F800000})[0]
    W['ISP_BGOBJVALS'] = cr.pack('ISP_BGOBJVALS', {'enablebgtag': 1, 'mask': 1})[0]
    W['ISP_MTILE_SIZE'] = cr.pack('ISP_MTILE_SIZE', {'x': mx, 'y': my})[0]
    W['ISP_RGN'] = cr.pack('ISP_RGN', {'size': mx * my * 5 // 4})[0]
    W['PPP_SCREEN'] = cr.pack('PPP_SCREEN', {'pixxmax': w - 1, 'pixymax': h - 1})[0]
    W['TE_SCREEN'] = cr.pack('TE_SCREEN', {'xmax': tx - 1, 'ymax': ty - 1})[0]
    W['TE_MTILE1'] = cr.pack('TE_MTILE1', {'x1': mx, 'x2': 2 * mx, 'x3': 3 * mx})[0]
    W['TE_MTILE2'] = cr.pack('TE_MTILE2', {'y1': my, 'y2': 2 * my, 'y3': 3 * my})[0]
    W['MTILE_STRIDE'] = mx * my
    W['TE_PSG_A9'] = cr.pack('TE_PSG', {'completeonterminate': 1})[0]
    W['TE_PSG_A8'] = cr.pack('TE_PSG', {'completeonterminate': 1, 'forcenewstate': 1})[0]
    W['TA_STATE_HEADER'] = ppp.pack('STATE_HEADER', {'pres_terminate': 1})[0]
    W['TA_STATE_TERMINATE0'] = ppp.pack('STATE_TERMINATE0', {'clip_right': tx - 1, 'clip_bottom': ty - 1})[0]
    W['TA_STATE_TERMINATE1'] = ppp.pack('STATE_TERMINATE1', {})[0]
    W['VDM_STREAM_TERMINATE'] = vdm.pack('STREAM_TERMINATE', {})[0]
    W['OUTPUT_PARTITION'] = 0 | (0x4000 // (2 << 10) - 1) << 7 | 0x43
    W['eot_block_format'] = 2
    return W, (tx, ty, mx, my)


def main():
    import os
    os.makedirs(OUT, exist_ok=True)
    VDM_VA, PPP_OFF = 0x231000, 0x40
    for name, w, h, tw in (('g2-clear32', 32, 32, True), ('g3-clear64', 64, 64, False), ('g1-empty-ta', 64, 64, False)):
        rt_va = 0x240000
        W, (tx, ty, mx, my) = words(w, h, tw, rt_va)
        pg, ctrl4 = page(rt_va, (1.0, 0.0, 0.0, 1.0), w, h)
        ppp_va = VDM_VA + PPP_OFF
        st0 = vdm.pack('PPP_STATE0', {'word_count': 3, 'addrmsb': ppp_va >> 32})[0]
        st1 = vdm.pack('PPP_STATE1', {'addrlsb': ppp_va & 0xFFFFFFFF})[0]
        vpage = bytearray(0x1000)
        struct.pack_into('<3I', vpage, 0, st0, st1, W['VDM_STREAM_TERMINATE'])
        struct.pack_into('<3I', vpage, PPP_OFF, W['TA_STATE_HEADER'], W['TA_STATE_TERMINATE0'], W['TA_STATE_TERMINATE1'])
        ta32 = [0x88, 2, W['PPP_SCREEN'], W['TE_SCREEN'], W['TE_MTILE1'], W['TE_MTILE2'], W['MTILE_STRIDE'], W['TE_PSG_A9']]
        td32 = [W['ISP_MTILE_SIZE'], W['ISP_BGOBJDEPTH'], W['ISP_BGOBJVALS'], 0, 0x1F, W['EVENT_PIXEL_PDS_CODE'],
                W['EVENT_PIXEL_PDS_DATA'], W['EVENT_PIXEL_PDS_INFO'], W['ISP_CTL_A9'], 0x408, 8]
        td64 = [0x88, 0, 0, 0, 0, 0, 0, 0, 0, 0, W['ISP_RGN'], W['BGRND0'], W['BGRND1'], W['BGRND2'], W['BGRND3'], 0]
        td64 += [0] * 8 + [W['OUTPUT_PARTITION']] * 8
        for k in range(8):
            td64 += [W['PBE_REG_WORD0'], W['PBE_REG_WORD1']] if k == 0 else [W['PBE_EMPTY0'], W['PBE_EMPTY1']]
        td64 += [0]
        assert len(td64) * 8 == 0x188 and len(td32) == 11
        clear = 0xFF0000FF
        n = w * h
        with open(f'{OUT}/{name}.gfx', 'w') as f:
            f.write(f'kind gfx1\nname {name}\nrt_va {rt_va:#x}\nrt_w {w}\nrt_h {h}\nrt_layout {"twiddled" if tw else "linear"}\n')
            f.write(f'rt_init 0xdead0001\nclear_rgba_f32 1.0 0.0 0.0 1.0\nprog_va {HEAP + PG:#x}\nprog_hex {pg.hex()}\n')
            f.write(f'vdm_va {VDM_VA:#x}\nvdm_hex {bytes(vpage).hex()}\n')
            px, py = mx * 4, my * 4
            tpc = 1 << (max(px, py) - 1).bit_length()
            f.write(f'tiles {tx} {ty}\nmacrotiles {mx} {my}\nrgn_header_bytes {px * py * 5}\ntpc_bytes {tpc * tpc * 8}\n')
            f.write('ta_block32_at_W+0x3a4 ' + ' '.join(f'{v:08x}' for v in ta32) + '\n')
            f.write('ta_block64_at_W+0x20 wclamp 1e3ce508_1e3ce508, rgn, tpc, 0, 00000088, 0, 0, ctx 0 x6, ta_kick ' +
                    f'{PG + O["ta_data"]:#x}, 0, vdm {VDM_VA:#x}, per-cluster 0 x8\n')
            f.write('td_block32_at_W+0x3a0 ' + ' '.join(f'{v:08x}' for v in td32) + '\n')
            f.write('td_block64_at_W+0x58 ' + ' '.join(f'{v:016x}' for v in td64) + '\n')
            f.write(f'run {"TA only" if name.startswith("g1") else "TA then 3D"}\n')
        with open(f'{OUT}/{name}.gfx.expect', 'w') as f:
            if name.startswith('g1'):
                f.write('# G1: no 3D job: the target keeps its sentinel; check the TA stamp, the region headers and the TPC\n')
                f.write(f'rt_words {n} all 0xdead0001\n')
            else:
                f.write(f'rt_words {n} all {clear:#010x}\n')
        if name == 'g3-clear64':
            for k, v in W.items():
                print(f'{k:22s} {v:#x}')
            print('PPP_STATE0', hex(st0), 'PPP_STATE1', hex(st1), 'DOUTD ctrl', hex(ctrl4))
            print('PDS kick', ' '.join(f'{x:08x}' for x in struct.unpack_from('<6I', pg, 0)))
            print('PDS clear dma', ' '.join(f'{x:08x}' for x in struct.unpack_from('<2I', pg, O['dma_code'])))
            print('PDS clear data', ' '.join(f'{x:08x}' for x in struct.unpack_from('<8I', pg, O['clr_data'])))
            print('PDS eot data', ' '.join(f'{x:08x}' for x in struct.unpack_from('<8I', pg, O['eot_data'])))
            print('PDS eot code', ' '.join(f'{x:08x}' for x in struct.unpack_from('<3I', pg, O['eot_code'])))
            print('eot block', ' '.join(f'{x:08x}' for x in struct.unpack_from('<4I', pg, O['eot_block'])))


main()
