import re,struct,sys,collections
L=open('/tmp/pvr12446.txt').read().split('\n')
passes=[];cur=[]
for l in L:
    if l.startswith('D ') or l.startswith('DV ') or l.startswith('DI ') or l.startswith('DP '):
        cur.append(l)
    elif l.startswith('P '):
        n=int(re.search(r'pass=(\d+)',l).group(1)); passes.append((n,cur,l)); cur=[]
def fl(h):
    b=bytes.fromhex(h); return struct.unpack('<%df'%(len(b)//4),b)
lo,hi=int(sys.argv[1]),int(sys.argv[2])
for n,ds,p in passes:
    if lo<=n<=hi:
        print('PASS',n,re.search(r'draws=\d+ idx=\d+ ind=\d+',p).group(0))
        for l in ds:
            if l.startswith('D '):
                m=re.search(r'd=(\d+) (dir|idx) count=(\d+).*fs=(\w+) vs=(\w+) vp=(\S+)',l); print('  D',m.groups())
            elif l.startswith('DV '):
                h=l.split()[-1]; print('    V',['%.4g'%x for x in fl(h)][:16])
            elif l.startswith('DP '): print('   ',l[:150])
