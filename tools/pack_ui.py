"""Pack edited UI atlases back into the game's files.
 base menu atlas : Data/UI/20_shoki/20_shoki.LZP           (LZP2 -> LINK -> G1T)
 PK menu atlas   : resfiles_24_pk.bin entry 28              (LINK of LZP2 entries, each followed by 0x89ABCDEF)
"""
import sys,struct,numpy as np
sys.path.insert(0,'/home/claude/rtk12/tools')
import lzp,g1t
from PIL import Image
SENT=b'\xef\xcd\xab\x89'

def repack_lzp_atlas(lzpdata, png):
    o=bytearray(lzp.decompress(lzpdata))
    a,s=lzp.link_entries(o)[0]
    g=g1t.write_rgba(bytes(o[a:a+s]), np.array(Image.open(png).convert('RGBA')))
    o[a:a+s]=g
    c=lzp.compress(bytes(o)); assert lzp.decompress(c)==bytes(o)
    return c

def resfiles_replace(arch, repl):
    n=struct.unpack_from('<I',arch,4)[0]
    ents=[struct.unpack_from('<II',arch,0x10+8*k) for k in range(n)]
    head=bytearray(arch[:0x10+8*n]); body=bytearray(); pos=len(head)
    for k,(off,size) in enumerate(ents):
        data=repl.get(k, arch[off:off+size])
        struct.pack_into('<II',head,0x10+8*k,pos,len(data))
        body+=data+SENT; pos+=len(data)+4
    return bytes(head+body)

if __name__=='__main__':
    src='/mnt/user-data/uploads/San12WPK/'; out=sys.argv[1]
    import os; os.makedirs(out+'/Data/UI/20_shoki',exist_ok=True)
    base=repack_lzp_atlas(open(src+'Data/UI/20_shoki/20_shoki.LZP','rb').read(),'work/ui/20_shoki_en.png')
    open(out+'/Data/UI/20_shoki/20_shoki.LZP','wb').write(base)
    arch=open(src+'resfiles_24_pk.bin','rb').read()
    off,size=struct.unpack_from('<II',arch,0x10+8*28)
    pk=repack_lzp_atlas(arch[off:off+size],'work/ui/menu_pk_en.png')
    new=resfiles_replace(arch,{28:pk})
    # verify every other entry is untouched
    n=struct.unpack_from('<I',arch,4)[0]
    for k in range(n):
        a=struct.unpack_from('<II',arch,0x10+8*k); b=struct.unpack_from('<II',new,0x10+8*k)
        if k!=28: assert arch[a[0]:a[0]+a[1]]==new[b[0]:b[0]+b[1]]
    open(out+'/resfiles_24_pk.bin','wb').write(new)
    print('base',len(base),'pk entry',size,'->',len(pk),'archive',len(arch),'->',len(new))
