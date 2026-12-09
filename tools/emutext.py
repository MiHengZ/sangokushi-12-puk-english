# run the patched SetText (0x1d77de0) on a string and box; returns [(x,y,char)]
import sys,struct; sys.path.insert(0,'tools')
from unicorn import *; from unicorn.x86_const import *
from pe import PE
class T:
    def __init__(s,exe):
        s.e=PE(exe); mu=s.mu=Uc(UC_ARCH_X86,UC_MODE_32); ib=s.e.ib
        end=max(v+vs for n,v,vs,*_ in s.e.secs); mu.mem_map(ib,(end-ib+0x200000)&~0xfff)
        for n,v,vs,off,rs in s.e.secs: mu.mem_write(v,bytes(s.e.d[off:off+min(rs,vs) if vs else rs]))
        s.S=0x60000000; mu.mem_map(s.S,0x100000)
        s.V=s.S+0x1000; s.F=s.S+0x2000   # vtable, stub funcs
        for k in range(16): mu.mem_write(s.V+4*k,struct.pack('<I',s.F+16*k))
        # 0x18 size: mov eax,[esp+4]; mov ecx,[ecx+0x50..]; ret 4   others handled by hook
        for k in range(16): mu.mem_write(s.F+16*k,b'\xc2'+struct.pack('<H',{1:8,2:4,3:8,4:0,6:4}.get(k,0)))
        mu.mem_write(0x1d777d0,b'\xc3')
        mu.hook_add(UC_HOOK_CODE,s.hook,begin=s.F,end=s.F+255)
    def hook(s,mu,a,sz,u):
        k=(a-s.F)//16
        if (a-s.F)%16: return
        sp=mu.reg_read(UC_X86_REG_ESP); g=lambda x: struct.unpack('<I',mu.mem_read(x,4))[0]
        if k==6:
            p=g(sp+4); mu.mem_write(p,struct.pack('<2i',s.hw,s.hw*2)); mu.reg_write(UC_X86_REG_EAX,p)
        elif k==1:
            p=g(sp+4); c=g(sp+8); x,y=struct.unpack('<2i',mu.mem_read(p,8)); mode=struct.unpack('<I',mu.mem_read(s.mode,4))[0]
            s.out.append((x,y,chr(c>>8&255) if c>>8 else '?',mode))
    def run(s,text,w,h,hw=10,gap=4,fw=0,wrap=1,x=0,y=0):
        mu=s.mu; s.hw=hw; s.out=[]; import json
        o=s.S+0x3000; mu.mem_write(o,b'\0'*0x100); f=lambda k,v: mu.mem_write(o+k,struct.pack('<i',v))
        f(0,s.V);f(8,x);f(0xc,y);f(0x10,w);f(0x14,h);f(0x18,wrap);f(0x24,gap);f(0x28,x);f(0x2c,y);f(0x50,hw);f(0x54,hw*2)
        sec=[z for z in s.e.secs if z[0]=='.en'][0][1]; s.mode=sec+0x500
        mu.mem_write(sec+0x3fe00,struct.pack('<I',fw)); mu.mem_write(0x3b3cd24-0,b'\0'*4)
        t=s.S+0x10000; mu.mem_write(t,(text if isinstance(text,bytes) else text.encode('latin1'))+b'\0\0')
        sp=s.S+0xf0000; mu.mem_write(sp,struct.pack('<I',s.F+0x90))
        mu.reg_write(UC_X86_REG_ESP,sp); mu.reg_write(UC_X86_REG_ECX,o); mu.reg_write(UC_X86_REG_EAX,t)
        mu.emu_start(0x1d77de0,s.F+0x90,count=5000000)
        L={}
        for a,b,c,m in s.out: L.setdefault(b,[m,'',0]); L[b][1]+=c; L[b][2]=a
        return L,mu.reg_read(UC_X86_REG_EAX)-t
if __name__=='__main__':
    t=T(sys.argv[1])
    s1="Increases fame and raises order"
    for args in ((s1,180,40),(s1,356,40)):
        print(args[1:],t.run(*args))
    import msgdump,re
    E=msgdump.read('out/PK/Msg/S12MSG03.s12')
    b=[x for x in E if b'Yellow Turbans and called' in x][0].split(b'\x05')[0]; b=re.sub(rb'\x02\x96\d+x',b'',b)
    for k in t.run(b,440,342,fw=1)[0].items(): print(k)
    E=msgdump.read('out/PK/Msg/S12MSG02.s12')
    for x in E[1534:1537]+E[300:303]:
        x=re.sub(rb'\x02\x96\d+x|\x01S\x02\xc9%2',b'',x.split(b'\x05')[0])
        L,n=t.run(x,592,88); print(len(x),n); [print('  ',k,v) for k,v in L.items()]
