"""Koei LZP2 (RTK12) codec.
Header: 'LZP2', float 1.01, u32 decompressed size, u32 compressed size; then tokens:
  0x01-0x3F  literal run of t bytes
  0x40-0x7F  fill: ((t&0x3F)<<8 | b1) + 4 copies of byte b2
  0x80-0xFF  match: length ((t>>3)&15)+3, distance ((t&7)<<8 | b1) + 1
  0x00       end
"""
import struct
def decompress(d):
    magic,ver,N,C=struct.unpack_from('<4sfII',d,0); assert magic==b'LZP2',magic
    b=d[16:16+C]; o=bytearray(); i=0
    while i<len(b) and len(o)<N:
        t=b[i]
        if t==0: break
        if t<0x40: o+=b[i+1:i+1+t]; i+=1+t
        elif t<0x80:
            L=((t&0x3f)<<8|b[i+1])+4; o+=bytes([b[i+2]])*L; i+=3
        else:
            L=((t>>3)&15)+3; off=((t&7)<<8|b[i+1])+1; i+=2
            if off>len(o): raise ValueError('bad distance')
            for _ in range(L): o.append(o[-off])
    assert len(o)==N,(len(o),N)
    return bytes(o)

def compress(o):
    """greedy encoder: fills for runs, 2-byte matches (dist<=2048, len<=18), literals"""
    out=bytearray(); lit=bytearray(); i=0; n=len(o)
    head={}
    def flush():
        nonlocal lit
        while lit:
            c=lit[:0x3f]; out.append(len(c)); out.extend(c); lit=lit[len(c):]
    def add(p):
        if p+3<=n: head.setdefault(o[p:p+3],[]).append(p)
    while i<n:
        # run of identical bytes
        r=1
        while i+r<n and o[i+r]==o[i] and r<0x3fff+4: r+=1
        if r>=8:
            flush(); L=r-4; out+=bytes([0x40|(L>>8),L&0xff,o[i]])
            for p in range(i,i+r): add(p)
            i+=r; continue
        best=0; bo=0
        if i+3<=n:
            for p in reversed(head.get(o[i:i+3],[])[-64:]):
                off=i-p
                if off>2048: break
                L=3
                while L<18 and i+L<n and o[p+L]==o[i+L]: L+=1
                if L>best: best,bo=L,off
                if best==18: break
        if best>=3:
            flush(); out+=bytes([0x80|((best-3)<<3)|((bo-1)>>8),(bo-1)&0xff])
            for p in range(i,i+best): add(p)
            i+=best
        else:
            lit.append(o[i]); add(i); i+=1
    flush(); out.append(0)
    return b'LZP2'+struct.pack('<fII',1.01,n,len(out))+bytes(out)

def link_entries(o):
    assert o[:4]==b'LINK'
    n,hs=struct.unpack_from('<II',o,4)
    return [struct.unpack_from('<II',o,hs+8*k) for k in range(n)]
