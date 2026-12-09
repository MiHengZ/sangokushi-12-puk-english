"""minimal G1T (GT1G0500) reader/writer for uncompressed RGBA8 (fmt 1) textures"""
import struct, numpy as np
def entries(g):
    assert g[:4]==b'GT1G'
    tabo,cnt=struct.unpack_from('<II',g,0x0c)
    offs=[struct.unpack_from('<I',g,tabo+4*j)[0] for j in range(cnt)]
    out=[]
    for o in offs:
        p=tabo+o; fmt=g[p+1]; dims=g[p+2]; w=1<<(dims&15); h=1<<(dims>>4); ext=g[p+7]
        hdr=8+(struct.unpack_from('<I',g,p+8)[0] if ext&1 else 0)
        out.append(dict(fmt=fmt,w=w,h=h,data=p+hdr))
    return out
def read_rgba(g,k=0):
    e=entries(g)[k]; assert e['fmt']==1,e
    w,h=e['w'],e['h']; px=np.frombuffer(g,np.uint8,w*h*4,e['data']).reshape(h,w,4)
    return px[:,:,[2,1,0,3]].copy()
def write_rgba(g,rgba,k=0):
    e=entries(g)[k]; h,w=rgba.shape[:2]; assert (w,h)==(e['w'],e['h'])
    b=bytearray(g); b[e['data']:e['data']+w*h*4]=rgba[:,:,[2,1,0,3]].tobytes(); return bytes(b)
