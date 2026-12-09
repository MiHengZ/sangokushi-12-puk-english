"""Remove SteamStub variant 3.1 (x86) from an EXE, writing a plain copy.
Usage: unsteamstub.py in.exe out.exe"""
import struct,sys
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
def secs(d):
    pe=struct.unpack_from('<I',d,0x3c)[0]; ns=struct.unpack_from('<H',d,pe+6)[0]
    opt=pe+24; sz=struct.unpack_from('<H',d,pe+20)[0]; s=opt+sz; out=[]
    for i in range(ns):
        n=d[s:s+8].rstrip(b'\0').decode(); vs,va,rs,ra=struct.unpack_from('<IIII',d,s+8); out.append([n,va,vs,ra,rs,s]); s+=40
    return pe,opt,out
def rva2off(sx,rva):
    for n,va,vs,ra,rs,_ in sx:
        if va<=rva<va+max(vs,rs): return rva-va+ra
def main(src,dst):
    d=bytearray(open(src,'rb').read()); pe,opt,sx=secs(d)
    ep=struct.unpack_from('<I',d,opt+16)[0]; fo=rva2off(sx,ep)
    h=bytearray(d[fo-0xf0:fo]); key=struct.unpack_from('<I',h,0)[0]
    for x in range(4,0xf0,4):
        v=struct.unpack_from('<I',h,x)[0]; struct.pack_into('<I',h,x,v^key); key=v
    assert struct.unpack_from('<I',h,4)[0]==0xC0DEC0DF
    oep=struct.unpack_from('<Q',h,0x20)[0]; flags=struct.unpack_from('<I',h,0x3c)[0]
    code_va=struct.unpack_from('<Q',h,0x48)[0]; code_rs=struct.unpack_from('<Q',h,0x50)[0]
    aeskey=bytes(h[0x58:0x78]); iv=bytes(h[0x78:0x88]); stolen=bytes(h[0x88:0x98])
    print('OEP %#x flags %#x code va %#x rawsize %#x'%(oep,flags,code_va,code_rs))
    if flags & 4: print('code section not encrypted flag set')
    cs=[s for s in sx if s[1]==code_va][0]
    ivd=Cipher(algorithms.AES(aeskey),modes.ECB()).decryptor().update(iv)
    enc=stolen+bytes(d[cs[3]:cs[3]+cs[4]])
    enc=enc[:len(enc)//16*16]
    dec=Cipher(algorithms.AES(aeskey),modes.CBC(ivd)).decryptor().update(enc)
    d[cs[3]:cs[3]+cs[4]]=dec[:cs[4]].ljust(cs[4],b'\0')
    struct.pack_into('<I',d,opt+16,oep)
    open(dst,'wb').write(d)
    return d,oep,cs
if __name__=='__main__': main(sys.argv[1],sys.argv[2])
