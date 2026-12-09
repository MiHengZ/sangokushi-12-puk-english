"""S12MSG0x.s12: u16 count, count x u32 offsets, Shift-JIS strings padded with 0x05.
Hiragana are stored as half-width katakana; 'K'...'H' switch to/from real katakana.
Dump -> TSV (file, id, text) with undecodable control bytes as \\xNN and newline as \\n."""
import struct,sys,glob,os
def read(path):
    d=open(path,'rb').read(); n=struct.unpack_from('<H',d)[0]
    offs=list(struct.unpack_from(f'<{n}I',d,2))+[len(d)]
    return [d[offs[i]:offs[i+1]] for i in range(n)]
def show(b):
    b=b.rstrip(b'\x05')
    return b.decode('cp932','backslashreplace').replace('\\','\\\\').replace('\\\\x','\\x').replace('\n','\\n').replace('\t','\\t')
if __name__=='__main__':
    src,dst=sys.argv[1],sys.argv[2]
    with open(dst,'w',encoding='utf-8-sig') as f:
        f.write('file\tid\tjapanese\n')
        for p in sorted(glob.glob(os.path.join(src,'S12MSG0*.s12'))):
            for i,s in enumerate(read(p)): f.write(f'{os.path.basename(p)[6:8]}\t{i}\t{show(s)}\n')

import unicodedata as _ud
def jp(b):
    """Readable decode: ESC K/ESC H katakana/hiragana switch, halfwidth->full, control bytes shown as {xx}"""
    b=b.rstrip(b'\x05'); out=''; kata=False; i=0
    while i<len(b):
        c=b[i]
        if c==0x1b and i+1<len(b): kata=(b[i+1]==0x4b); i+=2; continue
        if (0x81<=c<=0x9f or 0xe0<=c<=0xfc) and i+1<len(b):
            try: out+=b[i:i+2].decode('cp932')
            except Exception: out+='{%02x%02x}'%(c,b[i+1])
            i+=2; continue
        if 0xa1<=c<=0xdd:
            k=_ud.normalize('NFKC',bytes([c]).decode('cp932'))
            if not kata and 'ァ'<=k<='ヶ': k=chr(ord(k)-0x60)
            out+=k; i+=1; continue
        if c in (0xde,0xdf):
            out=_ud.normalize('NFC',out+('゙' if c==0xde else '゚')); i+=1; continue
        if c==0x0a: out+='\\n'
        elif c==0x05: out+='{05}'
        elif c<0x20 or c==0x7f: out+='{%02x}'%c
        else: out+=chr(c)
        i+=1
    return out
