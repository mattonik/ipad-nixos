import os, struct, sys, importlib.util
# Set J81_KLIB to research/j81-f3a-job-end-fence-1/j81_kernel_library.py and J81_MAILBOX to the builder-mailbox directory.
spec = importlib.util.spec_from_file_location('kl', os.environ.get('J81_KLIB', 'research/j81-f3a-job-end-fence-1/j81_kernel_library.py'))
kl = importlib.util.module_from_spec(spec); sys.argv=['x']
try: spec.loader.exec_module(kl)
except SystemExit: pass
MB=os.environ.get('J81_MAILBOX', '.')
G=MB+'/to-builder/2026-12-03-j81-research-shaded-triangle-1/context/g5i.gfx'
E2=MB+'/from-builder/2026-12-03-j81-shaded-triangle-1-result/t5-edit-lists.tsv'
ET=MB+'/from-builder/2026-12-04-j81-texture-1-result/t5-texture-edit-lists.tsv'
UBO_LO = 0x00204000   # UBO at GPU VA 0x1_00204000
def b(w): return b''.join(struct.pack('<H', x) for x in w)
def vout(slot, reg, last=False):
    if slot == 0 and not last: return bytes([0x1e,0x15,2*reg,0x00])
    return bytes([0x5e if last else 0x1e, 0x15, 2*reg, 0xc1 if last else 0x01, slot, 0x00])
W=b(kl.WAIT)
def LD(reg): return [('load r%d <- [r2:r3]'%reg, b(kl.mem(False,kl.U32,reg,2))), ('wait', W)]
def ADD4(): return [('r2 += 4', b(kl.add_imm(2,2,4)))]
FMUL, FADD = 0x48, 0x44
def prog_a2():
    L=[('r2 = r0 << 4 (vertex i * 16 bytes)', b(kl.shift_imm(2,0,4))),
       ('r1 = 0x00204000 (UBO VA low)', b(kl.mov_imm(1,UBO_LO))),
       ('r2 += r1', b(kl.alu2(kl.IADD,2,2,1))),
       ('r3 = 1 (UBO VA high)', b(kl.mov_imm(3,1)))]
    L+=LD(4)+ADD4()+LD(5)+ADD4()+LD(1)+ADD4()+LD(0)
    L+=[('r6 = 0.5 (z, and B)', b(kl.mov_imm(6,0x3f000000))), ('r7 = 1.0 (w, and A)', b(kl.mov_imm(7,0x3f800000)))]
    L+=[('vout0 x = r4', vout(0,4)), ('vout1 y = r5', vout(1,5)), ('vout2 z = r6', vout(2,6)), ('vout3 w = r7', vout(3,7)),
        ('vout4 R|u = r1', vout(4,1)), ('vout5 G|v = r0', vout(5,0)), ('vout6 B = r6', vout(6,6)), ('vout7 A = r7 (last)', vout(7,7,True))]
    return L
def prog_a3g():
    L=[('r2 = r0 << 4', b(kl.shift_imm(2,0,4))), ('r1 = 0x00204000', b(kl.mov_imm(1,UBO_LO))),
       ('r2 += r1', b(kl.alu2(kl.IADD,2,2,1))), ('r3 = 1', b(kl.mov_imm(3,1)))]
    L+=LD(4)+ADD4()+LD(5)+ADD4()+LD(8)+ADD4()+LD(9)
    L+=[('r2 = 0x00204040 (per-frame block)', b(kl.mov_imm(2,UBO_LO+0x40)))]
    L+=LD(10)+ADD4()+LD(11)+ADD4()+LD(12)+ADD4()+ADD4()+LD(13)+ADD4()+LD(14)
    L+=[('r6 = c*x0 (fmul)', b(kl.alu2(FMUL,6,10,4))), ('r7 = (-s)*y0 (fmul)', b(kl.alu2(FMUL,7,12,5))),
        ('r1 = r6 + r7 (fadd)', b(kl.alu2(FADD,1,6,7))), ('r1 += tx (fadd)', b(kl.alu2(FADD,1,1,13))),
        ('r6 = s*x0 (fmul)', b(kl.alu2(FMUL,6,11,4))), ('r7 = c*y0 (fmul)', b(kl.alu2(FMUL,7,10,5))),
        ('r0 = r6 + r7 (fadd)', b(kl.alu2(FADD,0,6,7))), ('r0 += ty (fadd)', b(kl.alu2(FADD,0,0,14))),
        ('r6 = 0.5', b(kl.mov_imm(6,0x3f000000))), ('r7 = 1.0', b(kl.mov_imm(7,0x3f800000)))]
    L+=[('vout0 x = r1', vout(0,1)), ('vout1 y = r0', vout(1,0)), ('vout2 z = r6', vout(2,6)), ('vout3 w = r7', vout(3,7)),
        ('vout4 R|u = r8', vout(4,8)), ('vout5 G|v = r9', vout(5,9)), ('vout6 B = r6', vout(6,6)), ('vout7 A = r7 (last)', vout(7,7,True))]
    return L
