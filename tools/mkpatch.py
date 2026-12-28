"""Build the distributable patch (San12WPK_EN.patch) for San12WPK_EN_Patcher.
It holds only "copy these bytes from the player's own files" instructions plus our own new data; no Koei file is shipped.
  magic b'RTK12PA1', then raw deflate of:
    str version; 32B sha256 of San12WPK.exe; varint nfiles, each: str target; str source; 32B source sha; varint size; 32B target sha; OPS
    varint npics, each: varint source size; 32B source sha (as stored in resfiles_*.bin); varint kind (0 plain, 1 LZP2: OPS work on the
    decompressed data); varint size; 32B sha of the result (decompressed); OPS
    OPS: varint nops; 0 off len = copy from source, 1 len bytes = new data.     str = varint length + UTF-8
  Source "San12WPK.exe" means its copy without SteamStub (tools/unsteamstub.py).
usage: mkpatch.py EXE OUT.patch VERSION          (run from the project folder; needs /tmp/srcs.pkl from srcs.py for the pictures)
"""
import sys,os,struct,hashlib,zlib,ctypes,pickle
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import lzp
C=ctypes.CDLL(os.path.join(os.path.dirname(os.path.abspath(__file__)),'pdiff.so')); C.pdiff.restype=C.lzpdec.restype=ctypes.c_long
G='/mnt/user-data/uploads/San12WPK/'
def var(n):
    o=bytearray()
    while True:
        b=n&0x7f; n>>=7; o.append(b|(0x80 if n else 0))
        if not n: return bytes(o)
def st(s): b=s.encode(); return var(len(b))+b
sha=lambda b: hashlib.sha256(b).digest()
def dec(d):
    N,c=struct.unpack_from('<II',d,8); o=ctypes.create_string_buffer(N+0x4010); assert C.lzpdec(d[16:16+c],ctypes.c_long(c),o,ctypes.c_long(N))==N; return o.raw[:N]
def ops(s,t,stride=4):
    o=ctypes.create_string_buffer(len(t)*2+100); n=ctypes.c_long(); l=C.pdiff(s,ctypes.c_long(len(s)),t,ctypes.c_long(len(t)),o,ctypes.byref(n),stride)
    b=o.raw[:l]; assert apply(s,var(n.value)+b)==t; return var(n.value)+b
def apply(s,b):
    p=0; out=[]
    def v():
        nonlocal p; n=k=0
        while True:
            c=b[p]; p+=1; n|=(c&0x7f)<<k; k+=7
            if c<0x80: return n
    for _ in range(v()):
        if v()==0: a=v(); l=v(); out.append(s[a:a+l])
        else: l=v(); out.append(b[p:p+l]); p+=l
    return b''.join(out)
def main(exe,out,ver):
    raw=open(G+'San12WPK.exe','rb').read(); body=[st(ver),sha(raw)]
    F=[('San12WPK_EN.exe','San12WPK.exe',open('work/San12WPK_unpacked.exe','rb').read(),open(exe,'rb').read())]
    for k in range(6):
        n=f'S12MSG0{k}.s12'; s=open(G+'PK/Msg/'+n,'rb').read(); q='out/PK/Msg/'+n
        F.append(('PK\\EN\\'+n,'PK\\Msg\\'+n,s,open(q,'rb').read() if os.path.exists(q) else s))
    for n in sorted(os.listdir(G+'PK/Scenario')):
        F.append(('PK\\EN\\'+n,'PK\\Scenario\\'+n,open(G+'PK/Scenario/'+n,'rb').read(),open('out/PK/Scenario/'+n,'rb').read()))
    F.append(('RTK12_EN.dll','San12WPK.exe',F[0][2],open('src/RTK12_EN.dll','rb').read()))      # our own add-on (src/)
    body.append(var(len(F)))
    for t,s,a,b in F:
        o=ops(a,b,1 if len(a)<2e6 else 4); body+=[st(t),st(s),sha(a),var(len(b)),sha(b),o]; print('%-28s %9d %9d'%(t,len(b),len(o)))
    need,have,loc=pickle.load(open('/tmp/srcs.pkl','rb')); body.append(var(len(need))); tot=0
    for (n,h),f in need.items():
        a=have[n,h]; b=open(loc[f],'rb').read(); k=int(a[:4]==b'LZP2'); r=sha(a)
        if k: a=dec(a)
        if b[:4]==b'LZP2': b=dec(b)
        o=ops(a,b); body+=[var(n),r,var(k),var(len(b)),sha(b),o]; tot+=len(o); print('%-28s %9d %9d'%(f,len(b),len(o)))
    c=zlib.compressobj(9,zlib.DEFLATED,-15); d=b'RTK12PA1'+c.compress(b''.join(body))+c.flush(); open(out,'wb').write(d); print(len(need),'pictures',tot,'patch',len(d))
if __name__=='__main__': main(*sys.argv[1:4])
