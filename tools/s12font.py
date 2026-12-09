"""F_FONTJ.s12 reader/writer. Layout: u32 N, N x u16 SJIS codes, pad, then per size (20,24,64):
186 half-width glyphs (s/2 x s) and N full-width glyphs (s x s), 4bpp, low nibble = left pixel.
Section offsets come from the EXE table at 0x1E75484 (half, full pairs)."""
import struct, numpy as np
SIZES=(20,24,64)
OFFS={20:(0x3d40,0x85e8),24:(0x187090,0x18d930),64:(0x3b49d0,0x3e31d0)}
class Font:
    def __init__(s,path):
        s.d=bytearray(open(path,'rb').read()); s.n=struct.unpack_from('<I',s.d)[0]
        s.codes=list(struct.unpack_from(f'<{s.n}H',s.d,4)); s.idx={c:i for i,c in enumerate(s.codes)}
    def _off(s,size,kind,i):
        h,f=OFFS[size]
        return h+i*(size*size//4) if kind=='half' else f+i*(size*size//2)
    def get(s,size,kind,i):
        w=size//2 if kind=='half' else size; o=s._off(size,kind,i); n=w*size//2
        a=np.frombuffer(bytes(s.d[o:o+n]),np.uint8)
        return np.stack([a&15,a>>4],1).reshape(size,w)
    def put(s,size,kind,i,g):
        w=size//2 if kind=='half' else size; assert g.shape==(size,w)
        g=np.clip(g,0,15).astype(np.uint8).reshape(-1,2)
        o=s._off(size,kind,i); s.d[o:o+w*size//2]=(g[:,0]|(g[:,1]<<4)).tobytes()
    def full_index(s,sjis): return s.idx[sjis]
    def half_index(s,b): return b-0x20 if 0x20<=b<=0x7f else (b-0x40 if 0xa0<=b<=0xf9 else 0)
    def save(s,path): open(path,'wb').write(s.d)