def assemble(L, at=0x500):
    code=b''.join(x for _,x in L)
    end = (at + len(code) + 2 + 63) // 64 * 64
    pad = end - at - len(code)
    code += bytes([0x00,0xc0]) * (pad//2) + bytes([0x00,0x80])
    return code
kv={}
for l in open(G).read().splitlines():
    if ' ' in l: k,v=l.split(' ',1); kv[k]=v
base_prog=bytearray(bytes.fromhex(kv['prog_hex'])); base_vdm=bytearray(bytes.fromhex(kv['vdm_hex']))
struct.pack_into('<Q', base_prog, 0x100, 0x1003a0000)   # generator: OUT_VA
struct.pack_into('<I', base_prog, 0x528, 0x01200103)    # generator --tri
for o,v in ((0x10,0x400),(0x20,0x600),(0x28,0x200),(0x30,0x200),(0x38,0x600),(0x40,0x900),(0x48,0x300),(0x50,0x200),(0x58,0x400),(0x70,0x300)):
    struct.pack_into('<I', base_vdm, o, v|1)
def rows(tsv, var):
    out=[]
    for l in open(tsv).read().splitlines()[1:]:
        f=l.split('\t')
        if f[0]==var: out.append(f)
    return out
def make(name, tsv, var, L, proven_v, purpose_v, extra=(), at=0x500):
    prog=bytearray(base_prog); vdm=bytearray(base_vdm)
    R=[]
    for f in rows(tsv,var):
        pg,off=f[1],int(f[2],16)
        if pg=='prog' and 0x500<=off<0x680: continue   # replaced below
        R.append([name,pg,f[2],f[3],f[4],'yes (variant 2 rendered, stage C6)' if var=='2' else 'yes (T3 rendered, stage C7)', 'as %s: '%var+(f[6][len('as variant 2: '):] if f[6].startswith('as variant 2: ') else f[6])])
        buf=vdm if pg=='vdm' else prog
        assert struct.unpack_from('<I',buf,off)[0]==int(f[3],16)
        struct.pack_into('<I',buf,off,int(f[4],16))
    # base of the vertex region after the variant (for checking): the variant's vertex rows
    vbase=bytearray(prog)
    for f in rows(tsv,var):
        if f[1]=='prog' and 0x500<=int(f[2],16)<0x680: struct.pack_into('<I',vbase,int(f[2],16),int(f[4],16))
    code=assemble(L, at)
    new=bytearray(prog); new[at:at+len(code)]=code
    if at==0x500: new[0x500+len(code):0x644]=bytes(0x644-0x500-len(code))
    lo=at; hi=max(at+len(code), 0x644 if at==0x500 else 0)
    for o in range(lo, (hi+3)//4*4, 4):
        old=struct.unpack_from('<I',prog,o)[0]; nv=struct.unpack_from('<I',new,o)[0]
        if old!=nv:
            R.append([name,'prog','0x%03x'%o,'%08x'%old,'%08x'%nv,proven_v,purpose_v])
    for e in extra: R.append(e)
    return R, code, L
hdr=['variant','page','offset','old','new','proven?','purpose']
allrows=[]
pv='forms yes (compute: shift, mov_imm, iadd, add_imm, U32 load, wait; vertex: vout slots 0-7, store sibling of the load); a load in a vertex task ran without fault in g5m (values unchecked)'
pu='vertex USC: position (x, y) and varying 4/5 (R,G or u,v) of vertex i loaded from the UBO at 0x1_00204000 + 16 i; z 0.5, w 1, B 0.5, A 1; END at +0x600'
for name,tsv,var in (('A2',E2,'2'),('A2T',ET,'T3')):
    R,code,L=make(name,tsv,var,prog_a2(),pv,pu)
    allrows+=R
    open(name+'.listing','w').write('\n'.join('+0x%03x  %-40s %s'%(0x500+sum(len(x) for _,x in L[:i]), n, x.hex(' ')) for i,(n,x) in enumerate(L)))
pv3='no: fmul 0x48 / fadd 0x44 are Mesa g5p_usc_binary opcodes in the proven iadd/imul encoder (one byte differs); r8-r14 need vs_usc_unified_size >= 4 units of 16 B (now 4, unit per vdm.xml; A8X unit unverified)'
pu3='vertex USC: rotate+translate on the GPU: x = c x0 + (-s) y0 + tx, y = s x0 + c y0 + ty from UBO +0x40 {c, s, -s, 0, tx, ty}; model {x0, y0, u, v} at +16 i'
R,code,L=make('A3g',E2,'2',prog_a3g(),pv3,pu3,at=0x800)
R.insert(0,['A3g','prog','0x400','00001500','00001800','form yes (vertex PDS DOUTU data); exe_off new','vertex PDS data: DOUTU exe_off 0x1800 (the A3g vertex USC at +0x800; variant 2 code at +0x500 stays, unused)'])
allrows+=R
open('A3g.listing','w').write('\n'.join('+0x%03x  %-40s %s'%(0x800+sum(len(x) for _,x in L[:i]), n, x.hex(' ')) for i,(n,x) in enumerate(L)))
# A2a: viewport x offset (static frame-1 test; runtime = runner writes +0x17c per frame)
for f in rows(E2,'2'):
    allrows.append(['A2a',f[1],f[2],f[3],f[4],'yes (variant 2 rendered, stage C6)','as 2: '+f[6]])
allrows.append(['A2a','vdm','0x17c','41800000','41880000','value change proven (j81_gfx_resize --cover/--full move this word; rendered)','PPP viewport x offset 16.0 -> 17.0: the triangle 1 px right (frame 1); in the loop the runner writes f32(16 + N k) here before frame k'])
# A1c: flat g5i colour pulse; cache-mode variant
allrows.append(['A1c-bypass','prog','0x448','90000004','94000004','no (cmode field per pds.xml DOUTD_SRC1 bits 26-27 = BYPASS L0/L1; DOUTD form yes)','triangle colour DMA (UNIFORMDATABASE data +0x440) with MCU cache mode BYPASS; the CPU rewrites +0x460..+0x46c per frame'])
open("t6-animation-edits.tsv",'w').write('\n'.join('\t'.join(r) for r in [hdr]+allrows)+'\n')
for n in ('A2','A2T','A3g'):
    c=sum(1 for r in allrows if r[0]==n); print(n, c, 'rows')
