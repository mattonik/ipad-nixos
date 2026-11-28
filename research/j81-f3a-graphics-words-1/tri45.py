#!/usr/bin/env python3
"""Request 45 task 2: pack the triangle's VDM and PPP words (one non-indexed triangle in 64x64, position only, flat
colour) with csbpack.py, and decode Apple's captured A8 values for comparison. Prints a TSV.
usage: tri45.py XMLDIR > t2-triangle.tsv"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from csbpack import Model  # noqa: E402

X = sys.argv[1]
vdm, ppp = Model(f'{X}/vdm.xml'), Model(f'{X}/ppp.xml')
R = []


def add(word, m, s, f, src, status, compare=None, ref='reference'):
    w = m.pack(s, f)[0]
    note = ''
    if compare is not None:
        note = f'{ref} {compare:#010x}: ' + ('same' if compare == w else 'decodes as ' + ', '.join(
            f'{n}={v}' for n, st, en, ty, v in m.unpack(s, [compare]) if v not in (0, '0') and not str(v).startswith('NONE')))
    R.append((word, s, ' '.join(f'{k}={v}' for k, v in f.items()), f'{w:#010x}', src, status, note))


add('VDM_STATE0', vdm, 'VDM_STATE0', dict(vs_data_addr_present=1, vs_other_present=1, cam_size=95, flatshade_control=0),
    'Mesa gfx.c 2851-2856 (request 43 t5)', 'orchard-mesa; cam_size from G5P_VDM_CAM_SIZE')
add('VDM_STATE2', vdm, 'VDM_STATE2', dict(vs_pds_data_base_addr=0x1400), 'gfx.c 2891-2899', 'offset of the fetch data in our programs page')
add('VDM_STATE3', vdm, 'VDM_STATE3', dict(vs_pds_code_base_addr=0x1440), 'gfx.c 2857', 'offset of the fetch code')
add('VDM_STATE4', vdm, 'VDM_STATE4', dict(vs_output_size=4), 'gfx.c 2860', 'inferred (position only)')
add('VDM_STATE5', vdm, 'VDM_STATE5', dict(vs_pds_data_size=2, vs_pds_temp_size=2, vs_usc_unified_size=4),
    'gfx.c 2863-2878, base 0x1082 (:73)', 'orchard-mesa', compare=0x1082, ref='g5p constant')
add('INDEX_LIST0', vdm, 'INDEX_LIST0', dict(index_count_present=1, index_instance_count_present=1, index_offset_present=1,
    primitive_topology='TRI_LIST'), 'pvr_arch_g5p_vertex.c 89-121: A8 0x6e000000 | topology, then 3, 0, 0',
    'A8 capture (topology placement inferred)')
add('INDEX_LIST0 (generic Rogue)', vdm, 'INDEX_LIST0', dict(index_count_present=1, primitive_topology='TRI_LIST'),
    'cmd.c 9635-9686', 'generic; not the A8 form')
add('INDEX_LIST2', vdm, 'INDEX_LIST2', dict(index_count=3), 'cmd.c 9694-9710', 'orchard-mesa')
add('TA_STATE_HEADER (draw)', ppp, 'STATE_HEADER', dict(pres_stream_out_size=1, pres_ppp_ctrl=1, pres_varying_word2=1,
    pres_varying_word1=1, pres_varying_word0=1, pres_outselects=1, pres_wclamp=1, pres_viewport=1, pres_region_clip=1,
    pres_pds_state_ptr3=1, pres_pds_state_ptr0=1, pres_ispctl_dbsc=1, pres_ispctl_fb=1, pres_ispctl_fa=1, pres_ispctl=1),
    'cmd.c 2844-2858', 'orchard-mesa (generic)', compare=0x007F0E67, ref='Mesa generic')
add('ISPCTL', ppp, 'STATE_ISPCTL', dict(upass=15, bpres=1), 'g5p gfx.c 2667-2674 (upass 15, bpres, no scissor)', 'orchard-mesa')
add('ISPA', ppp, 'STATE_ISPA', dict(objtype='TRIANGLE', passtype='OPAQUE', dwritedisable=1, dfbztestenable=1, dcmpmode='ALWAYS',
    pointlinewidth=15), 'g5p gfx.c 2675-2682', 'orchard-mesa', compare=0x002E0F00, ref='Mesa generic (no depth test bit)')
add('ISPB', ppp, 'STATE_ISPB', dict(scmpmode='ALWAYS'), 'gfx.c 2683', 'orchard-mesa', compare=0x0E000000, ref='Mesa generic')
add('REGION_CLIP0', ppp, 'REGION_CLIP0', dict(mode='OUTSIDE', left=0, right=1), 'gfx.c 2740-2748', 'orchard-mesa', compare=0x80000001, ref='Mesa generic')
add('REGION_CLIP1', ppp, 'REGION_CLIP1', dict(top=0, bottom=1), 'gfx.c 2740-2748', 'orchard-mesa', compare=0x00000001, ref='Mesa generic')
add('OUTPUT_SEL', ppp, 'OUTPUT_SEL', dict(vtxsize=4, rhw_pres=1), 'gfx.c 2613-2637', 'orchard-mesa (vtxsize: position only)')
add('PPP_CTRL (A8)', ppp, 'STATE_PPP_CTRL', dict(clip_mode='FRONT_REAR', drawclippededges=1, wclampen=1, flatshade_vtx='VTX_VERTEX_0'),
    'gfx.c 2762-2780: Apple A8 0x6a0, A9 0x4a0', 'A8 capture', compare=0x6A0, ref='Apple A8')
add('STREAM_OUT1 (A8)', ppp, 'STATE_STREAM_OUT1', dict(pds_data_size=1, pds_temp_size=1), 'gfx.c 2797-2812: A8 0x11, A9 0x4022',
    'A8 capture', compare=0x11, ref='Apple A8')
add('PDS_SIZEINFO1', ppp, 'STATE_PDS_SIZEINFO1', dict(pds_uniformsize=1), 'gfx.c 1066-1103', 'orchard-mesa')
add('PDS_SIZEINFO2', ppp, 'STATE_PDS_SIZEINFO2', dict(usc_sharedsize=1), 'gfx.c 1066-1103 (shared size as the background)', 'inferred')
print('word\tstruct\tfields\tpacked\tsource\tstatus\tcheck')
for r in R:
    print('\t'.join(r))
for w, v in (('viewport a0, m0, a1, m1', '0x42000000 x4 (32.0)'), ('viewport a2, m2', '0x00000000, 0x3f800000'),
             ('WCLAMP (A8/A9 record value)', '0x1e3ce508 (Mesa generic 1e-13 = 0x29e12e13)'), ('VARYING0..2', '0, 0, 0'),
             ('STREAM_OUT0, STREAM_OUT2', 'stream0_ta_output; HALT data address (not packed: fields in ppp.xml STATE_STREAM_OUT0/2)'),
             ('PDS SHADERBASE / TEXUNICODEBASE / UNIFORMDATABASE / VARYINGBASE', 'the clear kick data, the clear DMA code, the colour data (second colour), a HALT program'),
             ('fetch PDS (A8 capture)', 'e0180002 fc00000a d3000000 (DDMAD, DOUTU, HALT): no DDMAD in our tested forms'),
             ('vertex USC', 'reads r4..r7, outputs 0-3 with Mesa g5p_usc_vout (1e10 / 1e11 SH 00 / 1e11 SH 01 k 00 / last 5e11 SH c1 k 00): words not produced, the encoder file is not in this context'),
             ('fragment USC', 'the clear program (72 bytes) with the triangle colour in common dwords 0..3 (inferred)'),
             ('vertex data', '3 x 16 bytes f32 (x, y, z, w): (-0.5,-0.5,0,1) (0.5,-0.5,0,1) (0,0.5,0,1)')):
    print(f'{w}\t-\t-\t{v}\t-\t-\t-')
