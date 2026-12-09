import pefile,struct,re,capstone
class PE:
    def __init__(s,path):
        s.d=bytearray(open(path,'rb').read()); s.p=pefile.PE(data=bytes(s.d),fast_load=True)
        s.ib=s.p.OPTIONAL_HEADER.ImageBase
        s.secs=[(x.Name.rstrip(b'\0').decode(),s.ib+x.VirtualAddress,max(x.Misc_VirtualSize,x.SizeOfRawData),x.PointerToRawData,x.SizeOfRawData) for x in s.p.sections]
        s.md=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_32); s.md.detail=False
    def va2o(s,va):
        for n,v,vs,r,rs in s.secs:
            if v<=va<v+rs: return va-v+r
    def o2va(s,o):
        for n,v,vs,r,rs in s.secs:
            if r<=o<r+rs: return o-r+v
    def find(s,b): return [s.o2va(m.start()) for m in re.finditer(re.escape(b),s.d)]
    def xrefs(s,va):
        b=struct.pack('<I',va); t=s.secs[0]
        return [s.o2va(m.start()) for m in re.finditer(re.escape(b),s.d[t[3]:t[3]+t[4]])] and [s.o2va(t[3]+m.start()) for m in re.finditer(re.escape(b),s.d[t[3]:t[3]+t[4]])]
    def dis(s,va,n=40,size=None):
        o=s.va2o(va); code=bytes(s.d[o:o+(size or n*8)])
        out=[]
        for i in s.md.disasm(code,va):
            out.append('%08x  %-22s %s %s'%(i.address,i.bytes.hex(),i.mnemonic,i.op_str))
            if not size and len(out)>=n: break
        return '\n'.join(out)
    def cstr(s,va):
        o=s.va2o(va); return bytes(s.d[o:s.d.index(b'\0',o)])
    def calls_to(s,target):
        t=s.secs[0]; base=t[3]; res=[]
        code=s.d[base:base+t[4]]
        for m in re.finditer(b'\xe8',code):
            o=m.start()
            if o+5>len(code): break
            rel=struct.unpack_from('<i',code,o+1)[0]
            va=s.o2va(base+o)
            if va+5+rel==target: res.append(va)
        return res
