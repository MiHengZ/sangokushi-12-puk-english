"""Build the English test EXE from the DRM-free San12WPK copy.
- new section .en: remap/width tables, code caves, relocated English strings
- GetGlyph 0x1D84360: single-byte Latin -> full-width glyph slots (wide cells)
- SetText 0x1D77DE0: proportional advance for Latin (EB Garamond widths)
- Measure 0x1D786A0: returns width in half-cell units, rounded (for centring/right alignment)
- font file PK/font/F_FONTJ.s12 -> PK/font/F_FONTE.s12
Usage: build_exe.py src.exe out.exe font_meta.json strings.tsv"""
import sys, os, struct, json, re, csv
from keystone import Ks, KS_ARCH_X86, KS_MODE_32
sys.path.insert(0,'tools'); from pe import PE; from quotes import oq

def asm(code, addr):
    enc,_=Ks(KS_ARCH_X86,KS_MODE_32).asm(code,addr); return bytes(enc)

def add_section(e, name, size):
    d=e.d; pe=struct.unpack_from('<I',d,0x3c)[0]; nsec=struct.unpack_from('<H',d,pe+6)[0]
    opt=pe+24; optsz=struct.unpack_from('<H',d,pe+20)[0]; sh=opt+optsz+40*nsec
    salign=struct.unpack_from('<I',d,opt+32)[0]; falign=struct.unpack_from('<I',d,opt+36)[0]
    hdrsize=struct.unpack_from('<I',d,opt+60)[0]; assert sh+40<=hdrsize, 'no room for section header'
    last=max(e.secs,key=lambda s:s[1]); va=(last[1]-e.ib+last[2]+salign-1)//salign*salign
    raw=(len(d)+falign-1)//falign*falign; size=(size+falign-1)//falign*falign
    d.extend(b'\0'*(raw-len(d)+size))
    struct.pack_into('<8sIIIIIIHHI',d,sh,name.encode().ljust(8,b'\0'),size,va,size,raw,0,0,0,0,0xE0000060)
    struct.pack_into('<H',d,pe+6,nsec+1)
    struct.pack_into('<I',d,opt+56,(va+size+salign-1)//salign*salign)
    e.secs.append((name,e.ib+va,size,raw,size))
    return e.ib+va, raw

# option 3: widen label widgets. style table entries (labelX, labelW, align, valueX, valueW, valueAlign, flags)
LAYOUT=[ # New Corps (rect 0x1e8bd78 / style 0x1e8bf58)
 (0x1e8bf58+28*1,105,120,108),(0x1e8bf58+28*2,105,120,108),
 (0x1e8bf58+28*3,125,None,None),(0x1e8bf58+28*4,125,None,None),
]+[(0x1e8bf58+28*i,54,None,None) for i in range(5,18)]+[(0x1e8bf58+28*18,115,None,None)]+[(0x1e8bf58+28*i,110,125,75) for i in range(24,30)]
PTR_OVERRIDE=[]
# Select Force info panel: labels are copied at startup (0x1df2250) from shared list tables; redirect those loads
PTR_REDIRECT=[(0x1df2257,'Cities'),(0x1df225d,'Officers'),(0x1df227f,'Troops')]
RECTS=[]   # move "Ruler's Corps" button right to make room for "Corps Supplies"
def lay(e,va,lw,vx,vw):
    o=e.va2o(va); v=list(struct.unpack_from('<7i',e.d,o))
    if lw is not None: v[1]=lw
    if vx is not None: v[3]=vx
    if vw is not None: v[4]=vw
    struct.pack_into('<7i',e.d,o,*v)
def patch(e, va, b): o=e.va2o(va); e.d[o:o+len(b)]=b
def patchj(e, va, b): assert len(b)==6, (hex(va),len(b)); patch(e,va,b)

def build(src,dst,meta,strings_tsv):
    e=PE(src); m=json.load(open(meta))
    GCV={'ofrc':0x1ee13c8,'ocity':0x1ee1828,'ifrc':0x1eded38,'iown':0x1eded60}   # list columns sorted by their English text
    GCG={k:struct.unpack_from('<I',e.d,e.va2o(v+8))[0] for k,v in GCV.items()}
    S,raw=add_section(e,'.en',0x84000)
    REMAP=S; REMAPC=S+0xc0; W={20:S+0x180,24:S+0x1e0,64:S+0x240}; WC={20:S+0x2a0,24:S+0x300,64:S+0x360}
    U16=S+0x3c0; MODE=S+0x500; VHW=S+0x504; VPW=S+0x508; VPC=S+0x50c; VSP=S+0x510; ANCH=S+0x514; LOGH=S+0x520; LOGN=S+0x524; RINGI=S+0x528; WRIT=S+0x52c; RING=S+0x3e000; BUF=S+0x3e400; FMT=S+0x3e800; LOGNAME=S+0x3e900; CODE=S+0x600; STR=S+0x2000
    ONT=S+0x70000; EDC=S+0x71400; EDT=S+0x71404; EDSTOP=S+0x7140c; EDPX=S+0x71410; EDPY=S+0x71414; EDBUF=S+0x71500   # bonus officer names; text input layout
    FW=S+0x3fe00; FWRET=S+0x3fe04   # force word-wrap flag (gambit card description) + saved return address
    # data
    for key,base in (('remap',REMAP),('cremap',REMAPC)):
        for b,code in m[key].items():
            b=int(b); lead,trail=code>>8,code&0xff
            struct.pack_into('<H',e.d,e.va2o(base)+(b-0x20)*2, lead|(trail<<8))
    for sz in (20,24,64): patch(e,W[sz],bytes(m['widths'][str(sz)])); patch(e,WC[sz],bytes(m['cwidths'][str(sz)]))
    for b in range(0x20,0x7f):
        ws=m['widths']
        u=256 if 0x30<=b<=0x39 else -(-max(ws['20'][b-0x20]*256/10, ws['24'][b-0x20]*256/12, ws['64'][b-0x20]*256/32)//1)
        struct.pack_into('<H',e.d,e.va2o(U16)+(b-0x20)*2,int(u))
    # officer-name codes (tools/build_names.py): pointer table NT, family flags NF, strings, expansion ring
    NT=S+0x40000; NF=S+0x45000; NSTR=S+0x60000; XRING=S+0x48000; XRI=S+0x530; XDST=S+0x534
    if os.path.exists('out/name_codes.json'):
        sp=NSTR
        for c,role,text in json.load(open('out/name_codes.json')):
            idx=((c>>8)-0xea)*256+(c&0xff)
            b=text.encode('ascii')+b'\0'; patch(e,sp,b)
            struct.pack_into('<I',e.d,e.va2o(NT)+idx*4,sp)
            if role=='F': e.d[e.va2o(NF)+idx]=1
            sp+=len(b)
        assert sp<S+0x80000, hex(sp)
    # typed names: a 4-byte token (EB/EC xx EF xx) stands for a long name kept in the unused reading field; marker in the code table
    TKM=S+0x76000
    for l in (0xeb,0xec):
        for t in range(0x40,0xfd): struct.pack_into('<I',e.d,e.va2o(NT)+((l-0xea)*256+t)*4,TKM)
    # code caves
    caves=f"""
glyph:
  movzx edx, ch
  cmp edx, 0x20
  jbe g_orig
  cmp edx, 0x7e
  ja g_orig
  cmp dword ptr [{MODE:#x}], 0
  je g_n
  movzx edx, word ptr [{REMAPC:#x} + edx*2 - 0x40]
  jmp g_chk
g_n:
  movzx edx, word ptr [{REMAP:#x} + edx*2 - 0x40]
g_chk:
  test edx, edx
  jz g_orig
  mov ecx, edx
  jmp 0x1d843b5
g_orig:
  shr ecx, 8
  mov dword ptr [eax], 1
  jmp 0x1d8442c
adv:
  cmp dword ptr [ebp-0xc], 0
  jne a_full
  movzx eax, byte ptr [edi-1]
  cmp eax, 0x20
  jb a_half
  cmp eax, 0x7e
  ja a_half
  cmp dword ptr [{MODE:#x}], 0
  je a_norm
  mov edx, dword ptr [ebp-0x28]
  push eax
  call cwidth
  add esp, 4
  jmp a_add
a_norm:
  lea edx, [eax-0x30]
  cmp edx, 9
  jbe a_half
  mov edx, dword ptr [ebp-0x28]
  cmp edx, 10
  jne a_24
  movzx eax, byte ptr [{W[20]:#x} + eax - 0x20]
  jmp a_add
a_24:
  cmp edx, 12
  jne a_64
  movzx eax, byte ptr [{W[24]:#x} + eax - 0x20]
  jmp a_add
a_64:
  movzx eax, byte ptr [{W[64]:#x} + eax - 0x20]
a_add:
  add dword ptr [ebx], eax
  jmp 0x1d7817e
a_half:
  mov eax, dword ptr [ebp-0x28]
  jmp a_sp
a_full:
  mov eax, dword ptr [ebp-0x20]
a_sp:
  mov edx, dword ptr [esi+0x20]
  add edx, eax
  add dword ptr [ebx], edx
  jmp 0x1d7817e
wwrap:
  cmp dword ptr [esi+0x1c], 0
  jne ww_orig
  cmp dword ptr [esi+0x18], 0
  je ww_orig
  cmp cl, 0x20
  jne ww_orig
  push eax
  push edx
  push ebx
  push ecx
  push edi
  lea ebx, [edi+1]
  xor edi, edi
ww_l:
  call {S+0x7500a:#x}
  jb ww_e
  cmp eax, 0x7e
  ja ww_wide
  mov edx, dword ptr [ebp-0x28]
  push eax
  call nwidth
  add esp, 4
  add edi, eax
  inc ebx
  jmp ww_l
ww_wide:
  add edi, dword ptr [ebp-0x28]
  inc ebx
  jmp ww_l
ww_e:
  mov edx, dword ptr [ebp-0x28]
  push 0x20
  call nwidth
  add esp, 4
  add edi, eax
  add edi, dword ptr [esi+0x28]
  mov eax, dword ptr [esi+8]
  add eax, dword ptr [esi+0x10]
  cmp edi, eax
  pop edi
  pop ecx
  pop ebx
  pop edx
  pop eax
  jle ww_orig
  inc edi
  mov ecx, edi
  call newline
  lea eax, [esi+8]
  lea ecx, [esi+0x28]
  call 0x1d77d90
  test eax, eax
  je 0x1d78187
  jmp 0x1d7817e
ww_orig:
  mov ebx, dword ptr [esi+0x1c]
  test ebx, ebx
  je 0x1d77f69
  jmp 0x1d77f59
wrap:
  test eax, eax
  jnz w_full
  movzx eax, byte ptr [edi]
  cmp eax, 0x20
  jb w_half
  cmp eax, 0x7e
  ja w_half
  cmp dword ptr [{MODE:#x}], 0
  je w_norm
  mov edx, dword ptr [ebp-0x28]
  push eax
  call cwidth
  add esp, 4
  jmp 0x1d77fa1
w_norm:
  lea edx, [eax-0x30]
  cmp edx, 9
  jbe w_half
  mov edx, dword ptr [ebp-0x28]
  cmp edx, 10
  jne w_24
  movzx eax, byte ptr [{W[20]:#x} + eax - 0x20]
  jmp 0x1d77fa1
w_24:
  cmp edx, 12
  jne w_64
  movzx eax, byte ptr [{W[24]:#x} + eax - 0x20]
  jmp 0x1d77fa1
w_64:
  movzx eax, byte ptr [{W[64]:#x} + eax - 0x20]
  jmp 0x1d77fa1
w_half:
  mov eax, dword ptr [ebp-0x28]
  jmp 0x1d77fa1
w_full:
  mov eax, dword ptr [ebp-0x20]
  jmp 0x1d77fa1
expand:
  push ebx
  push esi
  push edi
  push edx
  mov esi, ecx
  test esi, esi
  jz x_src
  mov edi, esi
x_scan:
  movzx eax, byte ptr [edi]
  test eax, eax
  jz x_src
  cmp eax, 0x81
  jb x_s1
  cmp eax, 0x9f
  jbe x_s2
  cmp eax, 0xe0
  jb x_s1
  cmp eax, 0xfc
  ja x_s1
  cmp eax, 0xea
  jb x_s2
  movzx edx, byte ptr [edi+1]
  test edx, edx
  jz x_src
  sub eax, 0xea
  shl eax, 8
  or eax, edx
  cmp dword ptr [{NT:#x}+eax*4], 0
  jne x_found
x_s2:
  cmp byte ptr [edi+1], 0
  je x_src
  add edi, 2
  jmp x_scan
x_s1:
  inc edi
  jmp x_scan
x_src:
  mov eax, esi
  jmp x_out
x_found:
  mov eax, dword ptr [{XRI:#x}]
  inc eax
  and eax, 31
  mov dword ptr [{XRI:#x}], eax
  shl eax, 11
  lea edi, [{XRING:#x}+eax]
  mov dword ptr [{XDST:#x}], edi
  xor ebx, ebx
x_copy:
  mov eax, edi
  sub eax, dword ptr [{XDST:#x}]
  cmp eax, 2000
  jae x_end
  movzx eax, byte ptr [esi]
  test eax, eax
  jz x_end
  cmp eax, 0x7f
  je c_skip
  cmp eax, 0x81
  jb c1
  cmp eax, 0x9f
  jbe c2
  cmp eax, 0xe0
  jb c1
  cmp eax, 0xfc
  ja c1
  cmp eax, 0xea
  jb c2
  movzx edx, byte ptr [esi+1]
  test edx, edx
  jz c1
  sub eax, 0xea
  shl eax, 8
  or eax, edx
  mov edx, dword ptr [{NT:#x}+eax*4]
  test edx, edx
  jz c2
  call {S+0x75000:#x}
  cmp byte ptr [edx], 0
  je c_empty
  test eax, eax
  jnz c_nosp
  test ebx, ebx
  jz c_nosp
  mov byte ptr [edi], 0x20
  inc edi
c_nosp:
  mov ebx, eax
c_str:
  mov al, byte ptr [edx]
  test al, al
  jz x_copy
  mov byte ptr [edi], al
  inc edi
  inc edx
  mov eax, edi
  sub eax, dword ptr [{XDST:#x}]
  cmp eax, 2000
  jb c_str
  jmp x_end
c_empty:
  xor ebx, ebx
  jmp x_copy
c2:
  cmp byte ptr [esi+1], 0
  je c1
  mov al, byte ptr [esi]
  mov byte ptr [edi], al
  mov al, byte ptr [esi+1]
  mov byte ptr [edi+1], al
  add esi, 2
  add edi, 2
  xor ebx, ebx
  jmp x_copy
c_skip:
  inc esi
  jmp x_copy
c1:
  mov al, byte ptr [esi]
  mov byte ptr [edi], al
  inc esi
  inc edi
  xor ebx, ebx
  jmp x_copy
x_end:
  mov byte ptr [edi], 0
  mov eax, dword ptr [{XDST:#x}]
x_out:
  pop edx
  pop edi
  pop esi
  pop ebx
  ret
linemeasure:
  push edi
  xor edi, edi
  test ecx, ecx
  je l_done
  call expand
  mov ecx, eax
  mov dl, byte ptr [ecx]
  test dl, dl
  je l_done
l_loop:
  cmp dl, 0xa
  je l_done
  cmp dl, 0x1b
  jne l_char
  inc ecx
  cmp byte ptr [ecx], 0x5b
  jne l_char
  xor edx, edx
  cmp byte ptr [ecx+2], 0x78
  setne dl
  add edx, 2
  add ecx, edx
  jmp l_next
l_char:
  movzx edx, byte ptr [ecx]
  lea eax, [edx-0x81]
  cmp eax, 0x1e
  jbe l_dbl
  lea eax, [edx-0xe0]
  cmp eax, 0x1c
  ja l_sgl
l_dbl:
  add edi, 512
  inc ecx
  jmp l_next
l_sgl:
  cmp edx, 0x20
  jb l_unit
  cmp edx, 0x7e
  ja l_unit
  movzx edx, word ptr [{U16:#x} + edx*2 - 0x40]
  add edi, edx
  jmp l_next
l_unit:
  add edi, 256
l_next:
  mov dl, byte ptr [ecx+1]
  inc ecx
  test dl, dl
  jne l_loop
l_done:
  lea eax, [edi+255]
  shr eax, 8
  pop edi
  ret
measure:
  xor eax, eax
  test ecx, ecx
  jnz m_go
  ret
m_go:
  call expand
  mov ecx, eax
  xor eax, eax
  push esi
  push edi
  push ebx
  xor edi, edi
  mov dl, byte ptr [ecx]
  test dl, dl
  jz m_done
m_loop:
  movzx edx, dl
  mov ebx, 256
  lea esi, [edx-0x81]
  cmp esi, 0x1e
  jbe m_dbl
  lea esi, [edx-0xe0]
  cmp esi, 0x1c
  ja m_sgl
m_dbl:
  mov ebx, 512
  inc ecx
  jmp m_adv
m_sgl:
  lea esi, [edx-0xca]
  cmp si, 4
  ja m_k2
  mov dl, byte ptr [ecx+1]
  cmp dl, 0xdf
  je m_kinc
  cmp dl, 0xde
  je m_kinc
  jmp m_esc
m_k2:
  cmp edx, 0xb6
  jb m_k3
  cmp edx, 0xc4
  jbe m_kchk
m_k3:
  cmp edx, 0xca
  jb m_k4
  cmp edx, 0xce
  jbe m_kchk
m_k4:
  cmp edx, 0xb3
  je m_kchk
  cmp edx, 0x20
  jb m_esc
  cmp edx, 0x7e
  ja m_esc
  movzx ebx, word ptr [{U16:#x} + edx*2 - 0x40]
  cmp ebx, 256
  je m_esc
  or edi, 0x40000000
  jmp m_esc
m_kchk:
  cmp byte ptr [ecx+1], 0xde
  jne m_esc
m_kinc:
  inc ecx
m_esc:
  cmp byte ptr [ecx], 0x1b
  jne m_adv
  mov ebx, 256
  inc ecx
  cmp byte ptr [ecx], 0x5b
  jne m_adv
  xor edx, edx
  cmp byte ptr [ecx+2], 0x78
  setne dl
  add edx, 3
  add ecx, edx
m_adv:
  mov dl, byte ptr [ecx+1]
  inc ecx
  add edi, ebx
  test dl, dl
  jnz m_loop
m_done:
  test edi, 0x40000000
  jz m_ceil
  and edi, 0x3fffffff
  shr edi, 8
  lea eax, [edi+1]
  jmp m_ret
m_ceil:
  lea eax, [edi+255]
  shr eax, 8
m_ret:
  pop ebx
  pop edi
  pop esi
  ret
"""
    caves+=f"""
nwidth:
  mov eax, dword ptr [esp+4]
  push ecx
  lea ecx, [eax-0x30]
  cmp ecx, 9
  jbe nw_h
  mov ecx, {W[64]:#x}
  cmp edx, 10
  jne nw_24
  mov ecx, {W[20]:#x}
nw_24:
  cmp edx, 12
  jne nw_go
  mov ecx, {W[24]:#x}
nw_go:
  movzx eax, byte ptr [ecx+eax-0x20]
  pop ecx
  ret
nw_h:
  mov eax, edx
  pop ecx
  ret
kins:
  movzx eax, byte ptr [edi]
  cmp eax, 0x21
  jb ks_o
  cmp eax, 0x7e
  jbe 0x1d78027
ks_o:
  test ebx, ebx
  je 0x1d77ffb
  jmp 0x1d77fe1
cwidth:
  mov eax, dword ptr [esp+4]
  cmp edx, 10
  jne cw_24
  movzx eax, byte ptr [{WC[20]:#x} + eax - 0x20]
  jmp cw_t
cw_24:
  cmp edx, 12
  jne cw_64
  movzx eax, byte ptr [{WC[24]:#x} + eax - 0x20]
  jmp cw_t
cw_64:
  movzx eax, byte ptr [{WC[64]:#x} + eax - 0x20]
cw_t:
  cmp dword ptr [{MODE:#x}], 2
  jne cw_r
  cmp eax, 2
  jb cw_r
  dec eax
cw_r:
  ret
fitline:
  pushad
  mov dword ptr [{MODE:#x}], 0
  cmp dword ptr [esi+0x1c], 0
  jne f_ret
  mov eax, dword ptr [ebp-0x28]
  mov dword ptr [{VHW:#x}], eax
  mov dword ptr [{VSP:#x}], 0
  mov dword ptr [{VPW:#x}], {W[64]:#x}
  mov dword ptr [{VPC:#x}], {WC[64]:#x}
  cmp eax, 10
  jne f_s24
  mov dword ptr [{VPW:#x}], {W[20]:#x}
  mov dword ptr [{VPC:#x}], {WC[20]:#x}
f_s24:
  cmp eax, 12
  jne f_go
  mov dword ptr [{VPW:#x}], {W[24]:#x}
  mov dword ptr [{VPC:#x}], {WC[24]:#x}
f_go:
  xor eax, eax
  xor ebx, ebx
  xor edx, edx
  mov ecx, edi
f_loop:
  movzx ebp, byte ptr [ecx]
  test ebp, ebp
  jz f_done
  cmp ebp, 0xa
  je f_done
  cmp ebp, 0x1b
  jne f_char
  inc ecx
  cmp byte ptr [ecx], 0x5b
  jne f_loop
f_esc:
  inc ecx
  movzx ebp, byte ptr [ecx]
  test ebp, ebp
  jz f_done
  cmp ebp, 0x78
  je f_escend
  cmp ebp, 0x68
  je f_escend
  cmp ebp, 0x7a
  je f_escend
  jmp f_esc
f_escend:
  inc ecx
  jmp f_loop
f_char:
  lea edi, [ebp-0x81]
  cmp edi, 0x1e
  jbe f_dbl
  lea edi, [ebp-0xe0]
  cmp edi, 0x1c
  ja f_sgl
f_dbl:
  mov edi, dword ptr [{VHW:#x}]
  add edi, edi
  add edi, dword ptr [esi+0x20]
  add eax, edi
  add ebx, edi
  add ecx, 2
  cmp byte ptr [ecx-1], 0
  je f_done
  jmp f_loop
f_sgl:
  cmp ebp, 0x20
  jb f_oth
  cmp ebp, 0x7e
  ja f_oth
  cmp ebp, 0x20
  jne f_nsp
  mov dword ptr [{VSP:#x}], 1
f_nsp:
  mov edi, dword ptr [{VPC:#x}]
  movzx edi, byte ptr [edi + ebp - 0x20]
  add ebx, edi
  inc edx
  lea edi, [ebp-0x30]
  cmp edi, 9
  jbe f_oth1
  mov edi, dword ptr [{VPW:#x}]
  movzx edi, byte ptr [edi + ebp - 0x20]
  add eax, edi
  inc ecx
  jmp f_loop
f_oth1:
  mov edi, dword ptr [{VHW:#x}]
  add edi, dword ptr [esi+0x20]
  add eax, edi
  inc ecx
  jmp f_loop
f_oth:
  mov edi, dword ptr [{VHW:#x}]
  add edi, dword ptr [esi+0x20]
  add eax, edi
  add ebx, edi
  inc ecx
  jmp f_loop
f_done:
  cmp dword ptr [{FW:#x}], 0
  je f_nofw
  mov dword ptr [esi+0x18], 1
  jmp f_multi2
f_nofw:
  cmp dword ptr [esi+0x18], 0
  je f_fit
  mov edi, dword ptr [{VHW:#x}]
  shl edi, 2
  cmp dword ptr [esi+0x14], edi
  jge f_multi
  mov dword ptr [esi+0x18], 0
  jmp f_fit
f_multi:
  mov edi, dword ptr [{VHW:#x}]
  imul edi, edi, 6
  cmp dword ptr [esi+0x14], edi
  jge f_multi2
  cmp byte ptr [ecx], 0xa
  je f_nl
  mov edi, dword ptr [esp]
  cmp byte ptr [edi-1], 0xa
  jne f_multi2
f_nl:
  mov dword ptr [esi+0x18], 0
  jmp f_fit
f_multi2:
  cmp dword ptr [{VSP:#x}], 0
  je f_fit
  cmp ebx, dword ptr [esi+0x10]
  jg f_sanit
  cmp eax, dword ptr [esi+0x10]
  jle f_one
  cmp dword ptr [{FW:#x}], 0
  jne f_room
  mov edi, dword ptr [esp]
  cmp byte ptr [edi-1], 0x20
  je f_room
  cmp dword ptr [esi+0x10], 300
  jl f_one
f_room:
  mov edi, dword ptr [{VHW:#x}]
  lea edi, [edi*4+2]
  add edi, dword ptr [esi+0x2c]
  sub edi, dword ptr [esi+0xc]
  cmp edi, dword ptr [esi+0x14]
  jle f_sanit
f_one:
  mov dword ptr [esi+0x18], 0
f_fit:
  mov ecx, dword ptr [esi+0x10]
  cmp eax, ecx
  jg f_m1
  mov ebx, eax
  jmp f_align
f_m1:
  mov dword ptr [{MODE:#x}], 1
  cmp ebx, ecx
  jle f_align
  mov dword ptr [{MODE:#x}], 2
  sub ebx, edx
f_align:
  cmp ecx, 600
  jl f_alnar
  btr dword ptr [esi+0x28], 31
  jmp f_ret
f_alnar:
  mov edx, dword ptr [esi+0x28]
  sub edx, dword ptr [esi+8]
  test edx, edx
  jz f_ret
  lea edi, [edx+ecx]
  lea ebp, [ecx+ecx]
  cmp edi, ebp
  jbe f_sane
  mov edi, ecx
  sub edi, ebx
  sar edi, 1
  jmp f_set
f_sane:
  test edx, edx
  js f_re
  lea edi, [edx+ebx]
  cmp edi, ecx
  jle f_ret
f_re:
  mov edi, ecx
  sub edi, eax
  mov ebp, edx
  sub ebp, edi
  jns f_a1
  neg ebp
f_a1:
  sar edi, 1
  sub edx, edi
  jns f_a2
  neg edx
f_a2:
  mov edi, ecx
  sub edi, ebx
  cmp edx, ebp
  jg f_set
  sar edi, 1
f_set:
  test edi, edi
  jns f_set2
  xor edi, edi
f_set2:
  add edi, dword ptr [esi+8]
  mov dword ptr [esi+0x28], edi
f_sanit:
  mov ecx, dword ptr [esi+0x10]
  mov ebx, eax
  mov edx, dword ptr [esi+0x28]
  sub edx, dword ptr [esi+8]
  lea edi, [edx+ecx]
  lea ebp, [ecx+ecx]
  cmp edi, ebp
  jbe f_ret
  mov edi, ecx
  sub edi, ebx
  sar edi, 1
  jmp f_set
f_ret:
  {"call logrec" if LOG else ""}
  popad
  ret
sortarrow:
  push esi
  push edi
  push ebx
  mov esi, dword ptr [esp+0x30]
  xor edx, edx
  test esi, esi
  jz sa_d
sa_l:
  movzx ebx, byte ptr [esi]
  test ebx, ebx
  jz sa_d
  cmp ebx, 0x20
  jb sa_o
  cmp ebx, 0x7e
  ja sa_o
  movzx edi, byte ptr [{W[20]:#x}+ebx-0x20]
  add edx, edi
  inc esi
  jmp sa_l
sa_o:
  add edx, 10
  inc esi
  jmp sa_l
sa_d:
  lea edx, [eax+edx+4]
  and edx, 0x7fffffff
  pop ebx
  pop edi
  pop esi
  mov dword ptr [esp+0x10], edx
  jmp 0x53cba7
hdrx:
  push edx
  push esi
  push edi
  push ebx
  mov esi, dword ptr [esp+0x34]
  xor ecx, ecx
  test esi, esi
  jz hx_d
hx_l:
  movzx ebx, byte ptr [esi]
  test ebx, ebx
  jz hx_d
  cmp ebx, 0x20
  jb hx_o
  cmp ebx, 0x7e
  ja hx_o
  movzx edi, byte ptr [{W[20]:#x}+ebx-0x20]
  add ecx, edi
  inc esi
  jmp hx_l
hx_o:
  add ecx, 10
  inc esi
  jmp hx_l
hx_d:
  pop ebx
  pop edi
  pop esi
  pop edx
  mov eax, dword ptr [esp+0x2c]
  sub eax, ecx
  sar eax, 1
  mov ecx, dword ptr [esi+8]
  jmp 0x53cb3c
entry:
  push ecx
  mov ecx, edi
  call expand
  mov edi, eax
  pop ecx
  call fitline
  cmp byte ptr [edi], 0
  mov eax, dword ptr [ebp-0x28]
  mov edx, dword ptr [ebp-0x24]
  lea ecx, [eax+eax]
  jmp 0x1d77e47
newline:
  call 0x1d784a0
  call fitline
  ret
exitst:
  mov dword ptr [{MODE:#x}], 0
  mov eax, edi
  pop edi
  pop esi
  pop ebx
  mov esp, ebp
  pop ebp
  ret
clip:
  test ebx, ebx
  jne 0x1d78027
  movzx eax, byte ptr [edi]
  lea edx, [eax-0x81]
  cmp edx, 0x1e
  jbe c_dbl
  lea edx, [eax-0xe0]
  cmp edx, 0x1c
  jbe c_dbl
  cmp eax, 0x20
  jb c_half
  cmp eax, 0x7e
  ja c_half
  mov edx, dword ptr [ebp-0x28]
  cmp dword ptr [{MODE:#x}], 0
  je c_norm
  push eax
  call cwidth
  add esp, 4
  jmp c_cmp
c_norm:
  lea ecx, [eax-0x30]
  cmp ecx, 9
  jbe c_half
  mov ecx, {W[64]:#x}
  cmp edx, 10
  jne c_n24
  mov ecx, {W[20]:#x}
c_n24:
  cmp edx, 12
  jne c_n64
  mov ecx, {W[24]:#x}
c_n64:
  movzx eax, byte ptr [ecx + eax - 0x20]
  jmp c_cmp
c_dbl:
  mov eax, dword ptr [ebp-0x20]
  jmp c_cmp
c_half:
  mov eax, dword ptr [ebp-0x28]
c_cmp:
  add eax, dword ptr [esi+0x28]
  mov edx, dword ptr [esi+8]
  add edx, dword ptr [esi+0x10]
  inc edx
  cmp eax, edx
  jle 0x1d78027
skipline:
  cmp dword ptr [esi+0x18], 0
  jne 0x1d78020
s_loop:
  mov al, byte ptr [edi]
  test al, al
  je 0x1d78187
  cmp al, 0xa
  je 0x1d77e5e
  inc edi
  jmp s_loop
"""
    caves+=f'''
alanch:
  mov dword ptr [{ANCH:#x}], eax
  mov edi, eax
  mov eax, dword ptr [ebp+0x10]
  jmp 0x1d78410
alset:
  push dword ptr [esi+0x10]
  mov eax, dword ptr [ebp+8]
  mov ecx, dword ptr [{ANCH:#x}]
  cmp eax, 2
  jne al_r
  add ecx, ecx
  jmp al_chk
al_r:
  cmp eax, 1
  jne al_go
al_chk:
  cmp ecx, 8
  jl al_go
  cmp ecx, dword ptr [esi+0x10]
  jge al_go
  mov dword ptr [esi+0x10], ecx
al_go:
  mov eax, 0x3713f070
  mov ecx, esi
  call 0x1d77de0
  pop dword ptr [esi+0x10]
  jmp 0x1d7848d
'''
    if LOG:
        caves+=f'''
logrec:
  pushad
  cmp dword ptr [{LOGN:#x}], 300000
  jae lr_done
  mov ebx, dword ptr [esp+0x24]
  mov esi, dword ptr [esp+0x28]
  mov eax, dword ptr [esi+0x10]
  imul eax, eax, 0x9e37
  add eax, dword ptr [esi+0x28]
  mov ecx, ebx
lr_h:
  movzx edx, byte ptr [ecx]
  test edx, edx
  jz lr_hd
  imul eax, eax, 31
  add eax, edx
  inc ecx
  jmp lr_h
lr_hd:
  xor ecx, ecx
lr_s:
  cmp dword ptr [{RING:#x}+ecx*4], eax
  je lr_done
  inc ecx
  cmp ecx, 256
  jb lr_s
  mov ecx, dword ptr [{RINGI:#x}]
  mov dword ptr [{RING:#x}+ecx*4], eax
  inc ecx
  and ecx, 255
  mov dword ptr [{RINGI:#x}], ecx
  cmp dword ptr [{LOGH:#x}], 0
  jne lr_w
  push 0
  push 0x80
  push 2
  push 0
  push 1
  push 0x40000000
  push {LOGNAME:#x}
  call dword ptr [0x1df418c]
  mov dword ptr [{LOGH:#x}], eax
lr_w:
  mov edx, dword ptr [esp+0x2c]
  mov edi, {S+0x540:#x}
  mov ecx, 6
lr_fr:
  mov dword ptr [edi], 0
  test edx, edx
  jz lr_fn
  mov eax, edx
  sub eax, esp
  cmp eax, 0x100000
  jae lr_fz
  mov eax, dword ptr [edx+4]
  mov dword ptr [edi], eax
  mov edx, dword ptr [edx]
  jmp lr_fn
lr_fz:
  xor edx, edx
lr_fn:
  add edi, 4
  dec ecx
  jnz lr_fr
  push ebx
  push dword ptr [{ANCH:#x}]
  push dword ptr [{MODE:#x}]
  push dword ptr [esi+0x18]
  push dword ptr [esi+0x28]
  push dword ptr [esi+8]
  push dword ptr [esi+0x14]
  push dword ptr [esi+0x10]
  push dword ptr [{S+0x554:#x}]
  push dword ptr [{S+0x550:#x}]
  push dword ptr [{S+0x54c:#x}]
  push dword ptr [{S+0x548:#x}]
  push dword ptr [{S+0x544:#x}]
  push dword ptr [{S+0x540:#x}]
  push {FMT:#x}
  push {BUF:#x}
  call dword ptr [0x1df4378]
  add esp, 0x40
  push 0
  push {WRIT:#x}
  push eax
  push {BUF:#x}
  push dword ptr [{LOGH:#x}]
  call dword ptr [0x1df4198]
  inc dword ptr [{LOGN:#x}]
lr_done:
  popad
  ret
'''
        caves+=f'''
rectlog:
  pushad
  cmp dword ptr [eax+8], 120
  jl rl_done
  cmp dword ptr [eax+8], 400
  jg rl_done
  cmp dword ptr [{LOGN:#x}], 3000
  jae rl_done
  mov ecx, dword ptr [esp+0x20]
  xor ecx, dword ptr [eax]
  xor ecx, dword ptr [eax+8]
  rol ecx, 7
  xor ecx, dword ptr [eax+4]
  xor ecx, dword ptr [eax+0xc]
  xor edx, edx
rl_s:
  cmp dword ptr [{S+0x3eb00:#x}+edx*4], ecx
  je rl_done
  inc edx
  cmp edx, 64
  jb rl_s
  mov edx, dword ptr [{S+0x3eafc:#x}]
  mov dword ptr [{S+0x3eb00:#x}+edx*4], ecx
  inc edx
  and edx, 63
  mov dword ptr [{S+0x3eafc:#x}], edx
  cmp dword ptr [{LOGH:#x}], 0
  jne rl_w
  push eax
  push 0
  push 0x80
  push 2
  push 0
  push 1
  push 0x40000000
  push {LOGNAME:#x}
  call dword ptr [0x1df418c]
  mov dword ptr [{LOGH:#x}], eax
  pop eax
rl_w:
  push dword ptr [esp+0x28]
  push dword ptr [eax+0xc]
  push dword ptr [eax+8]
  push dword ptr [eax+4]
  push dword ptr [eax]
  mov ecx, ebp
  sub ecx, esp
  cmp ecx, 0x100000
  jae rl_nof
  mov ecx, dword ptr [ebp+4]
  jmp rl_f
rl_nof:
  xor ecx, ecx
rl_f:
  push ecx
  push dword ptr [esp+0x38]
  push {S+0x3ea00:#x}
  push {BUF:#x}
  call dword ptr [0x1df4378]
  add esp, 0x24
  push 0
  push {WRIT:#x}
  push eax
  push {BUF:#x}
  push dword ptr [{LOGH:#x}]
  call dword ptr [0x1df4198]
  inc dword ptr [{LOGN:#x}]
rl_done:
  popad
  push ebp
  mov ebp, esp
  sub esp, 0x1c
  jmp 0x1d74a56
bdlog:
  pushad
  cmp dword ptr [{LOGH:#x}], 0
  jne bl_w
  push 0
  push 0x80
  push 2
  push 0
  push 1
  push 0x40000000
  push {LOGNAME:#x}
  call dword ptr [0x1df418c]
  mov dword ptr [{LOGH:#x}], eax
bl_w:
  push dword ptr [ebp-0x18]
  push dword ptr [ebx+0x5ec]
  push dword ptr [ebx+0x5e8]
  push dword ptr [ebx+0x5e4]
  push dword ptr [ebx+0x5e0]
  push dword ptr [ebp-0x1c]
  push dword ptr [ebp-0x20]
  push dword ptr [ebp-0x24]
  push dword ptr [ebp-0x28]
  push dword ptr [ebp-0x2c]
  push dword ptr [ebp-0x30]
  push dword ptr [ebp-0x34]
  push dword ptr [ebp-0x38]
  push {S+0x3ea40:#x}
  push {BUF:#x}
  call dword ptr [0x1df4378]
  add esp, 0x3c
  push 0
  push {WRIT:#x}
  push eax
  push {BUF:#x}
  push dword ptr [{LOGH:#x}]
  call dword ptr [0x1df4198]
  popad
  jmp 0x7231b0
bltlog:
  pushad
  mov ecx, dword ptr [esp+0x20]
  cmp dword ptr [eax+0xc], 76
  jl bt_done
  cmp dword ptr [eax+0xc], 90
  jg bt_done
  cmp dword ptr [eax+0x10], 22
  jl bt_done
  cmp dword ptr [eax+0x10], 32
  jg bt_done
  cmp dword ptr [{LOGN:#x}], 3000
  jae bt_done
  xor ecx, dword ptr [eax+4]
  rol ecx, 5
  xor ecx, dword ptr [eax+0xc]
  rol ecx, 7
  xor ecx, dword ptr [eax+8]
  rol ecx, 3
  xor ecx, dword ptr [eax+0x10]
  xor edx, edx
bt_s:
  cmp dword ptr [{S+0x3eb00:#x}+edx*4], ecx
  je bt_done
  inc edx
  cmp edx, 64
  jb bt_s
  mov edx, dword ptr [{S+0x3eafc:#x}]
  mov dword ptr [{S+0x3eb00:#x}+edx*4], ecx
  inc edx
  and edx, 63
  mov dword ptr [{S+0x3eafc:#x}], edx
  cmp dword ptr [{LOGH:#x}], 0
  jne bt_w
  push eax
  push 0
  push 0x80
  push 2
  push 0
  push 1
  push 0x40000000
  push {LOGNAME:#x}
  call dword ptr [0x1df418c]
  mov dword ptr [{LOGH:#x}], eax
  pop eax
bt_w:
  push dword ptr [ebp+4]
  push dword ptr [eax+0x1c]
  push dword ptr [eax+0x18]
  push dword ptr [eax+0x14]
  push dword ptr [eax+0x10]
  push dword ptr [eax+0xc]
  push dword ptr [eax+8]
  push dword ptr [eax+4]
  push dword ptr [esp+0x40]
  push {S+0x3eac0:#x}
  push {BUF:#x}
  call dword ptr [0x1df4378]
  add esp, 0x2c
  push 0
  push {WRIT:#x}
  push eax
  push {BUF:#x}
  push dword ptr [{LOGH:#x}]
  call dword ptr [0x1df4198]
  inc dword ptr [{LOGN:#x}]
bt_done:
  popad
  push ebp
  mov ebp, esp
  mov ecx, dword ptr [eax]
  sub esp, 8
  jmp 0x1d74c58
edlog:
  pushad
  cmp dword ptr [{LOGN:#x}], 3000
  jae ed_done
  mov ebx, dword ptr [esp+0x20]
  xor ebx, dword ptr [eax+8]
  rol ebx, 9
  xor ebx, dword ptr [ecx+8]
  rol ebx, 5
  xor ebx, dword ptr [eax]
  xor ebx, dword ptr [ecx+0xc]
  xor edx, edx
ed_s:
  cmp dword ptr [{S+0x3eb00:#x}+edx*4], ebx
  je ed_done
  inc edx
  cmp edx, 64
  jb ed_s
  mov edx, dword ptr [{S+0x3eafc:#x}]
  mov dword ptr [{S+0x3eb00:#x}+edx*4], ebx
  inc edx
  and edx, 63
  mov dword ptr [{S+0x3eafc:#x}], edx
  cmp dword ptr [{LOGH:#x}], 0
  jne ed_w
  push eax
  push ecx
  push 0
  push 0x80
  push 2
  push 0
  push 1
  push 0x40000000
  push {LOGNAME:#x}
  call dword ptr [0x1df418c]
  mov dword ptr [{LOGH:#x}], eax
  pop ecx
  pop eax
ed_w:
  push dword ptr [esp+0x28]
  push dword ptr [esp+0x28]
  push dword ptr [ecx+0xc]
  push dword ptr [ecx+8]
  push dword ptr [ecx+4]
  push dword ptr [ecx]
  push dword ptr [eax+0xc]
  push dword ptr [eax+8]
  push dword ptr [eax+4]
  push dword ptr [eax]
  push dword ptr [esp+0x48]
  push {S+0x3e9c0:#x}
  push {BUF:#x}
  call dword ptr [0x1df4378]
  add esp, 0x34
  push 0
  push {WRIT:#x}
  push eax
  push {BUF:#x}
  push dword ptr [{LOGH:#x}]
  call dword ptr [0x1df4198]
  inc dword ptr [{LOGN:#x}]
ed_done:
  popad
  push ebp
  mov ebp, esp
  mov edx, dword ptr [ebp+0xc]
  jmp 0x1d74ed6
b7log:
  pushad
  cmp dword ptr [eax+8], 76
  jl b7_done
  cmp dword ptr [eax+8], 90
  jg b7_done
  cmp dword ptr [eax+0xc], 22
  jl b7_done
  cmp dword ptr [eax+0xc], 32
  jg b7_done
  cmp dword ptr [{LOGN:#x}], 3000
  jae b7_done
  mov ebx, dword ptr [esp+0x20]
  xor ebx, dword ptr [ecx]
  rol ebx, 7
  xor ebx, dword ptr [ecx+4]
  xor edx, edx
b7_s:
  cmp dword ptr [{S+0x3eb00:#x}+edx*4], ebx
  je b7_done
  inc edx
  cmp edx, 64
  jb b7_s
  mov edx, dword ptr [{S+0x3eafc:#x}]
  mov dword ptr [{S+0x3eb00:#x}+edx*4], ebx
  inc edx
  and edx, 63
  mov dword ptr [{S+0x3eafc:#x}], edx
  cmp dword ptr [{LOGH:#x}], 0
  jne b7_w
  push eax
  push ecx
  push 0
  push 0x80
  push 2
  push 0
  push 1
  push 0x40000000
  push {LOGNAME:#x}
  call dword ptr [0x1df418c]
  mov dword ptr [{LOGH:#x}], eax
  pop ecx
  pop eax
b7_w:
  push dword ptr [eax+0xc]
  push dword ptr [eax+8]
  push dword ptr [eax+4]
  push dword ptr [eax]
  push dword ptr [ecx+0xc]
  push dword ptr [ecx+8]
  push dword ptr [ecx+4]
  push dword ptr [ecx]
  push dword ptr [esp+0x40]
  push {S+0x3e980:#x}
  push {BUF:#x}
  call dword ptr [0x1df4378]
  add esp, 0x2c
  push 0
  push {WRIT:#x}
  push eax
  push {BUF:#x}
  push dword ptr [{LOGH:#x}]
  call dword ptr [0x1df4198]
  inc dword ptr [{LOGN:#x}]
b7_done:
  popad
  push ebp
  mov ebp, esp
  sub esp, 0x44
  jmp 0x7231b6
sprlog:
  pushad
  mov eax, dword ptr [esp+0x30]
  test eax, eax
  jz sl_done
  cmp dword ptr [eax+8], 120
  jl sl_done
  cmp dword ptr [eax+8], 400
  jg sl_done
  cmp dword ptr [{LOGN:#x}], 3000
  jae sl_done
  mov ecx, dword ptr [esp+0x20]
  xor ecx, dword ptr [esp+0x24]
  rol ecx, 5
  xor ecx, dword ptr [eax]
  xor ecx, dword ptr [eax+8]
  rol ecx, 7
  xor ecx, dword ptr [eax+4]
  xor edx, edx
sl_s:
  cmp dword ptr [{S+0x3eb00:#x}+edx*4], ecx
  je sl_done
  inc edx
  cmp edx, 64
  jb sl_s
  mov edx, dword ptr [{S+0x3eafc:#x}]
  mov dword ptr [{S+0x3eb00:#x}+edx*4], ecx
  inc edx
  and edx, 63
  mov dword ptr [{S+0x3eafc:#x}], edx
  cmp dword ptr [{LOGH:#x}], 0
  jne sl_w
  push eax
  push 0
  push 0x80
  push 2
  push 0
  push 1
  push 0x40000000
  push {LOGNAME:#x}
  call dword ptr [0x1df418c]
  mov dword ptr [{LOGH:#x}], eax
  pop eax
sl_w:
  push dword ptr [eax+0xc]
  push dword ptr [eax+8]
  push dword ptr [eax+4]
  push dword ptr [eax]
  push dword ptr [esp+0x38]
  push dword ptr [esp+0x38]
  push dword ptr [esp+0x38]
  push {S+0x3ea80:#x}
  push {BUF:#x}
  call dword ptr [0x1df4378]
  add esp, 0x24
  push 0
  push {WRIT:#x}
  push eax
  push {BUF:#x}
  push dword ptr [{LOGH:#x}]
  call dword ptr [0x1df4198]
  inc dword ptr [{LOGN:#x}]
sl_done:
  popad
  push ebp
  mov ebp, esp
  sub esp, 0xf0
  jmp 0x724da9
'''
        patch(e,FMT,b'%08X %08X %08X %08X %08X %08X w=%d h=%d bx=%d cx=%d wrap=%d mode=%d anc=%d |%.80s\r\n\0')
        patch(e,S+0x3ea40,b'BD A=%d,%d,%d,%d B=%d,%d,%d,%d R=%d,%d,%d,%d sw=%d\r\n\0')
        patch(e,S+0x3e980,b'B7 %08X d=%d,%d,%d,%d s=%d,%d,%d,%d\r\n\0')
        patch(e,S+0x3e9c0,b'ED %08X A=%d,%d,%d,%d C=%d,%d,%d,%d p=%08X,%08X\r\n\0')
        patch(e,S+0x3eac0,b'BLT %08X d=%d,%d %dx%d s=%d,%d %dx%X\r\n\0')
        patch(e,S+0x3ea80,b'SPR %08X id=%d-%d x=%d y=%d w=%d h=%d\r\n\0')
        patch(e,S+0x3ea00,b'RECT %08X %08X x=%d y=%d w=%d h=%d c=%08X\r\n\0'); patch(e,LOGNAME,b'D:\\SteamLibrary\\steamapps\\common\\San12WPK\\RTK12_textlog.txt\0')
    caves+=f'''
onamekey:
  push ecx
  push edx
  push eax
  call 0x56dc00
  add esp, 4
  mov ecx, eax
  call expand
  pop edx
  pop ecx
  ret
gc_ofrc_a:
  push ebp
  mov ebp, esp
  push esi
  mov eax, dword ptr [ebp+8]
  push dword ptr [eax]
  call {GCG['ofrc']:#x}
  add esp, 4
  mov ecx, eax
  call expand
  mov esi, eax
  mov eax, dword ptr [ebp+0xc]
  push dword ptr [eax]
  call {GCG['ofrc']:#x}
  add esp, 4
  mov ecx, eax
  call expand
  push eax
  push esi
  call dword ptr [0x1df4124]
  pop esi
  pop ebp
  ret
gc_ofrc_d:
  push ebp
  mov ebp, esp
  push esi
  mov eax, dword ptr [ebp+8]
  push dword ptr [eax]
  call {GCG['ofrc']:#x}
  add esp, 4
  mov ecx, eax
  call expand
  mov esi, eax
  mov eax, dword ptr [ebp+0xc]
  push dword ptr [eax]
  call {GCG['ofrc']:#x}
  add esp, 4
  mov ecx, eax
  call expand
  push esi
  push eax
  call dword ptr [0x1df4124]
  pop esi
  pop ebp
  ret
gc_ocity_a:
  push ebp
  mov ebp, esp
  push esi
  mov eax, dword ptr [ebp+8]
  push dword ptr [eax]
  call {GCG['ocity']:#x}
  add esp, 4
  mov ecx, eax
  call expand
  mov esi, eax
  mov eax, dword ptr [ebp+0xc]
  push dword ptr [eax]
  call {GCG['ocity']:#x}
  add esp, 4
  mov ecx, eax
  call expand
  push eax
  push esi
  call dword ptr [0x1df4124]
  pop esi
  pop ebp
  ret
gc_ocity_d:
  push ebp
  mov ebp, esp
  push esi
  mov eax, dword ptr [ebp+8]
  push dword ptr [eax]
  call {GCG['ocity']:#x}
  add esp, 4
  mov ecx, eax
  call expand
  mov esi, eax
  mov eax, dword ptr [ebp+0xc]
  push dword ptr [eax]
  call {GCG['ocity']:#x}
  add esp, 4
  mov ecx, eax
  call expand
  push esi
  push eax
  call dword ptr [0x1df4124]
  pop esi
  pop ebp
  ret
gc_ifrc_a:
  push ebp
  mov ebp, esp
  push esi
  mov eax, dword ptr [ebp+8]
  push dword ptr [eax]
  call {GCG['ifrc']:#x}
  add esp, 4
  mov ecx, eax
  call expand
  mov esi, eax
  mov eax, dword ptr [ebp+0xc]
  push dword ptr [eax]
  call {GCG['ifrc']:#x}
  add esp, 4
  mov ecx, eax
  call expand
  push eax
  push esi
  call dword ptr [0x1df4124]
  pop esi
  pop ebp
  ret
gc_ifrc_d:
  push ebp
  mov ebp, esp
  push esi
  mov eax, dword ptr [ebp+8]
  push dword ptr [eax]
  call {GCG['ifrc']:#x}
  add esp, 4
  mov ecx, eax
  call expand
  mov esi, eax
  mov eax, dword ptr [ebp+0xc]
  push dword ptr [eax]
  call {GCG['ifrc']:#x}
  add esp, 4
  mov ecx, eax
  call expand
  push esi
  push eax
  call dword ptr [0x1df4124]
  pop esi
  pop ebp
  ret
gc_iown_a:
  push ebp
  mov ebp, esp
  push esi
  mov eax, dword ptr [ebp+8]
  push dword ptr [eax]
  call {GCG['iown']:#x}
  add esp, 4
  mov ecx, eax
  call expand
  mov esi, eax
  mov eax, dword ptr [ebp+0xc]
  push dword ptr [eax]
  call {GCG['iown']:#x}
  add esp, 4
  mov ecx, eax
  call expand
  push eax
  push esi
  call dword ptr [0x1df4124]
  pop esi
  pop ebp
  ret
gc_iown_d:
  push ebp
  mov ebp, esp
  push esi
  mov eax, dword ptr [ebp+8]
  push dword ptr [eax]
  call {GCG['iown']:#x}
  add esp, 4
  mov ecx, eax
  call expand
  mov esi, eax
  mov eax, dword ptr [ebp+0xc]
  push dword ptr [eax]
  call {GCG['iown']:#x}
  add esp, 4
  mov ecx, eax
  call expand
  push esi
  push eax
  call dword ptr [0x1df4124]
  pop esi
  pop ebp
  ret
icmp:
  push ebp
  mov ebp, esp
  push esi
  mov eax, dword ptr [ebp+8]
  push dword ptr [eax]
  call 0x56bb00
  add esp, 4
  mov ecx, eax
  call expand
  mov esi, eax
  mov eax, dword ptr [ebp+0xc]
  push dword ptr [eax]
  call 0x56bb00
  add esp, 4
  mov ecx, eax
  call expand
  push eax
  push esi
  call dword ptr [0x1df4124]
  pop esi
  pop ebp
  ret
bdrop:
  mov dword ptr [ebp-0x38], edi
  mov dword ptr [ebp-0x34], edi
  mov eax, dword ptr [ebp-0x18]
  mov dword ptr [ebp-0x30], eax
  jmp 0x541aa2
bdblit:
  mov dword ptr [ebp-0x38], 0
  mov edx, dword ptr [ebp-0x24]
  mov dword ptr [ebp-0x34], edx
  mov dword ptr [ebp-0x30], edi
  mov dword ptr [ebp-0x20], edi
  mov dword ptr [ebp-0x24], 0
  xor eax, eax
  push 0
  jmp 0x541b18
blitrow:
  add esi, dword ptr [esp+0x18]
  mov eax, dword ptr [ebp+8]
  mov eax, dword ptr [eax+8]
  inc eax
  shr eax, 1
  sub eax, dword ptr [esp+0x14]
  jle br_n
  add edi, eax
br_n:
  dec dword ptr [esp+0x10]
  jmp 0x1d78ac3
topbar:
  mov dword ptr [0x371407e8], 301
  mov dword ptr [0x37140800], 44
  mov dword ptr [0x37140808], 371
  mov dword ptr [0x37140840], 80
  mov dword ptr [0x37140848], 661
  mov eax, 0x372ff28
  jmp 0x703f56
cpframe:
  push ebp
  mov ebp, esp
  sub esp, 0x20
  push esi
  push edi
  mov esi, eax
  mov edi, ecx
  mov eax, dword ptr [esi]
  mov dword ptr [ebp-0x20], eax
  mov eax, dword ptr [esi+4]
  mov dword ptr [ebp-0x1c], eax
  mov dword ptr [ebp-0x18], 168
  mov eax, dword ptr [esi+0xc]
  mov dword ptr [ebp-0x14], eax
  mov eax, dword ptr [edi]
  mov dword ptr [ebp-0x10], eax
  mov eax, dword ptr [edi+4]
  mov dword ptr [ebp-0xc], eax
  mov dword ptr [ebp-8], 168
  mov eax, dword ptr [edi+0xc]
  mov dword ptr [ebp-4], eax
  push dword ptr [ebp+0xc]
  push dword ptr [ebp+8]
  lea eax, [ebp-0x20]
  lea ecx, [ebp-0x10]
  call 0x1d74ed0
  push ebx
  xor ebx, ebx
cpf_mid:
  mov eax, dword ptr [esi]
  add eax, 168
  add eax, ebx
  mov dword ptr [ebp-0x20], eax
  mov dword ptr [ebp-0x18], 2
  mov eax, dword ptr [edi]
  add eax, 168
  mov dword ptr [ebp-0x10], eax
  mov dword ptr [ebp-8], 2
  push dword ptr [ebp+0xc]
  push dword ptr [ebp+8]
  lea eax, [ebp-0x20]
  lea ecx, [ebp-0x10]
  call 0x1d74ed0
  add ebx, 1
  cmp ebx, 80
  jb cpf_mid
  pop ebx
  mov eax, dword ptr [esi]
  add eax, 248
  mov dword ptr [ebp-0x20], eax
  mov eax, dword ptr [esi+8]
  sub eax, 168
  mov dword ptr [ebp-0x18], eax
  mov eax, dword ptr [edi]
  add eax, 168
  mov dword ptr [ebp-0x10], eax
  mov eax, dword ptr [edi+8]
  sub eax, 168
  mov dword ptr [ebp-8], eax
  push dword ptr [ebp+0xc]
  push dword ptr [ebp+8]
  lea eax, [ebp-0x20]
  lea ecx, [ebp-0x10]
  call 0x1d74ed0
  mov eax, dword ptr [esi]
  add eax, 248
  mov dword ptr [ebp-0x20], eax
  mov eax, dword ptr [esi+8]
  sub eax, 168
  mov dword ptr [ebp-0x18], eax
  mov eax, dword ptr [edi]
  add eax, 168
  mov dword ptr [ebp-0x10], eax
  mov eax, dword ptr [edi+8]
  sub eax, 168
  mov dword ptr [ebp-8], eax
  push dword ptr [ebp+0xc]
  push dword ptr [ebp+8]
  lea eax, [ebp-0x20]
  lea ecx, [ebp-0x10]
  call 0x1d74ed0
  push ebx
  xor ebx, ebx
cpf_box:
  mov eax, dword ptr [esi]
  add eax, 64
  add eax, ebx
  mov dword ptr [ebp-0x20], eax
  mov eax, dword ptr [esi+4]
  add eax, 10
  mov dword ptr [ebp-0x1c], eax
  mov dword ptr [ebp-0x18], 2
  mov dword ptr [ebp-0x14], 26
  mov eax, dword ptr [edi]
  add eax, 60
  mov dword ptr [ebp-0x10], eax
  mov eax, dword ptr [edi+4]
  add eax, 10
  mov dword ptr [ebp-0xc], eax
  mov dword ptr [ebp-8], 2
  mov dword ptr [ebp-4], 26
  cmp ebx, 50
  jb cpf_box1
  mov eax, dword ptr [edi]
  add eax, 64
  mov dword ptr [ebp-0x10], eax
cpf_box1:
  push dword ptr [ebp+0xc]
  push dword ptr [ebp+8]
  lea eax, [ebp-0x20]
  lea ecx, [ebp-0x10]
  call 0x1d74ed0
  add ebx, 1
  cmp ebx, 51
  jb cpf_box
  pop ebx
  pop edi
  pop esi
  mov esp, ebp
  pop ebp
  ret 8
btnstretch:
  cmp dword ptr [ebx+0x1c], 124
  jne bs_go
  cmp dword ptr [ebx+0xc], 84
  jne bs_go
  mov dword ptr [ebx+0x3c], 1
bs_go:
  mov eax, ebx
  call 0x1d74c50
  jmp 0x1d7b7ef
citypanel:
  mov dword ptr [0x37141ad0], 160
  mov dword ptr [0x37141ae0], 160
  mov dword ptr [0x37141af0], 160
  mov dword ptr [0x37141b00], 160
  mov dword ptr [0x37141b10], 160
  mov dword ptr [0x37141b20], 160
  mov dword ptr [0x37141b30], 160
  mov dword ptr [0x37141b40], 160
  mov dword ptr [0x37141bf0], 160
  mov dword ptr [0x37141c00], 160
  mov dword ptr [0x37141c10], 160
  mov dword ptr [0x37141c20], 160
  mov dword ptr [0x37141c30], 160
  mov dword ptr [0x37141c40], 160
  mov dword ptr [0x37141c50], 160
  mov dword ptr [0x37141c60], 160
  mov dword ptr [0x37141c70], 160
  mov dword ptr [0x37141a80], 88
  mov dword ptr [0x37141a28], 122
  mov dword ptr [0x37141a30], 66
  mov dword ptr [0x37141a38], 192
  mov dword ptr [0x37141a40], 66
  mov dword ptr [0x37141b48], 183
  mov dword ptr [0x37141b58], 183
  mov dword ptr [0x37141b68], 183
  mov dword ptr [0x37141b78], 173
  mov dword ptr [0x37141b88], 213
  mov dword ptr [0x37141b98], 213
  mov dword ptr [0x37141ba8], 139
  mov dword ptr [0x37141bb8], 213
  mov dword ptr [0x37141bc8], 173
  mov dword ptr [0x37141bd8], 173
  mov dword ptr [0x37141c78], 183
  mov dword ptr [0x37141c88], 183
  mov dword ptr [0x37141c98], 223
  mov dword ptr [0x37141ca8], 223
  mov dword ptr [0x37141cb8], 173
  mov dword ptr [0x37141cc8], 173
  mov dword ptr [0x37141cd8], 173
  mov dword ptr [0x37141ce8], 173
  mov dword ptr [0x37141cf8], 173
  call 0x5919f0
  jmp 0x705396
'''
    DT=S+0x3f000   # date strings: formats, month-name pointer tables, names
    MS=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec']
    ML=['January','February','March','April','May','June','July','August','September','October','November','December']
    blob=bytearray(b''.join(f.ljust(0x10,b'\0') for f in (b'%d AD, %s\n%s',b'%d AD, %s  %s',b'%d BC, %s  %s',b'')))  # 0x00 btn, 0x10 AD, 0x20 BC
    assert len(blob)==0x40
    tabs=bytearray(4*25); txt=bytearray()
    base=DT+0x40+len(tabs)
    for i,n in enumerate(MS+ML+['?']):
        struct.pack_into('<I',tabs,4*i,base+len(txt)); txt+=n.encode()+b'\0'
    patch(e,DT,bytes(blob+tabs+txt))
    MST=DT+0x40; MLT=DT+0x40+48; MQ=DT+0x40+96
    caves+=f'''
dbtn:
  mov dword ptr [esp+8], {DT:#x}
  mov ecx, {MST:#x}
  jmp dcom
dhdr:
  mov edx, dword ptr [esp+8]
  mov dword ptr [esp+8], {DT+0x10:#x}
  cmp byte ptr [edx], 0x25
  jne dh_ad
  mov dword ptr [esp+8], {DT+0x20:#x}
dh_ad:
  mov ecx, {MLT:#x}
dcom:
  mov eax, dword ptr [esp+0x10]
  dec eax
  cmp eax, 11
  ja d_bad
  mov eax, dword ptr [ecx+eax*4]
  jmp d_set
d_bad:
  mov eax, dword ptr [{MQ:#x}]
d_set:
  mov dword ptr [esp+0x10], eax
  jmp 0x1d82d20
'''
    # gambit cards: description wraps onto a second line; long names start at the left edge instead of spilling out
    caves+=f'''
biocopy:
  mov eax, dword ptr [esp+4]
  test eax, eax
  je 0x64bb40
  cmp byte ptr [eax], 0x80
  jae 0x64bb40
  push esi
  push ecx
  mov esi, eax
  xor eax, eax
bc_l:
  mov dl, byte ptr [esi+eax]
  mov byte ptr [ecx+eax], dl
  test dl, dl
  je bc_e
  inc eax
  cmp eax, 0x420
  jb bc_l
  mov byte ptr [ecx+eax], 0
bc_e:
  pop ecx
  pop esi
  ret
biodraw:
  mov dword ptr [{FW:#x}], 1
  pop dword ptr [{FWRET:#x}]
  call 0x1d78400
  push dword ptr [{FWRET:#x}]
  mov dword ptr [{FW:#x}], 0
  ret
carddesc:
  mov dword ptr [{FW:#x}], 1
  pop dword ptr [{FWRET:#x}]
  call 0x1d783b0
  push dword ptr [{FWRET:#x}]
  mov dword ptr [{FW:#x}], 0
  ret
cardname:
  mov eax, dword ptr [esp+0x28]
  sub eax, ecx
  jge cn_ok
  xor eax, eax
cn_ok:
  cdq
  sub eax, edx
  sar eax, 1
  add eax, dword ptr [esp+0x20]
  jmp 0x62fc71
'''
    # list screens: width = screen - 198 (edx = left panel width); with the 252-px gambit card deck (Use Gambit,
    # Stratagem Record) the deck x = (198 - 252)/2 was negative -> 80 px narrower, list and deck 40 px further right
    caves+='''
lstw:
  lea ecx, [eax-0xc6]
  cmp edx, 252
  jne lw_r
  sub ecx, 80
lw_r:
  ret
'''
    # event results title: the game copies at most 20 bytes into the dialog object (+0x74, 21-byte field).
    # Store the title's string pointer in that field instead and draw from the pointer (empty if unset).
    caves+='''
evtitle:
  push 2
  mov eax, dword ptr [esi+0x74]
  test eax, eax
  jnz evt_ok
  lea eax, [esi+0x74]
evt_ok:
  push eax
  xor ebx, ebx
  jmp 0x5ff006
'''
    # pop-up label plates (0x72ee70: skill / gambit cells): text box = the plate (x+3, w-6), no wrap -> condensed to fit
    caves+='''
plate:
  mov eax, dword ptr [ebp+0x18]
  add eax, 3
  mov dword ptr [ebp-0x68], eax
  mov dword ptr [ebp-0x64], ebx
  mov dword ptr [ebp-0x48], ebx
  mov dword ptr [ebp-0x44], ebx
  mov dword ptr [ebp-0x58], ebx
  mov eax, dword ptr [ebp+0x20]
  sub eax, 6
  sar eax, 1
  push 2
  mov esi, edi
  call 0x1d78400
  jmp 0x72efce
'''
    # army screen: the city cell label reads "<city> Troops Left" (own label plate; the separate Troops Left text is emptied)
    OBUF=S+0x7f000; TLBUF=S+0x3fc00; TLFMT=S+0x3fbe0
    patch(e,TLFMT,b'%s '+encode('Troops Left')+b'\0')
    caves+=f'''
orig:
  call 0x5919f0
  mov dword ptr [esp+0x14], eax
  lea esi, [esp+0x38]
  mov edi, {OBUF:#x}
  mov ebx, dword ptr [esp+0x1c]
  call ojoin
  lea esi, [esp+0x2c]
  mov edi, {OBUF+0x80:#x}
  mov ebx, dword ptr [esp+0x18]
  call ojoin
  jmp 0x637578
ojoin:
  mov byte ptr [edi], 0
oj_next:
  test ebx, ebx
  jle oj_end
  mov eax, dword ptr [esi]
  mov ecx, dword ptr [esp+0x18]
  push ebx
  push esi
  push edi
  call 0x589a90
  pop edi
  pop esi
  pop ebx
  mov edx, dword ptr [eax+4]
  add edx, 4
oj_copy:
  mov al, byte ptr [edx]
  test al, al
  je oj_name
  mov byte ptr [edi], al
  inc edx
  inc edi
  jmp oj_copy
oj_name:
  add esi, 4
  dec ebx
  jle oj_end
  mov word ptr [edi], 0x202c
  add edi, 2
  jmp oj_next
oj_end:
  mov byte ptr [edi], 0
  ret
origA:
  mov eax, {OBUF:#x}
  jmp 0x536890
origB:
  mov eax, {OBUF+0x80:#x}
  jmp 0x536890
pwcalc:
  mov eax, dword ptr [ebx+0x118]
  cmp eax, 0x400
  jle pw_def
  cmp eax, 1400
  jg pw_def
  add eax, 160
  cmp eax, dword ptr [ebx+0x108]
  jle pw_ok
  mov eax, dword ptr [ebx+0x108]
pw_ok:
  cmp eax, 0x4a0
  jge pw_ret
pw_def:
  mov eax, 0x4a0
pw_ret:
  ret
pw1:
  push eax
  call pwcalc
  mov dword ptr [ebp-0x30], eax
  pop eax
  ret
pw2:
  call pwcalc
  cmp ecx, eax
  ret
pw3:
  call pwcalc
  neg eax
  add eax, ecx
  ret
pw4:
  call pwcalc
  mov edi, eax
  ret
tleft:
  push eax
  push ecx
  push {TLFMT:#x}
  push {TLBUF:#x}
  call dword ptr [0x1df4378]
  add esp, 12
  pop eax
  mov ecx, {TLBUF:#x}
  jmp 0x72e6b0
'''
    caves+=f'''
tabtxt:
  cmp edx, 104
  jne tt_go
  cmp dword ptr [esp+0x34], 48
  jne tt_go
  add eax, 8
  mov edx, 88
  push eax
  push ecx
  push edx
  push esi
  push edi
  mov dword ptr [esp+20+0xb0], 0
  lea edi, [ebx+0x158]
  xor esi, esi
  mov edx, 12
tt_l:
  movzx eax, byte ptr [edi]
  cmp eax, 0x20
  jb tt_d
  cmp eax, 0x7e
  ja tt_d
  push eax
  call cwidth
  add esp, 4
  add esi, eax
  inc edi
  jmp tt_l
tt_d:
  mov ecx, 1
  cmp esi, 88
  jle tt_s
  xor ecx, ecx
tt_s:
  lea esi, [esp+20+0x98]
  call 0x1d79050
  pop edi
  pop esi
  pop edx
  pop ecx
  pop eax
tt_go:
  mov dword ptr [esp+0xa8], edx
  jmp 0x5370a5
mexact:
  push ecx
  push edx
  push edi
  push ebp
  call expand
  mov edi, eax
  mov ebp, dword ptr [ebx]
  xor ecx, ecx
  push 0
mx_l:
  movzx eax, byte ptr [edi]
  test eax, eax
  jz mx_d
  cmp eax, 0x20
  jb mx_fb
  cmp eax, 0x7e
  ja mx_fb
  inc edi
  mov edx, ebp
  push eax
  call cwidth
  add dword ptr [esp+4], eax
  call nwidth
  add esp, 4
  add ecx, eax
  jmp mx_l
mx_d:
  pop edx
  mov eax, ecx
  mov ecx, dword ptr [esi+0x10]
  test ecx, ecx
  jle mx_r
  cmp eax, ecx
  jle mx_r
  mov eax, edx
  cmp eax, ecx
  jle mx_r
  mov eax, ecx
mx_r:
  pop ebp
  pop edi
  pop edx
  pop ecx
  ret
mx_fb:
  pop edx
  pop ebp
  pop edi
  pop edx
  pop ecx
  call 0x1d786a0
  mov ecx, dword ptr [esi+0x20]
  add ecx, dword ptr [ebx]
  imul eax, ecx
  ret
btnc:
  call expand
  push eax
bc_s:
  movzx edx, byte ptr [eax]
  test edx, edx
  jz bc_a
  cmp edx, 0x20
  jb bc_o
  cmp edx, 0x7e
  ja bc_o
  inc eax
  jmp bc_s
bc_o:
  pop ecx
  mov ecx, dword ptr [ebp+0xc]
  call 0x73bec0
  jmp 0x1d7820c
bc_a:
  pop ecx
  push ebx
  lea ebx, [ebp-0x18]
  call mexact
  pop ebx
  mov ecx, dword ptr [esi+4]
  jmp 0x1d7821a
ctag:
  push ebx
  push esi
  push eax
  push ecx
  mov esi, ecx
  mov dword ptr [esi+0x10], 84
  lea ebx, [esi+0x50]
  mov ecx, eax
  call mexact
  mov ecx, dword ptr [esp]
  mov edx, 84
  sub edx, eax
  jle ct_x
  sar edx, 1
  add dword ptr [ecx+0x28], edx
ct_x:
  pop ecx
  pop eax
  pop esi
  pop ebx
  jmp 0x1d77de0
facs:
  inc eax
  push eax
  add ecx, 4
  push ecx
  call expand
  cmp dword ptr [eax], 0x72636552
  jne fs_x
  lea ecx, [s_recr]
  mov dword ptr [esp], ecx
fs_x:
  jmp 0x5b454f
fcard:
  mov ecx, dword ptr [esp]
  mov dword ptr [esp+4], ecx
  add esp, 4
  mov edi, eax
  mov ecx, eax
  call expand
  cmp dword ptr [eax], 0x72636552
  jne fc_1
  lea edi, [s_recr]
fc_1:
  cmp dword ptr [eax], 0x72746150
  jne fc_2
  lea edi, [s_patr]
fc_2:
  ret
s_recr:
  .byte 0x52,0x65,0x63,0x72,0x75,0x69,0x74,0x69,0x6e,0x67,0
s_patr:
  .byte 0x50,0x61,0x74,0x72,0x6f,0x6c,0
cardtag:
  cmp dword ptr [ebp-8], 1
  je kt_o
  mov eax, dword ptr [ebp-0xc]
  cmp dword ptr [eax], 19
  ja kt_o
  add esp, 4
  mov ecx, dword ptr [eax]
  mov eax, dword ptr [ebp-0x30]
  call 0x599f60
  mov ecx, dword ptr [ebp-0xc]
  mov ecx, dword ptr [ecx]
  mov esi, dword ptr [ecx*4+0x1e75958]
  test eax, eax
  jz kt_g
  mov eax, dword ptr [ebp+8]
  mov eax, dword ptr [eax+0x124]
  cmp dword ptr [eax+4], 0
  je kt_g
  mov esi, dword ptr [ecx*4+0x1e75908]
kt_g:
  push esi
  push 0x61
  call 0x547840
  pop esi
  sub esp, 0x20
  mov eax, esp
  push eax
  call 0x547a90
  mov ecx, 1
  cmp dword ptr [ebp-0x48], 40
  jl kt_l
  mov ecx, 47
kt_l:
  mov dword ptr [esp+0x10], ecx
  mov dword ptr [esp+0x14], 92
  mov dword ptr [esp+0x18], 46
  mov dword ptr [esp+0x1c], 16
  mov ecx, esp
  lea edx, [esp+0x10]
  push 3
  push 0
  push 0xff
  push eax
  push dword ptr [ebp+0xc]
  mov eax, edx
  call 0x7231b0
  add esp, 0x34
  mov edi, 0x61
  call 0x547a40
  jmp 0x62f4ca
kt_o:
  jmp 0x1d78f10
mexB:
  call mexact
  mov ecx, eax
  ret
offget:
  cmp eax, 0x5db
  ja og_z
  push ebx
  lea ebx, [eax-0x47e]
  lea eax, [eax+eax*2]
  lea eax, [ecx+eax*4+4]
  cmp ebx, 150
  jae og_q
  push eax
  push edi
  push edx
  push ecx
  mov edi, dword ptr [eax+4]
  test edi, edi
  jz og_r
  shl ebx, 5
  add ebx, {ONT:#x}
  mov edx, 2
og_v:
  cmp dword ptr [ebx+8], 0
  je og_r
  xor ecx, ecx
og_c1:
  mov al, byte ptr [ebx+ecx]
  cmp al, byte ptr [edi+ecx+4]
  jne og_n
  test al, al
  je og_f
  inc ecx
  cmp ecx, 4
  jb og_c1
og_f:
  xor ecx, ecx
og_c2:
  mov al, byte ptr [ebx+ecx+4]
  cmp al, byte ptr [edi+ecx+9]
  jne og_n
  test al, al
  je og_w
  inc ecx
  cmp ecx, 4
  jb og_c2
og_w:
  mov ax, word ptr [ebx+8]
  mov word ptr [edi+4], ax
  mov byte ptr [edi+6], 0
  mov ax, word ptr [ebx+10]
  mov word ptr [edi+9], ax
  mov byte ptr [edi+11], 0
  jmp og_r
og_n:
  add ebx, 16
  dec edx
  jnz og_v
og_r:
  pop ecx
  pop edx
  pop edi
  pop eax
og_q:
  pop ebx
  ret
og_z:
  xor eax, eax
  ret
edw:
  push edx
  push edi
  movzx eax, byte ptr [ebx]
  mov ecx, 1
  lea edx, [eax-0x81]
  cmp edx, 0x1e
  jbe ew_2
  lea edx, [eax-0xe0]
  cmp edx, 0x1c
  jbe ew_2
  cmp eax, 0x20
  jb ew_h
  cmp eax, 0x7e
  ja ew_h
  mov edx, 10
  push eax
  cmp dword ptr [{EDC:#x}], 0
  jne ew_c
  call nwidth
  jmp ew_j
ew_c:
  call cwidth
ew_j:
  add esp, 4
  jmp ew_o
ew_h:
  mov eax, 10
  jmp ew_o
ew_2:
  cmp byte ptr [ebx+1], 0
  je ew_h
  mov ax, word ptr [ebx]
  mov word ptr [{EDT:#x}], ax
  mov byte ptr [{EDT:#x}+2], 0
  push ebx
  push esi
  mov ecx, {EDT:#x}
  call expand
  cmp eax, {EDT:#x}
  je ew_d
  mov edi, eax
  xor esi, esi
ew_l:
  movzx eax, byte ptr [edi]
  cmp eax, 0x20
  jb ew_e
  cmp eax, 0x7e
  ja ew_d
  mov edx, 10
  push eax
  call nwidth
  add esp, 4
  add esi, eax
  inc edi
  jmp ew_l
ew_e:
  mov eax, esi
  jmp ew_x
ew_d:
  mov eax, 10
  add eax, eax
ew_x:
  pop esi
  pop ebx
  mov ecx, 2
ew_o:
  pop edi
  pop edx
  ret
edlay:
  pushad
  mov dword ptr [{EDSTOP:#x}], edx
  mov dword ptr [{EDC:#x}], 0
  mov dword ptr [{EDPX:#x}], 0
  mov dword ptr [{EDPY:#x}], 0
  mov ebx, dword ptr [0x3722830]
  mov edi, {EDBUF:#x}
  xor esi, esi
  xor ebp, ebp
  cmp dword ptr [0x372285c], 0
  jne el_l
el_s:
  cmp byte ptr [ebx], 0
  je el_s2
  call edw
  add esi, eax
  add ebx, ecx
  jmp el_s
el_s2:
  cmp esi, dword ptr [0x3722854]
  jle el_s3
  mov dword ptr [{EDC:#x}], 1
el_s3:
  mov ebx, dword ptr [0x3722830]
  xor esi, esi
el_l:
  mov eax, ebx
  sub eax, dword ptr [0x3722830]
  cmp eax, dword ptr [{EDSTOP:#x}]
  jne el_n1
  mov dword ptr [{EDPX:#x}], esi
  mov dword ptr [{EDPY:#x}], ebp
el_n1:
  movzx eax, byte ptr [ebx]
  test eax, eax
  jz el_done
  cmp dword ptr [0x372285c], 0
  je el_put
  cmp eax, 0x20
  jne el_w
  call edw
  add eax, esi
  cmp eax, dword ptr [0x3722854]
  jle el_put
  inc ebx
  jmp el_l
el_w:
  cmp ebx, dword ptr [0x3722830]
  je el_c
  cmp byte ptr [ebx-1], 0x20
  jne el_c
  push ebx
  mov edx, esi
el_ww:
  movzx eax, byte ptr [ebx]
  cmp eax, 0x20
  jbe el_we
  call edw
  add edx, eax
  add ebx, ecx
  jmp el_ww
el_we:
  pop ebx
  cmp edx, dword ptr [0x3722854]
  jle el_c
  test esi, esi
  jz el_c
  jmp el_nl
el_c:
  call edw
  add eax, esi
  cmp eax, dword ptr [0x3722854]
  jle el_put
  test esi, esi
  jz el_put
el_nl:
  mov byte ptr [edi], 0xa
  inc edi
  xor esi, esi
  inc ebp
  mov eax, ebx
  sub eax, dword ptr [0x3722830]
  cmp eax, dword ptr [{EDSTOP:#x}]
  jne el_put
  mov dword ptr [{EDPX:#x}], esi
  mov dword ptr [{EDPY:#x}], ebp
el_put:
  call edw
  add esi, eax
el_cp:
  mov al, byte ptr [ebx]
  mov byte ptr [edi], al
  inc ebx
  inc edi
  dec ecx
  jnz el_cp
  jmp el_l
el_done:
  mov byte ptr [edi], 0
  popad
  ret
edcar:
  mov edx, dword ptr [0x3722828]
  call edlay
  mov eax, dword ptr [{EDPX:#x}]
  add eax, dword ptr [0x3722838]
  mov ecx, dword ptr [0x3722824]
  add ecx, 4
  imul ecx, dword ptr [{EDPY:#x}]
  add ecx, dword ptr [0x372283c]
  jmp 0x53b779
edtxt:
  push edx
  mov edx, 0x7fffffff
  call edlay
  pop edx
  mov eax, dword ptr [0x3722830]
  cmp dword ptr [0x372285c], 0
  je et_r
  mov eax, {EDBUF:#x}
et_r:
  ret
cdframe:
  push ebp
  mov ebp, esp
  sub esp, 0x24
  push esi
  push edi
  push ebx
  mov esi, eax
  mov edi, ecx
  xor eax, eax
  xor edx, edx
  mov ecx, 40
  call cd_sl
  xor ebx, ebx
cd_l1:
  lea eax, [ebx+40]
  mov edx, 40
  mov ecx, 2
  call cd_sl
  add ebx, 2
  cmp ebx, 40
  jb cd_l1
  mov eax, 80
  mov edx, 40
  mov ecx, 110
  call cd_sl
  xor ebx, ebx
cd_l2:
  lea eax, [ebx+190]
  mov edx, 150
  mov ecx, 2
  call cd_sl
  add ebx, 2
  cmp ebx, 40
  jb cd_l2
  mov eax, 230
  mov edx, 150
  mov ecx, 38
  call cd_sl
  pop ebx
  pop edi
  pop esi
  mov esp, ebp
  pop ebp
  ret
cd_sl:
  add eax, dword ptr [esi]
  mov dword ptr [ebp-0x20], eax
  mov eax, dword ptr [esi+4]
  mov dword ptr [ebp-0x1c], eax
  mov dword ptr [ebp-0x18], ecx
  mov eax, dword ptr [esi+0xc]
  mov dword ptr [ebp-0x14], eax
  add edx, dword ptr [edi]
  mov dword ptr [ebp-0x10], edx
  mov eax, dword ptr [edi+4]
  mov dword ptr [ebp-0xc], eax
  mov dword ptr [ebp-8], ecx
  mov eax, dword ptr [edi+0xc]
  mov dword ptr [ebp-4], eax
  push dword ptr [ebp+0x18]
  push dword ptr [ebp+0x14]
  push dword ptr [ebp+0x10]
  push dword ptr [ebp+0xc]
  push dword ptr [ebp+8]
  lea eax, [ebp-0x20]
  lea ecx, [ebp-0x10]
  call 0x7231b0
  add esp, 0x14
  ret
'''
    # test79: glossary - real glyph widths for link positions; old -> new entry index for the help buttons
    GLX=S+0x72000
    caves+=f'''
gladv:
  mov eax, dword ptr [esp+0x10]
  movzx eax, byte ptr [eax-1]
  cmp eax, 0x20
  jb ga_h
  cmp eax, 0x7e
  ja ga_h
  push edx
  mov edx, 10
  push eax
  call nwidth
  add esp, 4
  pop edx
  ret
ga_h:
  lea eax, [edi+edi*4]
  add eax, eax
  ret
glidx:
  push edi
  mov edi, eax
  cmp edi, {0x224}
  ja gi_r
  movzx edi, word ptr [{GLX:#x}+edi*2]
gi_r:
  mov eax, esi
  jmp 0x612a15
'''
    # test80: officer detail screen (captives, employment): gambit names without " Plan" (five cells of 98 px)
    GSB=S+0x72500
    caves+=f'''
gshort:
  mov ecx, dword ptr [eax+4]
  add ecx, 4
  cmp ebx, 8
  jae gs_r
  push esi
  push edx
  mov esi, ebx
  shl esi, 5
  add esi, {GSB:#x}
  xor edx, edx
gs_l:
  mov al, byte ptr [ecx+edx]
  mov byte ptr [esi+edx], al
  test al, al
  jz gs_e
  inc edx
  cmp edx, 31
  jb gs_l
  jmp gs_x
gs_e:
  cmp edx, 6
  jb gs_x
  cmp dword ptr [esi+edx-4], 0x6e616c50
  jne gs_k
  cmp byte ptr [esi+edx-5], 0x20
  jne gs_k
  mov byte ptr [esi+edx-5], 0
gs_k:
  mov ecx, esi
gs_x:
  pop edx
  pop esi
gs_r:
  ret
'''
    # test81: the game's real text entry box (object: +48/4c/50/54 text rect, +58 cursor byte, +5c first shown byte, +60 text, +64 length, +6c max, +7c several lines, +40/44 columns/rows)
    names=(('rectlog','sprlog','bdlog','bltlog','edlog','b7log') if LOG else ())+('edw','gshort','gladv','glidx','btnc','ctag','facs','fcard','cardtag','plate','tleft','orig','origA','origB','pw1','pw2','pw3','pw4','btnstretch','cpframe','onamekey','icmp','gc_ofrc_a','gc_ofrc_d','gc_ocity_a','gc_ocity_d','gc_ifrc_a','gc_ifrc_d','gc_iown_a','gc_iown_d','bdrop','bdblit','hdrx','sortarrow','expand','dbtn','dhdr','evtitle','biocopy','biodraw','carddesc','cardname','lstw','blitrow','topbar','citypanel','alanch','alset','glyph','adv','measure','kins','tabtxt','mexact','mexB','offget','edcar','edtxt','cdframe','wwrap','wrap','linemeasure','entry','newline','exitst','clip','skipline')
    code=asm(caves+'\nltab:\n'+'\n'.join(f'.long {n}' for n in names),CODE)
    L=dict(zip(names,struct.unpack_from(f'<{len(names)}I',code,len(code)-4*len(names)))); code=code[:-4*len(names)]
    assert CODE+len(code)<STR, hex(len(code)); patch(e,CODE,code)
    ELV=S+0x73000; ELS,ELR,ELW,ELM,ELX,ELY,EHX,EHR=(ELV+4*k for k in range(8)); ELB=S+0x73100
    cave2=f'''
edl:
  pushad
  mov dword ptr [{ELS:#x}], edx
  mov dword ptr [{ELR:#x}], 0
  mov dword ptr [{ELX:#x}], 0x7fff
  mov dword ptr [{ELY:#x}], 0
  mov eax, dword ptr [esi+0x50]
  mov dword ptr [{ELW:#x}], eax
  mov eax, dword ptr [esi+0x7c]
  mov dword ptr [{ELM:#x}], eax
  mov ebx, dword ptr [esi+0x60]
  add ebx, ecx
  mov dword ptr [{ELM:#x}+0x20], ebx
  mov edi, {ELB:#x}
  xor ebp, ebp
el2_l:
  call el2_mark
  movzx eax, byte ptr [ebx]
  test eax, eax
  jz el2_done
  cmp eax, 0xa
  je el2_lf
  cmp dword ptr [{ELM:#x}], 0
  je el2_single
  cmp eax, 0x20
  jne el2_w
  call {L["edw"]:#x}
  add eax, ebp
  cmp eax, dword ptr [{ELW:#x}]
  jle el2_put
  inc ebx
  jmp el2_l
el2_w:
  cmp ebx, dword ptr [{ELM:#x}+0x20]
  je el2_c
  cmp byte ptr [ebx-1], 0x20
  jne el2_c
  push ebx
  xor edx, edx
el2_ww:
  movzx eax, byte ptr [ebx]
  cmp eax, 0x20
  jbe el2_we
  call {L["edw"]:#x}
  add edx, eax
  add ebx, ecx
  jmp el2_ww
el2_we:
  pop ebx
  cmp edx, dword ptr [{ELW:#x}]
  jg el2_c
  add edx, ebp
  cmp edx, dword ptr [{ELW:#x}]
  jg el2_nl
el2_c:
  call {L["edw"]:#x}
  add eax, ebp
  cmp eax, dword ptr [{ELW:#x}]
  jle el2_put
  test ebp, ebp
  jz el2_put
el2_nl:
  mov byte ptr [edi], 0xa
  inc edi
  xor ebp, ebp
  inc dword ptr [{ELR:#x}]
  call el2_mark
  jmp el2_put
el2_single:
  call {L["edw"]:#x}
  add eax, ebp
  cmp eax, dword ptr [{ELW:#x}]
  jg el2_done
el2_put:
  call {L["edw"]:#x}
  add ebp, eax
el2_cp:
  mov al, byte ptr [ebx]
  mov byte ptr [edi], al
  inc ebx
  inc edi
  dec ecx
  jnz el2_cp
  cmp edi, {ELB+0xa00:#x}
  jb el2_l
  jmp el2_done
el2_lf:
  mov byte ptr [edi], 0xa
  inc edi
  inc ebx
  xor ebp, ebp
  inc dword ptr [{ELR:#x}]
  jmp el2_l
el2_done:
  mov byte ptr [edi], 0
  popad
  ret
el2_mark:
  mov eax, ebx
  sub eax, dword ptr [esi+0x60]
  cmp eax, dword ptr [{ELS:#x}]
  jne el2_mr
  mov dword ptr [{ELX:#x}], ebp
  mov eax, dword ptr [{ELR:#x}]
  mov dword ptr [{ELY:#x}], eax
el2_mr:
  ret
edscr:
  pushad
  cmp dword ptr [esi+0x7c], 0
  jne es_r
  mov ebx, dword ptr [esi+0x60]
  mov ebp, ebx
  add ebp, dword ptr [esi+0x58]
es_s:
  push ebx
  xor edx, edx
es_m:
  cmp ebx, ebp
  jae es_e
  cmp byte ptr [ebx], 0
  je es_e
  call {L["edw"]:#x}
  add edx, eax
  add ebx, ecx
  jmp es_m
es_e:
  pop ebx
  mov eax, dword ptr [esi+0x50]
  sub eax, 2
  cmp edx, eax
  jle es_f
  call {L["edw"]:#x}
  add ebx, ecx
  jmp es_s
es_f:
  sub ebx, dword ptr [esi+0x60]
  cmp ebx, dword ptr [esi+0x5c]
  je es_r
  mov dword ptr [esi+0x5c], ebx
  call 0x721d90
es_r:
  popad
  ret
eddraw:
  call {S+0x75005:#x}
  cmp dword ptr [esi+0x7c], 0
  je ed_s
  mov dword ptr [esi+0x5c], 0
ed_s:
  mov ecx, dword ptr [esi+0x5c]
  mov edx, -1
  call edl
  mov eax, dword ptr [esi+0x44]
  imul eax, eax, 24
  cmp eax, dword ptr [esp+0x34]
  jle ed_h
  mov dword ptr [esp+0x34], eax
ed_h:
  mov eax, {ELB:#x}
  lea ecx, [esp+0x20]
  call 0x1d77de0
  jmp 0x721fab
edcaret:
  cmp dword ptr [esi+0x3c], 3
  jne ec_n
  cmp dword ptr [esi+0x80], 0
  jmp 0x722009
ec_n:
  cmp dword ptr [esi+0x60], 0
  je 0x722396
  call edscr
  cmp dword ptr [esi+0x8c], 0
  je 0x722396
  mov ecx, dword ptr [esi+0x5c]
  mov edx, dword ptr [esi+0x58]
  call edl
  mov eax, dword ptr [{ELX:#x}]
  add eax, dword ptr [esi+0x48]
  mov dword ptr [esp+0xc], eax
  mov eax, dword ptr [{ELY:#x}]
  imul eax, eax, 24
  add eax, dword ptr [esi+0x4c]
  mov dword ptr [esp+0x10], eax
  jmp 0x72231a
edh:
  push ebx
  push edi
  push ebp
  mov ebx, dword ptr [esi+0x5c]
  mov edi, ebx
  xor ebp, ebp
eh_l:
  mov ecx, dword ptr [esi+0x5c]
  mov edx, ebx
  call edl
  mov eax, dword ptr [{ELY:#x}]
  cmp eax, dword ptr [{EHR:#x}]
  jg eh_x
  jl eh_n
  mov eax, dword ptr [{ELX:#x}]
  sub eax, 3
  test ebp, ebp
  jz eh_t
  cmp eax, dword ptr [{EHX:#x}]
  jg eh_x
eh_t:
  mov ebp, 1
  mov edi, ebx
eh_n:
  test ebp, ebp
  jnz eh_a
  mov edi, ebx
eh_a:
  push ebx
  add ebx, dword ptr [esi+0x60]
  movzx eax, byte ptr [ebx]
  test eax, eax
  jz eh_z
  call {L["edw"]:#x}
  pop ebx
  add ebx, ecx
  jmp eh_l
eh_z:
  pop ebx
eh_x:
  mov eax, edi
  pop ebp
  pop edi
  pop ebx
  ret
edhit:
  cmp dword ptr [edx+0x3c], 3
  jne eq_n
  cmp dword ptr [edx+0x80], 0
  jmp 0x722a60
eq_n:
  mov esi, edx
  mov eax, dword ptr [ebp+8]
  sub eax, dword ptr [esi+0x48]
  mov dword ptr [{EHX:#x}], eax
  xor ecx, ecx
  cmp dword ptr [esi+0x7c], 0
  je eq_r
  mov eax, dword ptr [ebp+0xc]
  sub eax, dword ptr [esi+0x4c]
eq_d:
  cmp eax, 24
  jl eq_r
  sub eax, 24
  inc ecx
  jmp eq_d
eq_r:
  mov dword ptr [{EHR:#x}], ecx
  call edh
  jmp 0x722bff
edup:
  pushad
  mov esi, edi
  mov eax, -1
  call edvm
  popad
  ret
eddown:
  pushad
  mov eax, 1
  call edvm
  popad
  ret
edvm:
  cmp dword ptr [esi+0x7c], 0
  je ev_r
  cmp dword ptr [esi+0x60], 0
  je ev_r
  mov ecx, dword ptr [esi+0x5c]
  mov edx, dword ptr [esi+0x58]
  call edl
  add eax, dword ptr [{ELY:#x}]
  js ev_r
  cmp eax, dword ptr [{ELR:#x}]
  jg ev_r
  mov dword ptr [{EHR:#x}], eax
  mov eax, dword ptr [{ELX:#x}]
  mov dword ptr [{EHX:#x}], eax
  call edh
  mov dword ptr [esi+0x58], eax
  mov ecx, esi
  call 0x721fe0
ev_r:
  ret
edlim:
  xor edi, edi
  cmp edx, dword ptr [esi+0x6c]
  jle em_a
  mov byte ptr [ecx-1], 0
  inc edi
em_a:
  cmp dword ptr [esi+0x7c], 0
  je em_z
  cmp dword ptr [esi+0x3c], 3
  je em_z
em_l:
  xor ecx, ecx
  mov edx, -1
  call edl
  mov eax, dword ptr [{ELR:#x}]
  cmp eax, dword ptr [esi+0x44]
  jl em_z
  mov ebx, dword ptr [esi+0x60]
  cmp byte ptr [ebx], 0
  je em_z
  mov edx, dword ptr [esi+0x58]
  add edx, ebx
em_f:
  call {L["edw"]:#x}
  lea eax, [ebx+ecx]
  cmp byte ptr [eax], 0
  je em_c
  cmp eax, edx
  je em_c
  mov ebx, eax
  jmp em_f
em_c:
  cmp eax, edx
  jne em_k
  sub dword ptr [esi+0x58], ecx
em_k:
  mov cl, byte ptr [eax]
  mov byte ptr [ebx], cl
  inc eax
  inc ebx
  test cl, cl
  jnz em_k
  inc edi
  jmp em_l
em_z:
  test edi, edi
  jz 0x722d26
  mov ebx, dword ptr [esi+0x60]
em_n:
  cmp byte ptr [ebx], 0
  je em_e
  inc ebx
  jmp em_n
em_e:
  sub ebx, dword ptr [esi+0x60]
  cmp dword ptr [esi+0x58], ebx
  jle em_g
  mov dword ptr [esi+0x58], ebx
em_g:
  cmp dword ptr [esi+0x68], ebx
  jle em_h
  mov dword ptr [esi+0x68], ebx
em_h:
  call 0x721d90
  jmp 0x722d26
'''
    TB=S+0x76000; TQ=TB+0x10; TNM=TB+0x20; TV=TB+0x40; TR=TB+0x44; TI=TB+0x48; TL=TB+0x4c; TD=TB+0x50; TH=TB+0x54; TW=TB+0x58; TX=TB+0x5c
    TBUF=TB+0x100; SREC=TB+0x200; SLAST=TB+0x210; NBUF=TB+0x240; DBUF=TB+0x2c0; TP=TB+0x340; T1=TB+0x480; T2=TB+0x4a0; FT=TB+0x500; FTN=900
    patch(e,TQ,b'?\0'); patch(e,TNM,b'RTK12_EN_names.dat\0')
    OFT,ITT=0x38bd7a8,0x38a73f8
    cave3=f"""
  jmp xtok
  jmp nsync
wesc:
  movzx eax, byte ptr [ebx]
  cmp eax, 0x1b
  jne we_r
  cmp byte ptr [ebx+1], 0x5b
  jne we_r
  add ebx, 4
  cmp byte ptr [ebx-1], 0x78
  je wesc
  inc ebx
  jmp wesc
we_r:
  cmp eax, 0x21
  ret
spk:
  pushad
  mov ecx, dword ptr [esp+0x2c]
  call {L["expand"]:#x}
  sub esp, 0x80
  mov ebx, esp
  xor edx, edx
sk_c:
  mov cl, byte ptr [eax+edx]
  mov byte ptr [ebx+edx], cl
  test cl, cl
  jz sk_c2
  inc edx
  cmp edx, 0x7e
  jb sk_c
  mov byte ptr [ebx+edx], 0
sk_c2:
  xor edx, edx
  xor edi, edi
  mov ecx, ebx
sk_l:
  movzx eax, byte ptr [ecx]
  test eax, eax
  jz sk_e
  cmp eax, 0x20
  jne sk_n
  mov edi, ecx
sk_n:
  cmp eax, 0x20
  jb sk_o
  cmp eax, 0x7e
  ja sk_o
  movzx eax, byte ptr [{WC[24]:#x}+eax-0x20]
  add edx, eax
  inc ecx
  jmp sk_l
sk_o:
  add edx, 12
  inc ecx
  jmp sk_l
sk_e:
  cmp edx, 128
  jle sk_no
  test edi, edi
  jz sk_no
  mov byte ptr [edi], 0
  inc edi
  mov eax, dword ptr [esp+0x9c]
  push eax
  push ebx
  push 2
  push 2
  call 0x1d78400
  add esp, 12
  pop eax
  push edi
  push 30
  push 2
  call 0x1d78400
  add esp, 0x8c
  popad
  ret
sk_no:
  add esp, 0x80
  popad
  jmp 0x1d78400
chips:
  push eax
  push ecx
  push edx
  mov edx, dword ptr [edi+4]
  add edx, 0xc
  xor ecx, ecx
  xor eax, eax
ch_l:
  cmp dword ptr [edx+ecx*4], 0
  je ch_n
  inc eax
ch_n:
  inc ecx
  cmp ecx, 20
  jb ch_l
  cmp eax, 3
  jae ch_r
  mov dword ptr [ebp-0x10], 86
  mov dword ptr [ebp-0x20], 88
ch_r:
  pop edx
  pop ecx
  pop eax
  jmp 0x547840
gplate:
  mov eax, dword ptr [eax+4]
  add eax, 4
  xor ecx, ecx
gp_l:
  mov dl, byte ptr [eax+ecx]
  test dl, dl
  jz gp_e
  mov byte ptr [edi+ecx], dl
  inc ecx
  cmp ecx, 4
  jb gp_l
gp_e:
  mov eax, dword ptr [ebp-0x20]
  add eax, 0x2f
  mov dword ptr [edi+ecx], 0x2b20
  mov byte ptr [edi+ecx+2], al
  mov byte ptr [edi+ecx+3], 0
  mov eax, dword ptr [ebp-0x1c]
  add eax, 0x78
  mov ecx, edi
  jmp 0x509d6a
xtok:
  cmp edx, {TKM:#x}
  je xt_t
  movzx eax, byte ptr [{NF:#x}+eax]
  add esi, 2
  ret
xt_t:
  xor eax, eax
  cmp byte ptr [esi], 0xeb
  sete al
  push eax
  mov edx, {TQ:#x}
  cmp byte ptr [esi+2], 0xef
  jne xt_b
  cmp byte ptr [esi+3], 0x40
  jb xt_b
  mov eax, dword ptr [esi]
  add esi, 2
  call tfind
  test edx, edx
  jnz xt_b
  mov edx, {TQ:#x}
xt_b:
  add esi, 2
  pop eax
  ret
istok:
  cmp al, 0xeb
  je it_1
  cmp al, 0xec
  jne it_r
it_1:
  push eax
  shr eax, 16
  cmp al, 0xef
  pop eax
it_r:
  ret
tfind:
  pushad
  mov dword ptr [{TR:#x}], 0
  mov ebx, {OFT:#x}
  mov ebp, 1500
tf_o:
  mov esi, dword ptr [ebx+4]
  cmp esi, 0x10000
  jb tf_on
  cmp eax, dword ptr [esi+9]
  je tf_f
tf_o2:
  cmp eax, dword ptr [esi+4]
  je tf_g
tf_o3:
  cmp eax, dword ptr [esi+0x27]
  je tf_s
tf_on:
  add ebx, 12
  dec ebp
  jnz tf_o
  mov ebx, {ITT:#x}
  mov ebp, 300
tf_i:
  mov esi, dword ptr [ebx+4]
  cmp esi, 0x10000
  jb tf_in
  cmp eax, dword ptr [esi+4]
  jne tf_in
  lea edx, [esi+0x11]
  cmp byte ptr [edx], 0
  jne tf_ok
tf_in:
  add ebx, 12
  dec ebp
  jnz tf_i
  call fload
  mov ecx, dword ptr [{FT:#x}]
  mov ebx, {FT+4:#x}
tf_t:
  test ecx, ecx
  jz tf_r
  lea edx, [ebx+4]
  cmp eax, dword ptr [ebx]
  je tf_ok
  add ebx, 36
  dec ecx
  jmp tf_t
tf_s:
  lea edx, [esi+0x2c]
  cmp byte ptr [edx], 0
  jne tf_ok
  jmp tf_on
tf_f:
  call sepf
  jz tf_o2
  lea edx, [esi+0xe]
  cmp byte ptr [edx], 1
  je tf_o2
  jmp tf_ok
tf_g:
  call sepf
  jz tf_o3
  mov edx, ecx
  cmp byte ptr [edx], 0
  je tf_o3
tf_ok:
  mov edi, dword ptr [{TI:#x}]
  inc edi
  and edi, 7
  mov dword ptr [{TI:#x}], edi
  shl edi, 5
  add edi, {TBUF:#x}
  mov dword ptr [{TR:#x}], edi
  mov ecx, 31
tf_c:
  mov al, byte ptr [edx]
  cmp al, 1
  jbe tf_ce
  mov byte ptr [edi], al
  inc edx
  inc edi
  dec ecx
  jnz tf_c
tf_ce:
  mov byte ptr [edi], 0
tf_r:
  popad
  mov edx, dword ptr [{TR:#x}]
  ret
sepf:
  lea ecx, [esi+0xe]
sp_l:
  cmp byte ptr [ecx], 0
  je sp_n
  inc ecx
  cmp byte ptr [ecx-1], 1
  jne sp_l
  cmp ecx, esi
sp_n:
  ret
fpath:
  push 260
  push {TP:#x}
  push 0
  call dword ptr [0x1df4160]
  mov edi, {TP:#x}
  mov ecx, edi
fp_l:
  mov al, byte ptr [ecx]
  test al, al
  jz fp_e
  inc ecx
  cmp al, 0x5c
  jne fp_l
  mov edi, ecx
  jmp fp_l
fp_e:
  mov esi, {TNM:#x}
  mov ecx, 19
  rep movsb
  ret
fload:
  cmp dword ptr [{TL:#x}], 0
  jne fl_r
  pushad
  mov dword ptr [{TL:#x}], 1
  mov dword ptr [{FT:#x}], 0
  call fpath
  push 0
  push 0x80
  push 3
  push 0
  push 1
  push 0x80000000
  push {TP:#x}
  call dword ptr [0x1df418c]
  cmp eax, -1
  je fl_x
  mov ebx, eax
  push 0
  push {TX:#x}
  push {4+36*FTN}
  push {FT:#x}
  push ebx
  call dword ptr [0x1df41ac]
  push ebx
  call dword ptr [0x1df4194]
  cmp dword ptr [{FT:#x}], {FTN}
  jbe fl_x
  mov dword ptr [{FT:#x}], 0
fl_x:
  popad
fl_r:
  ret
fadd:
  pushad
  call istok
  jne fa_r
  mov ecx, dword ptr [{FT:#x}]
  mov ebx, {FT+4:#x}
fa_l:
  test ecx, ecx
  jz fa_n
  cmp eax, dword ptr [ebx]
  je fa_w
  add ebx, 36
  dec ecx
  jmp fa_l
fa_n:
  cmp dword ptr [{FT:#x}], {FTN}
  jae fa_r
  call tfind
  test edx, edx
  jz fa_r
  inc dword ptr [{FT:#x}]
  mov dword ptr [ebx], eax
  jmp fa_cp
fa_w:
  call tfind
  test edx, edx
  jz fa_r
fa_cp:
  mov esi, edx
  lea edi, [ebx+4]
  mov ecx, 32
  rep movsb
fa_r:
  popad
  ret
flush:
  call fload
  mov ebx, {OFT:#x}
  mov ebp, 1500
fu_o:
  mov esi, dword ptr [ebx+4]
  cmp esi, 0x10000
  jb fu_on
  mov eax, dword ptr [esi+9]
  call fadd
  mov eax, dword ptr [esi+4]
  call fadd
  mov eax, dword ptr [esi+0x27]
  call fadd
fu_on:
  add ebx, 12
  dec ebp
  jnz fu_o
  mov ebx, {ITT:#x}
  mov ebp, 300
fu_i:
  mov esi, dword ptr [ebx+4]
  cmp esi, 0x10000
  jb fu_in
  mov eax, dword ptr [esi+4]
  call fadd
fu_in:
  add ebx, 12
  dec ebp
  jnz fu_i
  call fpath
  push 0
  push 0x80
  push 2
  push 0
  push 0
  push 0x40000000
  push {TP:#x}
  call dword ptr [0x1df418c]
  cmp eax, -1
  je fu_x
  mov ebx, eax
  mov ecx, dword ptr [{FT:#x}]
  imul ecx, ecx, 36
  add ecx, 4
  push 0
  push {TX:#x}
  push ecx
  push {FT:#x}
  push ebx
  call dword ptr [0x1df4198]
  push ebx
  call dword ptr [0x1df4194]
fu_x:
  ret
ndes:
  pushad
  cmp dword ptr [{TD:#x}], 0
  je nd_r
  mov dword ptr [{TD:#x}], 0
  call flush
nd_r:
  popad
  jmp 0x7214c0
fldp:
  mov esi, dword ptr [{SREC:#x}+ebp*4]
  mov edi, esi
  add edi, 9
  cmp ebp, 0
  je fd_r
  sub edi, 5
  cmp ebp, 2
  jne fd_r
  add edi, 0x23
fd_r:
  ret
hash:
  push esi
  xor edx, edx
ha_l:
  movzx eax, byte ptr [esi]
  test eax, eax
  jz ha_e
  imul edx, edx, 33
  lea edx, [edx+eax+1]
  inc esi
  jmp ha_l
ha_e:
  pop esi
  ret
decode:
  pushad
  call fldp
  mov esi, edi
  call hash
  mov dword ptr [{SLAST:#x}+ebp*4], edx
  mov ecx, edi
  call {L["expand"]:#x}
  mov esi, eax
  mov edi, ebp
  shl edi, 5
  add edi, {NBUF:#x}
  mov ecx, 11
  cmp ebp, 3
  jne de_l
  mov ecx, 24
de_l:
  movzx eax, byte ptr [esi]
  test eax, eax
  jz de_e
  mov edx, 1
  cmp eax, 0x81
  jb de_1
  mov edx, 2
  cmp eax, 0xa0
  jb de_1
  cmp eax, 0xe0
  jae de_1
  mov edx, 1
de_1:
  cmp ecx, edx
  jl de_e
  sub ecx, edx
de_2:
  mov al, byte ptr [esi]
  mov byte ptr [edi], al
  inc esi
  inc edi
  dec edx
  jnz de_2
  jmp de_l
de_e:
  mov byte ptr [edi], 0
  mov byte ptr [edi+1], 0
  mov esi, ebp
  shl esi, 5
  lea edi, [esi+{DBUF:#x}]
  add esi, {NBUF:#x}
  mov ecx, 32
  rep movsb
  popad
  ret
nwf:
  push 0
  jmp nw
nwg:
  push 1
  jmp nw
nws:
  push 2
  jmp nw
nwi:
  push 3
nw:
  pushad
  mov ebp, dword ptr [esp+0x20]
  mov eax, dword ptr [esp+0x38]
  cmp ebp, 0
  jne nw_1
  sub eax, 9
nw_1:
  cmp ebp, 2
  jne nw_2
  sub eax, 0x23
nw_2:
  cmp ebp, 0
  je nw_3
  sub eax, 4
nw_3:
  mov dword ptr [{SREC:#x}+ebp*4], eax
  call decode
  mov eax, ebp
  shl eax, 5
  add eax, {NBUF:#x}
  mov dword ptr [esp+0x38], eax
  mov eax, 11
  cmp ebp, 3
  jne nw_4
  mov eax, 24
nw_4:
  mov dword ptr [esp+0x3c], eax
  mov dword ptr [esp+0x48], 0
  popad
  lea esp, [esp+4]
  jmp 0x721370
nsync:
  pushad
  mov ebp, dword ptr [esi+0x60]
  sub ebp, {NBUF:#x}
  cmp ebp, 0x80
  jae ns_r
  shr ebp, 5
  mov dword ptr [{TW:#x}], esi
  call fldp
  mov esi, edi
  call hash
  cmp edx, dword ptr [{SLAST:#x}+ebp*4]
  je ns_e
  call decode
  mov esi, dword ptr [{TW:#x}]
  mov ecx, dword ptr [esi+0x60]
  xor eax, eax
ns_l:
  cmp byte ptr [ecx+eax], 0
  je ns_l2
  inc eax
  jmp ns_l
ns_l2:
  mov dword ptr [esi+0x58], eax
  mov dword ptr [esi+0x68], eax
  jmp ns_r
ns_e:
  mov esi, ebp
  shl esi, 5
  lea edi, [esi+{DBUF:#x}]
  add esi, {NBUF:#x}
ns_c:
  mov al, byte ptr [esi]
  cmp al, byte ptr [edi]
  jne ns_d
  inc esi
  inc edi
  test al, al
  jnz ns_c
ns_r:
  popad
  ret
ns_d:
  call encode
  jmp ns_r
encode:
  mov dword ptr [{TD:#x}], 1
  mov ebx, ebp
  shl ebx, 5
  lea edi, [ebx+{DBUF:#x}]
  add ebx, {NBUF:#x}
  mov esi, ebx
  mov ecx, 32
  rep movsb
  call fldp
  cmp ebp, 2
  jae en_np
  push edi
  mov ebx, {T1:#x}
  mov eax, dword ptr [esi+9]
  test ebp, ebp
  call part
  mov ebx, {T2:#x}
  mov eax, dword ptr [esi+4]
  cmp ebp, 1
  call part
  pop edi
en_np:
  mov ebx, ebp
  shl ebx, 5
  add ebx, {NBUF:#x}
  mov ecx, ebx
en_a:
  movzx eax, byte ptr [ecx]
  test eax, eax
  jz en_p
  cmp eax, 0x81
  jb en_t
  cmp eax, 0xa0
  jb en_a2
  cmp eax, 0xe0
  jb en_t
en_a2:
  add ecx, 2
  jmp en_a
en_p:
  sub ecx, ebx
  mov eax, 4
  cmp ebp, 3
  jne en_p1
  mov eax, 12
en_p1:
  cmp ecx, eax
  ja en_t
  push esi
  push edi
  mov esi, ebx
  inc ecx
  rep movsb
  pop edi
  pop esi
  jmp en_rd
en_t:
  push esi
  mov esi, ebx
  call hash
  pop esi
  mov dword ptr [{TH:#x}], edx
en_h:
  mov eax, dword ptr [{TH:#x}]
  xor edx, edx
  mov ecx, 188
  div ecx
  push eax
  lea eax, [edx+0x40]
  call trail
  mov ch, al
  mov cl, 0xec
  test ebp, ebp
  jnz en_h1
  mov cl, 0xeb
en_h1:
  pop eax
  push ecx
  xor edx, edx
  mov ecx, 188
  div ecx
  lea eax, [edx+0x40]
  call trail
  pop ecx
  shl eax, 8
  mov al, 0xef
  shl eax, 16
  movzx ecx, cx
  or eax, ecx
  call tfind
  test edx, edx
  jz en_k
  push ebx
en_m:
  mov cl, byte ptr [ebx]
  cmp cl, byte ptr [edx]
  jne en_mx
  inc ebx
  inc edx
  test cl, cl
  jnz en_m
en_mx:
  pop ebx
  je en_k
  inc dword ptr [{TH:#x}]
  jmp en_h
en_k:
  mov dword ptr [edi], eax
  mov byte ptr [edi+4], 0
en_rd:
  push edi
  cmp ebp, 3
  je en_i
  cmp ebp, 2
  je en_s
  mov eax, dword ptr [esi+9]
  call istok
  je en_w
  mov eax, dword ptr [esi+4]
  call istok
  je en_w
  call sepf
  jz en_z
  mov byte ptr [esi+0xe], 0
  jmp en_z
en_w:
  lea edi, [esi+0xe]
  mov esi, {T1:#x}
  call cpy
  mov byte ptr [edi], 1
  inc edi
  mov esi, {T2:#x}
  call cpy
  jmp en_z
en_s:
  lea edi, [esi+0x2c]
  mov eax, dword ptr [esi+0x27]
  jmp en_i2
en_i:
  lea edi, [esi+0x11]
  mov eax, dword ptr [esi+4]
en_i2:
  call istok
  jne en_z
  mov esi, ebx
  call cpy
en_z:
  pop esi
  call hash
  mov dword ptr [{SLAST:#x}+ebp*4], edx
  ret
trail:
  cmp eax, 0x7f
  jb tr_r
  inc eax
tr_r:
  ret
cpy:
  mov al, byte ptr [esi]
  mov byte ptr [edi], al
  inc esi
  inc edi
  test al, al
  jnz cpy
  dec edi
  ret
part:
  push esi
  jne pa_o
  mov esi, ebp
  shl esi, 5
  add esi, {NBUF:#x}
  jmp pa_c
pa_o:
  mov byte ptr [ebx], 0
  call istok
  jne pa_r
  call tfind
  test edx, edx
  jz pa_r
  mov esi, edx
pa_c:
  mov edi, ebx
  call cpy
pa_r:
  pop esi
  ret
"""
    n3=('nwf','nwg','nws','nwi','ndes','gplate','spk','chips')
    c3=asm(cave3+'\nltab3:\n'+'\n'.join(f'.long {n}' for n in n3),S+0x75000)
    assert c3[0]==0xe9 and c3[5]==0xe9,c3[:12].hex()
    L.update(zip(n3,struct.unpack_from(f'<{len(n3)}I',c3,len(c3)-4*len(n3)))); c3=c3[:-4*len(n3)]
    assert len(c3)<0x1000 and FT+4+36*FTN<S+0x7f000; patch(e,S+0x75000,c3)
    # name boxes -> the buffered version (family, given, style, item name); the reading boxes are gone (see below)
    for va,n in ((0x5f31ad,'nwf'),(0x5f3203,'nwg'),(0x5f32b3,'nws'),(0x5dad6f,'nwi')):
        o=e.va2o(va); assert e.d[o]==0xe8; patch(e,va,asm(f'call {L[n]:#x}',va))
    patch(e,0x721358,asm(f'call {L["ndes"]:#x}',0x721358))
    # accept any characters at OK, and no required reading
    patch(e,0x5da720,bytes.fromhex('b801000000c3')); patch(e,0x53b3e0,bytes.fromhex('b801000000c3'))
    for va,h in ((0x40b047,'85db7409'),(0x5e8ad7,'85db740c'),(0x5d8737,'85f6740b')):
        o=e.va2o(va); assert e.d[o:o+4]==bytes.fromhex(h),e.d[o:o+4].hex(); patch(e,va,b'\x90'*4)
    patch(e,0x6a6e40,bytes.fromhex('b8')+struct.pack('<I',0x1e2746c)+b'\xc3')   # reading shown on the info pages: nothing
    n2=('eddraw','edcaret','edhit','edup','eddown','edlim')
    CODE2=S+0x74000; c2=asm(cave2+'\nltab2:\n'+'\n'.join(f'.long {n}' for n in n2),CODE2)
    L.update(zip(n2,struct.unpack_from(f'<{len(n2)}I',c2,len(c2)-4*len(n2)))); c2=c2[:-4*len(n2)]
    assert not any(e.d[e.va2o(ELV):e.va2o(ELV)+0x2000]) and len(c2)<0x1000; patch(e,CODE2,c2)
    json.dump({k:v for k,v in L.items()},open(os.path.join(os.path.dirname(dst) or ".","labels.json"),"w"))
    patch(e,0x1d84423,asm(f'jmp {L["glyph"]:#x}',0x1d84423)+b'\x90'*4)
    patch(e,0x1d7816b,asm(f'jmp {L["adv"]:#x}',0x1d7816b)+b'\x90'*14)
    patch(e,0x1d786a0,asm(f'jmp {L["measure"]:#x}',0x1d786a0))
    if LOG:   # fill-rectangle logger (backdrop hunt): log rects >= 700 px wide with caller
        o=e.va2o(0x1d74a50); assert e.d[o:o+6]==bytes.fromhex('558bec83ec1c'); patch(e,0x1d74a50,asm(f'jmp {L["rectlog"]:#x}',0x1d74a50)+b'\x90')
        o=e.va2o(0x7231b0); assert e.d[o:o+6]==bytes.fromhex('558bec83ec44'); patch(e,0x7231b0,asm(f'jmp {L["b7log"]:#x}',0x7231b0)+b'\x90')
        o=e.va2o(0x1d74ed0); assert e.d[o:o+6]==bytes.fromhex('558bec8b550c'); patch(e,0x1d74ed0,asm(f'jmp {L["edlog"]:#x}',0x1d74ed0)+b'\x90')
        o=e.va2o(0x1d74c50); assert e.d[o:o+8]==bytes.fromhex('558bec8b0883ec08'); patch(e,0x1d74c50,asm(f'jmp {L["bltlog"]:#x}',0x1d74c50)+b'\x90'*3)
        o=e.va2o(0x541b2e); assert e.d[o]==0xe8; patch(e,0x541b2e,asm(f'call {L["bdlog"]:#x}',0x541b2e))
        o=e.va2o(0x724da0); assert e.d[o:o+9]==bytes.fromhex('558bec81ecf0000000'); patch(e,0x724da0,asm(f'jmp {L["sprlog"]:#x}',0x724da0)+b'\x90'*4)
    patch(e,0x1d77f97,asm(f'jmp {L["wrap"]:#x}',0x1d77f97)+b'\x90'*5)
    o=e.va2o(0x1d77f52); assert e.d[o:o+7]==bytes.fromhex('8b5e1c85db7410'); patch(e,0x1d77f52,asm(f'jmp {L["wwrap"]:#x}',0x1d77f52)+b'\x90\x90')   # wrap multi-line text at spaces   # wrap check with real widths
    patch(e,0x73bec0,asm(f'jmp {L["linemeasure"]:#x}',0x73bec0))     # line width for centring/right-align
    patch(e,0x1d77e3b,asm(f'jmp {L["entry"]:#x}',0x1d77e3b)+b'\x90'*7)       # fit first line
    for c in (0x1d77e68,0x1d78022): patch(e,c,asm(f'call {L["newline"]:#x}',c))  # fit each following line
    patch(e,0x1d78187,asm(f'jmp {L["exitst"]:#x}',0x1d78187)+b'\x90'*4)     # reset fit mode on exit
    patchj(e,0x1d77f7b,asm(f'jne {L["skipline"]:#x}',0x1d77f7b))               # past right edge: skip rest of line (non-wrapping)
    patchj(e,0x1d77f84,asm(f'je {L["clip"]:#x}',0x1d77f84))                    # non-wrapping: clip characters at the right edge
    patch(e,0x1d7840b,asm(f'jmp {L["alanch"]:#x}',0x1d7840b))                  # remember anchor (aligned text)
    patch(e,0x1d78481,asm(f'jmp {L["alset"]:#x}',0x1d78481)+b'\x90'*7)        # visible width = 2*anchor (centre) / anchor (right)
    for i,lw,vx,vw in LAYOUT: lay(e,i,lw,vx,vw)
    # gambit cards (246x330 texture): wider name area, 'Term' label moved right (value stays at 213), taller description box (2 lines)
    for va,old,r in ((0x1f07178,(13,242,96,24),(6,242,162,24)),(0x1f07188,(153,246,40,20),(172,246,38,20)),(0x1f071b8,(13,276,220,40),(13,272,220,56))):
        o=e.va2o(va); assert struct.unpack_from('<4i',e.d,o)==old; struct.pack_into('<4i',e.d,o,*r)
    # info panel left of the map (Sortie etc., style record 0x1e8acf4): label 10/100 -> 6/124, value 130/100 -> 134/98
    o=e.va2o(0x1e8acf4); assert struct.unpack_from('<7i',e.d,o)==(10,100,2,130,100,1,0); struct.pack_into('<7i',e.d,o,6,124,2,134,98,1,0)
    # the same panel's other style record (Sortie Basic/Military, gambit target etc.): label 10/80 -> 6/124, value 110/120 -> 134/98
    o=e.va2o(0x1e8a6b4); assert struct.unpack_from('<7i',e.d,o)==(10,80,2,110,120,1,0); struct.pack_into('<7i',e.d,o,6,124,2,134,98,1,0)
    # its tags: text box 50 -> 54 wide (tag 58)
    o=e.va2o(0x4fb483); assert e.d[o:o+10]==bytes.fromhex('c70578f8133732000000'); e.d[o+6]=0x36
    # map city tooltip: city name box 40 -> 60, force/district text x 59 -> 78
    for va,old,new in ((0x71d7dd,0x28,0x3c),(0x71d826,0x3b,0x4e),(0x71d856,0x3b,0x4e)):
        o=e.va2o(va); ofs=3 if e.d[o+1]==0x40 else 2; assert struct.unpack_from('<i',e.d,o+ofs)[0]==old,hex(va); struct.pack_into('<i',e.d,o+ofs,new)
    # the same card drawn by the target-confirmation screen (0x4e04a0; rects absolute, card origin 129,31)
    for va,old,r in ((0x1eb64b8,(142,273,96,24),(135,273,162,24)),(0x1eb64c8,(282,277,40,20),(301,277,38,20)),(0x1eb64e8,(142,307,220,44),(142,303,220,56))):
        o=e.va2o(va); assert struct.unpack_from('<4i',e.d,o)==old; struct.pack_into('<4i',e.d,o,*r)
    patch(e,0x1d78abb,asm(f'jmp {L["blitrow"]:#x}',0x1d78abb)+b'\x90'*3)       # glyph blit: skip clipped source bytes
    patch(e,0x703f51,asm(f'jmp {L["topbar"]:#x}',0x703f51))                     # top bar: wider Gold / Stratagem Pts labels
    patch(e,0x705391,asm(f'jmp {L["citypanel"]:#x}',0x705391))                  # city panel: wider labels
    # biographies: the game cuts the text into fixed 42 / 50 column lines (mid-word in English) -> copy it unbroken, let the text box wrap it at spaces
    for a in (0x624eae,0x624ecc,0x627b94,0x6858b8):
        o=e.va2o(a); assert e.d[o]==0xe8 and a+5+struct.unpack_from('<i',e.d,o+1)[0]==0x64bb40; patch(e,a,asm(f'call {L["biocopy"]:#x}',a))
    for a in (0x624ff3,0x627cf4,0x685a1c):
        o=e.va2o(a); assert e.d[o]==0xe8 and a+5+struct.unpack_from('<i',e.d,o+1)[0]==0x1d78400; patch(e,a,asm(f'call {L["biodraw"]:#x}',a))
    o=e.va2o(0x627c90); assert e.d[o:o+6]==bytes.fromhex('8b0d3c51f001'); patch(e,0x627c90,bytes.fromhex('b90000000090'))   # line gap 4 -> 0: 12 lines instead of 9
    o=e.va2o(0x624f8b); assert e.d[o:o+5]==bytes.fromhex('a1cc4af001'); patch(e,0x624f8b,bytes.fromhex('b800000000'))
    o=e.va2o(0x1f052dc); assert struct.unpack_from('<i',e.d,o)[0]==236; struct.pack_into('<i',e.d,o,240)
    o=e.va2o(0x4e0a9c); assert e.d[o]==0xe8; patch(e,0x4e0a9c,asm(f'call {L["carddesc"]:#x}',0x4e0a9c))   # confirmation card description: wrap
    o=e.va2o(0x62fe3f); assert e.d[o]==0xe8; patch(e,0x62fe3f,asm(f'call {L["carddesc"]:#x}',0x62fe3f))   # card description: force wrap
    o=e.va2o(0x62fc62); assert e.d[o:o+4]==bytes.fromhex('8b442428'); patch(e,0x62fc62,asm(f'jmp {L["cardname"]:#x}',0x62fc62)+b'\x90'*10)   # card name: no negative offset
    o=e.va2o(0x5fe6d6); assert e.d[o:o+3]==bytes.fromhex('885e74'); patch(e,0x5fe6d6,bytes.fromhex('895e74'))   # event dialog ctor: clear title dword
    o=e.va2o(0x5ff100); assert e.d[o:o+4]==bytes.fromhex('5683c174'); patch(e,0x5ff100,bytes.fromhex('894174c3'))   # title setter: keep pointer
    o=e.va2o(0x5feffe); assert e.d[o:o+8]==bytes.fromhex('6a028d46745033db'); patch(e,0x5feffe,asm(f'jmp {L["evtitle"]:#x}',0x5feffe)+b'\x90'*3)   # title draw: from pointer
    patch(e,0x69ef96,asm(f'call {L["dbtn"]:#x}',0x69ef96))                      # scenario button date: month names
    for c in (0x67ff23,0x699a1c,0x69f5ed): patch(e,c,asm(f'call {L["dhdr"]:#x}',c))  # scenario header dates: month names
    op=S+0x3ec00
    for va,txt in PTR_OVERRIDE:                                                 # screen-specific short labels
        b=encode(txt)+b'\0'; patch(e,op,b); struct.pack_into('<I',e.d,e.va2o(va),op); op+=(len(b)+3)&~3
    for opnd,txt in PTR_REDIRECT:                                               # mov reg,[slot] -> mov reg,[new slot]
        b=encode(txt)+b'\0'; patch(e,op+4,b); struct.pack_into('<I',e.d,e.va2o(op),op+4)
        struct.pack_into('<I',e.d,e.va2o(opnd),op); op+=(len(b)+4+3)&~3
    def newstr(txt):
        nonlocal_op[0]; b=txt.encode('ascii')+b'\0'; a=nonlocal_op[0]; patch(e,a,b); nonlocal_op[0]+=(len(b)+3)&~3; return a
    nonlocal_op=[op]
    patch(e,0x1d77fdd,asm(f'jmp {L["kins"]:#x}',0x1d77fdd))   # no Japanese line-end rules inside English words
    rectx=e.va2o(0x1ec3018); assert struct.unpack_from('<4i',e.d,rectx)==(244,64,508,92); struct.pack_into('<i',e.d,rectx+8,572)   # message window text box: 508 -> 572 wide
    # city panel trait tag widget (main screen +0x96c): rect (x,y,w,h)=(70,45,44,20) at 0x1f34478: x 70 -> 118 so the city name box can be 90 wide
    assert struct.unpack_from('<i',e.d,e.va2o(0x1f34478))[0]==70; struct.pack_into('<i',e.d,e.va2o(0x1f34478),122); assert struct.unpack_from('<i',e.d,e.va2o(0x1f34480))[0]==44; struct.pack_into('<i',e.d,e.va2o(0x1f34480),66)
    # ---- layout pass (minimum resolution 1280x720; the UI is laid out on a centred 1280-wide grid)
    def imm(va, off, old, new):   # patch the imm32 of a 'mov dword ptr [...], imm32' instruction
        o=e.va2o(va)+off; assert struct.unpack_from('<i',e.d,o)[0]==old,(hex(va),old); struct.pack_into('<i',e.d,o,new)
    # list screens (Officer/Item/City... lists, module 0x63xxxx): width = 1024 - margin, centred -> 1124 - margin (+100)
    for va in (0x63848b,0x639198,0x639c41,0x63a61f,0x63aed8,0x63b20f,0x63b6dc,0x63c380,0x63ce2c):
        o=e.va2o(va); assert e.d[o:o+7]==bytes.fromhex('b9000400002bca'),hex(va); struct.pack_into('<i',e.d,o+1,0x464)
    # list headers: sort-arrow x = header x + strlen*10; headers wider than their column carry bit 31 in x -> clear it (cave)
    o=e.va2o(0x53cba0); assert e.d[o:o+7]==bytes.fromhex('8d144889542410'); patch(e,0x53cba0,asm(f'jmp {L["sortarrow"]:#x}',0x53cba0)+b'\x90\x90')
    # list windows use the whole screen width: width = screen - 198 (was 1024 - margin = 982; 1082 at 1280, x stays 120 from the left)
    for va in (0x63848b,0x639198,0x639c41,0x63a61f,0x63aed8,0x63b20f,0x63b6dc,0x63c380,0x63ce2c):
        o=e.va2o(va); assert e.d[o:o+7]==bytes.fromhex('b9640400002bca'),hex(va); patch(e,va,asm(f'call {L["lstw"]:#x}',va)+b'\x90\x90')
    # list headers are centred on the real English width (was strlen*10, unsigned -> off-screen flag when wider)
    o=e.va2o(0x53cb2c); assert e.d[o:o+16]==bytes.fromhex('8d0c808b44242c03c92bc18b4e08d1e8'); patch(e,0x53cb2c,asm(f'jmp {L["hdrx"]:#x}',0x53cb2c)+b'\x90'*11)
    # gap between list columns 20 -> 10 px: header text, header highlight, header hit test, and the cells
    # (cells: x += (w/10*5 + 10)*2 at 0x53da73 'lea eax,[eax+eax*4+0xa]' -> +5)
    for va,off in ((0x53cbfc,4),(0x53cdc8,2),(0x53d364,2)):
        o=e.va2o(va)+off; assert e.d[o]==0x14,hex(va); e.d[o]=10
    o=e.va2o(0x53da73); assert e.d[o:o+4]==bytes.fromhex('8d44800a'); e.d[o+3]=5
    # dark list backdrop (9-slice frame ids 0x254-0x25c, drawn by 0x541a10 at x 0, w 1184, blitted centred) -> full screen width
    o=e.va2o(0x541a95); assert e.d[o:o+13]==bytes.fromhex('897dc8897dccc745d0a0040000'); patch(e,0x541a95,asm(f'jmp {L["bdrop"]:#x}',0x541a95)+b'\x90'*8)
    # ...and the blit treats the frame surface as screen-wide (was 1184): dest = list rect, source = centred list-wide strip
    o=e.va2o(0x541abd); assert e.d[o:o+5]==bytes.fromhex('bfa0040000'); e.d[o:o+5]=bytes.fromhex('8b7de89090')
    o=e.va2o(0x541acc); assert e.d[o:o+2]==bytes.fromhex('7d2b'); e.d[o:o+2]=b'\x90\x90'   # always take the custom branch
    o=e.va2o(0x541ace); assert e.d[o:o+6]==bytes.fromhex('8b8be0050000'); patch(e,0x541ace,asm(f'jmp {L["bdblit"]:#x}',0x541ace)+b'\x90')   # ...extended 180 px to the left
    # alphabetical sorting: officer sort keys were the kana reading (0x59a640) -> the English name; item names sorted by name instead of ID
    VOICE=newstr('Voice')
    n=0
    for c in e.calls_to(0x59a640):
        if 0x550000<=c<0x572000: patch(e,c,asm(f'call {L["onamekey"]:#x}',c)); n+=1
    assert n==88,n
    o=e.va2o(0x1edece8+0xc); assert struct.unpack_from('<I',e.d,o)[0]==0x56a9d0; struct.pack_into('<I',e.d,o,L['icmp'])
    for k,v in GCV.items():   # +0x0c ascending, +0x10 descending comparator (0 = the game negates +0x0c)
        o=e.va2o(v+0xc); struct.pack_into('<I',e.d,o,L[f'gc_{k}_a'])
        if struct.unpack_from('<I',e.d,o+4)[0]: struct.pack_into('<I',e.d,o+4,L[f'gc_{k}_d'])
    # city panel (main screen layout entries 2/3, 1024-layout table 0x1f34228): 186 -> 266 wide; frame drawn in 3 pieces (middle slice stretched)
    for va in (0x1f34250,0x1f34260):
        o=e.va2o(va); assert struct.unpack_from('<2i',e.d,o)==(186,471),hex(va); struct.pack_into('<i',e.d,o,266)
    o=e.va2o(0x705418); assert e.d[o]==0xe8; patch(e,0x705418,asm(f'call {L["cpframe"]:#x}',0x705418))
    # officer pop-up (types 0/5, 0x71bda0): 376 -> 472 wide, skill cells 60 -> 76 px apart (74 wide), stats spread out
    for k in (0,5):
        o=e.va2o(0x1f367b0+8*k); assert struct.unpack_from('<i',e.d,o)[0]==376; struct.pack_into('<i',e.d,o,472)
    imm(0x71bdba,3,0x164,0x1c4)
    for va,old,new in ((0x71bdfd,0x67,127),(0x71be1c,0xc2,242),(0x71be3b,0x11d,357),(0x71be82,0x67,127),(0x71bea5,0xc2,242),(0x71bec8,0x11d,357),
                       (0x71bf70,0x99,177),(0x71bfa3,0xf4,292),(0x71bfd6,0x14f,407)):
        imm(va,2,old,new)
    o=e.va2o(0x71c063); assert e.d[o:o+14]==bytes.fromhex('8bd1c1e2042bd18d0c9508000000'); e.d[o:o+14]=bytes.fromhex('6bc94c83c108')+b'\x90'*8
    imm(0x71c089,3,0x3c,0x4a)
    # ---- Sortie organisation screen (army composition) and its pop-ups
    def setsz(k,old,new):
        o=e.va2o(0x1f367b0+8*k); assert struct.unpack_from('<2i',e.d,o)==old,(k,old); struct.pack_into('<2i',e.d,o,*new)
    def codebytes(va,old,new):
        o=e.va2o(va); assert e.d[o:o+len(bytes.fromhex(old))]==bytes.fromhex(old),(hex(va),e.d[o:o+8].hex()); new=bytes.fromhex(new); new+=b'\x90'*(len(bytes.fromhex(old))-len(new)); e.d[o:o+len(new)]=new
    # officer pop-up (type 2, 0x71c510): 324 -> 424 wide; tactic / command cost / description boxes wider; skill cells 60 -> 80 px
    setsz(2,(324,200),(424,200))
    for va,off,old,new in [(0x71c52a,3,0x130,0x194),(0x71c5b8,3,0x8e,0xde),(0x71c5db,3,0x12c,0x190),(0x71c783,3,0x64,0xa8),
                           (0x71c7c9,2,0xa2,0xf2),(0x71c7d6,3,0x72,0xaa),(0x71c7f5,2,0xa4,0xf4),(0x71c803,3,0x50,0x78),
                           (0x71c822,2,0xfe,0x186),(0x71c85b,3,0xfc,0x160),(0x71c900,3,0x3c,0x50)]:
        imm(va,off,old,new)
    codebytes(0x71c8d7,'8bd1c1e2042bd1','6bd114')          # skill cell x = col*20*4 + 12 (was col*15*4)
    # unit-type pop-up (type 26, 0x71f670): 306 -> 386 wide; name 60 -> 150; stat cells 62 -> 88 (labels 40 -> 64)
    setsz(26,(306,138),(386,138))
    for va,off,old,new in [(0x71f697,3,0x110,0x160),(0x71f6e7,3,0x3c,0x96),(0x71f70c,2,0xca,0x10a),(0x71f72e,2,0xf4,0x134),(0x71f73b,3,0x28,0x46),
                           (0x71f773,3,0xc8,0x118),
                           (0x71f7c5,3,0x3e,0x58),(0x71f7db,2,0x52,104),(0x71f7e8,3,0x3e,0x58),(0x71f7fe,2,0x98,196),(0x71f80b,3,0x3e,0x58),
                           (0x71f821,2,0xde,288),(0x71f82e,3,0x3e,0x58),(0x71f851,3,0x3e,0x58),(0x71f867,2,0x52,104),(0x71f874,3,0x3e,0x58),
                           (0x71f88a,2,0x98,196),(0x71f897,3,0x8e,180),
                           (0x71f8d9,2,0x52,104),(0x71f900,2,0x98,196),(0x71f927,2,0xde,288),(0x71f975,2,0x52,104),(0x71f99e,2,0x98,196),
                           (0x71f8c0,3,0x28,64),(0x71f8e7,3,0x28,64),(0x71f90e,3,0x28,64),(0x71f935,3,0x28,64),(0x71f95b,3,0x28,64),(0x71f983,3,0x28,64),(0x71f9ac,3,0x28,64),
                           (0x71f9c2,2,0x36,78),(0x71f9ee,2,0x7c,170),(0x71fa1a,2,0xc2,262),(0x71fa46,2,0x108,354),
                           (0x71fa70,2,0x36,78),(0x71fa9e,2,0x7c,170),(0x71faca,2,0xc2,262),(0x71fada,3,0x64,110)]:
        imm(va,off,old,new)
    # adviser gambit pop-up (types 24/25, grid 0x71f1a0): 5 columns of 60 -> 3 columns of 150 (5 rows), 316 -> 476 wide, 60 taller
    setsz(24,(316,180),(476,240)); setsz(25,(316,140),(476,200))
    codebytes(0x71f30e,'b867666666','b856555555')         # index / 3
    codebytes(0x71f315,'d1fa','9090')
    codebytes(0x71f31e,'8d1480','8d1440')                 # row*3
    codebytes(0x71f325,'8bd1c1e2042bd1','6bd126')          # x = col*38*4 + 8
    for va,off,old,new in [(0x71f371,3,0x3c,0x96),(0x71f1be,3,0x128,0x1c8),(0x71f233,2,0xbc,0x15c),
                           (0x71f4a9,3,0x85,0xc1),(0x71f4e4,3,0x8f,0xcb),(0x71f560,3,0x85,0xc1),(0x71f5b8,3,0x85,0xc1),(0x71f5ed,3,0x8f,0xcb),(0x71f63a,3,0x8f,0xcb)]:
        imm(va,off,old,new)
    # top panel (cells: rects 0x1e8b558 x,y,w,h; style 0x1e8b768 labelX,labelW,align,valueX,valueW,valueAlign,flags)
    def cell(i,rect=None,style=None):
        if rect: o=e.va2o(0x1e8b558+16*i); v=list(struct.unpack_from('<4i',e.d,o)); struct.pack_into('<4i',e.d,o,*[a if b is None else b for a,b in zip(v,rect)])
        if style: o=e.va2o(0x1e8b768+28*i); struct.pack_into('<7i',e.d,o,*style)
    def btn(base,i,rect):
        o=e.va2o(base+16*i); v=list(struct.unpack_from('<4i',e.d,o)); struct.pack_into('<4i',e.d,o,*[a if b is None else b for a,b in zip(v,rect)])
    for i in (1,7):          cell(i,style=(6,58,2,66,84,1,0))                      # Troops
    for i in (2,16,31):      cell(i,rect=(None,None,112,None),style=(6,104,2,0,0,0,2))   # Reinforcements / Acting Officer
    for i in (3,17):         cell(i,rect=(286,None,240,None),style=(10,0,2,10,120,0,8))  # request box (force name + city)
    imm(0x50aa20,4,0x82,0x8c)                                                      # ...its city sub-box x 130 -> 140
    for i in (4,18):         cell(i,rect=(652,None,300,None),style=(6,116,2,126,60,2,0))   # Adviser Effect
    imm(0x50aa6b,4,0xa0,0xbe)                                                      # ...its '+n' x 160 -> 190
    for i in (5,19):         cell(i,rect=(792,None,150,None),style=(4,104,2,108,40,1,0))   # Gambit Points
    for i in (10,14,22,26):  cell(i,style=(6,96,2,104,60,1,0))                     # Total Troops
    for i in (11,15,23,27):  cell(i,style=(6,70,2,80,80,1,0))                      # Reserves
    cell(32,rect=(196,None,166,None),style=(6,92,2,100,60,1,0))                    # Total Troops (Reserves row)
    cell(29,rect=(366,None,244,None),style=(6,156,2,166,74,0,0))                   # "<city> Troops Left" + number box
    cell(30,rect=(614,None,174,None),style=(6,80,2,90,80,1,0))                     # Food Left
    btn(0x1e8bb08,9,(534,None,70,None))                                            # Troops Left number
    for i in (0,3): btn(0x1e8bba8,i,(112,None,None,None))                          # Call Reinforcements (image button)
    for i,x in enumerate((116,250,384,518)): btn(0x1e8bc08,i,(x,None,130,None))    # Auto Organize / All Officers / Max Troops / All Troops
    for i in (4,5): btn(0x1e8bc08,i,(534,None,None,None))                          # Cancel
    btn(0x1e8bb08,1,(421,None,92,None)); btn(0x1e8bb08,5,(421,None,92,None))     # reinforcement city name inside its own box
    # other command screens' cell rows (rect table R x,y,w,h / style table S)
    def rc(R,i,rect,S=None,style=None):
        btn(R,i,rect)
        if style: struct.pack_into('<7i',e.d,e.va2o(S+28*i),*style)
    # Summon: Destination wider (city names), Officer after it
    rc(0x1e8acc4,0,(None,None,210,None),0x1e8ad10,(10,80,2,100,100,0,2)); rc(0x1e8acc4,1,(238,None,None,None))
    # Move: Target City wider, Officer / Duration after it
    rc(0x1e8c948,0,(None,None,210,None),0x1e8c988,(10,80,2,100,100,0,2)); rc(0x1e8c948,1,(214,None,None,None)); rc(0x1e8c948,2,(428,None,None,None))
    # Tribal Diplomacy: Compatibility label wider, Duration after it
    rc(0x1e8c840,1,(238,None,190,None),0x1e8c8a0,(6,106,2,114,66,1,0)); rc(0x1e8c840,2,(432,None,None,None))
    # ---- test70: wider command screens
    def immf(va,old,new,span=14):      # replace the dword `old` found inside the instruction(s) starting at va
        o=e.va2o(va); k=bytes(e.d[o:o+span]).find(struct.pack('<I',old)); assert k>0,(hex(va),e.d[o:o+span].hex()); struct.pack_into('<I',e.d,o+k,new)
    def rect(va,old,new):
        o=e.va2o(va); assert struct.unpack_from('<4i',e.d,o)==old,(hex(va),struct.unpack_from('<4i',e.d,o)); struct.pack_into('<4i',e.d,o,*new)
    # dialog background 0x732e90: the dark panel is 1184 wide whatever the window width; wider windows get window + 160
    codebytes(0x733296,'c745d0a0040000','e8'+struct.pack('<i',L['pw1']-0x73329b).hex()+'9090')
    codebytes(0x7332c6,'81f9a0040000','e8'+struct.pack('<i',L['pw2']-0x7332cb).hex()+'90')
    codebytes(0x733328,'8d8160fbffff','e8'+struct.pack('<i',L['pw3']-0x73332d).hex()+'90')
    codebytes(0x733353,'bfa0040000','e8'+struct.pack('<i',L['pw4']-0x733358).hex())
    # Reward: 1024 -> 1200 wide, skill plates 46 -> 84
    rect(0x1eb6a18,(0,0,1024,424),(0,0,1200,424))
    rect(0x1eb6b38,(824,182,46,28),(824,182,84,28)); rect(0x1eb6b48,(870,182,46,28),(912,182,84,28)); rect(0x1eb6b58,(824,212,46,28),(824,212,84,28))
    rect(0x1eb6b68,(824,330,180,36),(824,330,260,36)); rect(0x1eb6b78,(824,360,180,36),(824,360,260,36))
    rect(0x1eb6a88,(310,5,120,36),(310,5,112,36)); rect(0x1eb6a98,(420,5,120,36),(422,5,144,36)); rect(0x1eb6aa8,(530,5,170,36),(566,5,150,36))
    for i,st in ((2,(8,50,0,66,30,2,0)),(3,(8,86,0,100,30,2,0)),(4,(8,40,0,56,80,2,0)),(10,(10,120,2,140,100,2,0)),(11,(10,120,2,140,100,2,0))):
        struct.pack_into('<7i',e.d,e.va2o(0x1e8c9f8+28*i),*st)
    # Titles: 1024 -> 1324 wide, title columns wide enough for the longest title (261 px)
    immf(0x4e7c0a,0x400,1324)
    cw=[110,268,292,130,90,80,80,80,80]; ow=[90,110,130,130,90,90,90,90,90]; ox=1; nx=1; vl=[]
    for k in range(9):
        rect(0x1eb7b18+16*k,(ox,24,ow[k],10),(nx,24,cw[k],10))
        o=e.va2o(0x1eb7ba8+16*k); x,y,w,h=struct.unpack_from('<4i',e.d,o); assert y==5 and ox<x<ox+ow[k]
        struct.pack_into('<4i',e.d,o,nx+(x-ox),5,cw[k]-(ow[k]-w),h)
        rc(0x1e8c5f0,3+k,(nx+48,None,cw[k],None),0x1e8c6b0,(5,cw[k]-10,2,0,0,0,4))
        ox+=ow[k]; nx+=cw[k]; vl.append(nx-4)
    for va,old,new in zip((0x4e8ace,0x4e8ae7,0x4e8af7,0x4e8b07,0x4e8b17,0x4e8b27,0x4e8b37,0x4e8b47),(0x57,0xc5,0x147,0x1c9,0x223,0x27d,0x2d7,0x331),vl): immf(va,old,new)
    rect(0x1eb7c38,(0,0,928,30),(0,0,1228,30)); immf(0x4e867f,0x3a0,0x3a0+300); immf(0x4e89bf,0x390,0x390+300); immf(0x4e8a9c,0x390,0x390+300)
    immf(0x4e79c1,0xce,1+110+268+6)                                                # current -> new arrow
    for k in range(5): rect(0x1eb7c48+16*k,(124+110*k,15,110,36),(124+136*k,15,130,36))
    rect(0x1eb7c98,(912,5,64,36),(1212,5,64,36))
    rc(0x1e8c5f0,1,(900,None,140,None),0x1e8c6b0,(8,66,2,88,40,1,0)); rc(0x1e8c5f0,2,(1050,None,140,None),0x1e8c6b0,(8,66,2,88,40,1,0))
    # city pop-up (type 7, 0x71d400): 306 -> 420 wide
    setsz(7,(306,96),(420,96))
    for va,off,old,new in [(0x71d415,3,0x11a,396),(0x71d442,3,0x7a,180),(0x71d458,2,0x8e,200),(0x71d461,3,0x70,208),
                           (0x71d485,3,0x48,94),(0x71d49b,2,0x5c,110),(0x71d4a4,3,0x3e,78),(0x71d4ba,2,0xa2,192),(0x71d4c3,3,0x3e,86),(0x71d4d9,2,0xe8,282),(0x71d4e2,3,0x3e,126),
                           (0x71d50b,3,0x28,60),(0x71d524,2,0x8e,200),(0x71d532,3,0x28,60),(0x71d555,3,0x28,62),
                           (0x71d570,2,0x5c,110),(0x71d57a,3,0x28,54),(0x71d595,2,0xa2,192),(0x71d59f,3,0x28,60),(0x71d5ba,2,0xe8,282),(0x71d5c4,3,0x28,44),
                           (0x71d5f6,3,0x28,76),(0x71d614,2,0x38,92),(0x71d621,3,0x58,142),(0x71d65b,2,0x94,242),(0x71d668,3,0x78,166),
                           (0x71d68b,2,0x36,78),(0x71d69b,3,0x50,110),(0x71d6bb,2,0xb8,268),(0x71d6cb,3,0x46,80),
                           (0x71d6eb,2,0x36,74),(0x71d71b,2,0x86,166),(0x71d747,2,0xcc,256),(0x71d771,2,0x112,330)]:
        imm(va,off,old,new)
    # Council officer pop-up (type 17, 0x71fc30): 324 -> 424 wide
    setsz(17,(324,266),(424,266))
    for va,off,old,new in [(0x71fc4a,3,0x130,0x194),(0x71fc77,3,0x82,138),(0x71fc8d,2,0x9a,158),(0x71fc96,3,0x78,254),
                           (0x71fcba,3,0x52,120),(0x71fcd0,2,0x66,146),(0x71fcd9,3,0x52,120),(0x71fcef,2,0xc0,280),(0x71fcf8,3,0x52,132),
                           (0x71fd1b,3,0x8e,206),(0x71fd3e,3,0x12c,400),(0x71fd88,2,0x9a,158),(0x71fd96,3,0x28,82),
                           (0x71fdd2,2,0x66,146),(0x71fdf8,2,0xc0,280),(0x71fdfe,1,0x28,50),
                           (0x71fea6,2,0x67,62),(0x71feba,3,0x28,84),(0x71fed8,2,0xd5,246),(0x71fee5,3,0x3c,160),
                           (0x71ff0d,2,0x40,86),(0x71ff4a,2,0x9a,220),(0x71ff87,2,0xf4,354),
                           (0x71ffde,2,0xa2,222),(0x71ffeb,3,0x72,190),(0x720006,2,0xa4,224),(0x720014,3,0x50,122),(0x72002d,2,0xfe,372),
                           (0x72005a,2,0x36,64),(0x720067,3,0x64,150),(0x7200a7,3,0xf0,340),
                           (0x7200fd,3,0x36,70),(0x7201f6,3,0x28,56),(0x720230,3,0x46,86),(0x7204a4,3,0x50,120),(0x720454,3,0x28,88),
                           (0x72053f,3,0x3c,0x50)]:
        imm(va,off,old,new)
    codebytes(0x720308,'b928000000014df0','8345f0286a385990')        # Combo label width 56, faces still 40 apart
    codebytes(0x72037e,'83c12a','83c15e')                            # faces after 'Strong Foe'
    codebytes(0x720516,'8bd1c1e2042bd1','6bd114')
    # Council (battle preparation): label cells R 0x1e8d210 / S 0x1e8d2c0, 1024 wide
    for b,x in ((0,24),(4,674)):
        rc(0x1e8d210,b,(None,)*4,0x1e8d2c0,(8,80,2,96,164,0,2))                    # Attackers / Defenders
        rc(0x1e8d210,b+1,(x,None,152,None),0x1e8d2c0,(6,86,2,94,52,1,0))           # Main Army
        rc(0x1e8d210,b+2,(x+154,None,176,None),0x1e8d2c0,(6,112,2,120,50,1,0))     # Reinforcements
        rc(0x1e8d210,b+3,(x,None,70,None),0x1e8d2c0,(5,60,2,0,0,0,2))              # Officer
    rc(0x1e8d210,8,(None,)*4,0x1e8d2c0,(6,110,2,122,84,2,2))                       # Gambit Points
    rc(0x1e8d210,9,(None,)*4,0x1e8d2c0,(10,60,2,78,118,2,2))                       # Gambit
    rect(0x1e9be98,(124,94,130,36),(90,94,194,36)); rect(0x1e9bea8,(774,94,130,36),(740,94,194,36))
    for va in (0x1e9c088,0x1e9c0a8): rect(va,(5,0,60,36),(5,0,82,36))
    for va in (0x1e9c098,0x1e9c0b8): rect(va,(65,0,60,36),(87,0,102,36))
    rect(0x1e9c0c8,(559,17,64,36),(549,17,84,36))                                  # Confirm
    # Punish: Captive / Subordinate switch
    rect(0x1eba6c0,(0,0,64,36),(0,0,68,36)); rect(0x1eba6d0,(64,0,64,36),(68,0,102,36)); rect(0x1eba6e0,(136,15,128,36),(142,15,170,36))
    for i,st in ((0,(6,112,2,0,0,0,2)),(1,(6,110,2,122,62,1,0)),(2,(6,130,2,140,42,1,0)),(3,(6,130,2,140,42,1,0)),(4,(8,48,2,66,60,1,0))):
        struct.pack_into('<7i',e.d,e.va2o(0x1e8bce8+28*i),*st)
    # Battle Results: 'Battle Deaths' button
    rect(0x1e905d0,(24,-4,110,36),(24,-4,126,36)); rect(0x1e905e0,(134,-4,110,36),(154,-4,126,36))
    # officer list: Map button left of the Back button instead of under it
    imm(0x54141f,2,0x2fa,0xf0)
    # ---- test71: battle pop-ups (graphics: tools/relabel_battle_info.py / relabel_battle_ui.py)
    # unit pop-up (CBtlUnitFocusWindow): 196 -> 276 wide
    def pt(va,old,new):
        o=e.va2o(va); assert struct.unpack_from('<4i',e.d,o)==old,(hex(va),struct.unpack_from('<4i',e.d,o)); struct.pack_into('<4i',e.d,o,*new)
    pt(0x1ea5a88,(0,0,196,218),(0,0,276,218)); pt(0x1ea5a98,(0,0,196,182),(0,0,276,182))
    pt(0x1ea5aa8,(8,7,80,20),(8,7,130,20))                                   # officer name
    for k,x in enumerate((78,100,122,144,166)): pt(0x1ea5ab8+16*k,(x,9,20,16),(158+22*k,9,20,16))   # status icons
    pt(0x1ea5b08,(8,23,180,8),(8,23,260,8)); pt(0x1ea5b18,(8,93,180,8),(8,93,260,8))
    LW=[28,28,28,42,48,58]
    for k in range(6):                                                       # LDR WAR INT / Attack Defense Demolition
        ox=(10,72,134)[k%3]; nx=(10,98,186)[k%3]; y=64+16*(k//3)
        pt(0x1ea5b28+16*k,(ox,y,52,14),(nx,y,82,14)); pt(0x1ea5bc8+16*k,(ox,y,28,16),(nx,y,LW[k],16)); pt(0x1ea5c68+16*k,(ox+31,y,8,16),(nx+58,y,8,16))
    pt(0x1ea5b88,(10,47,83,14),(10,47,126,14)); pt(0x1ea5b98,(103,47,83,14),(142,47,126,14))       # Troops / Wounded
    pt(0x1ea5c28,(10,47,28,16),(10,47,44,16)); pt(0x1ea5c38,(103,47,28,16),(142,47,54,16))
    pt(0x1ea5cc8,(57,47,28,16),(93,47,28,16)); pt(0x1ea5cd8,(151,47,28,16),(225,47,28,16))
    pt(0x1ea5ba8,(88,102,73,14),(144,102,124,14)); pt(0x1ea5c48,(88,102,56,16),(146,102,84,16)); pt(0x1ea5ce8,(147,102,8,16),(246,102,8,16))   # Command Cost
    pt(0x1ea5bb8,(10,192,115,16),(10,192,190,16)); pt(0x1ea5c58,(10,192,32,16),(10,192,42,16)); pt(0x1ea5cf8,(45,192,80,16),(56,192,140,16))   # Target
    pt(0x1ea5d08,(4,119,188,36),(4,119,268,36)); pt(0x1ea5d18,(8,101,76,16),(8,101,128,16)); pt(0x1ea5d28,(14,121,168,32),(14,121,248,32))     # tactic
    for k in range(10): pt(0x1ea5d38+16*k,(8+36*(k%5),155+18*(k//5),36,16),(6+53*(k%5),155+18*(k//5),52,16))                                 # skills
    pt(0x1ea5dd8,(10,31,83,14),(10,31,104,14)); pt(0x1ea5de8,(65,31,28,16),(42,31,66,16)); pt(0x1ea5df8,(10,31,28,16),(10,31,28,16))           # Line
    pt(0x1ea5e08,(103,31,83,14),(120,31,148,14)); pt(0x1ea5e18,(145,31,42,16),(178,31,98,16)); pt(0x1ea5e28,(103,31,28,16),(120,31,58,16))     # Unit Type
    imm(0x48339a,3,0x50,130)                                                 # name text boxes
    for va in (0x483454,0x4834b7,0x4834de,0x483510,0x48353c): imm(va,3,0x64,140)
    # camp pop-up: 232 -> 352 wide (cells follow the sprite size); headquarters pop-up numbers
    immf(0x483af6,0xe8,352); immf(0x483b01,0xe8,352); immf(0x483d9b,0x8f,218)
    immf(0x4842d0,0x43,112); immf(0x48430b,0xb3,288)
    # tactic announcement: 300 -> 366 wide (the description picture is 248 wide now)
    immf(0x468ef3,0x12c,366); immf(0x468f3f,0x12c,366); immf(0x4691f1,0x64,160)
    # unit cards: tactic names from a grid of 8 rows x 11 columns of 56x32 cells (was 32 x 3 of 40x32), drawn at x 4 (was 12)
    codebytes(0x42fa41,'c1e805','c1e803'); codebytes(0x42fa44,'8d0c80','6bc807'); codebytes(0x42fa50,'83e01f','83e007')
    imm(0x42fa7c,1,0x28,56); imm(0x42fa95,1,0xc,4); immf(0x42fa9a,0x28,56)
    codebytes(0x4300c4,'c1e805','c1e803'); codebytes(0x4300c7,'8d0480','6bc007'); codebytes(0x4300d6,'83e71f','83e707')
    imm(0x4300e9,1,0x28,56); imm(0x4300fa,3,0xc,4)
    # ---- test72
    # 'Choose Origin' buttons (0x6372f0): the game joins up to 3 city names in 17-byte buffers -> 128-byte buffers, ", " between names
    patch(e,0x6373d6,asm(f'jmp {L["orig"]:#x}',0x6373d6))
    for va,n_,old in ((0x637611,'origA','8d44244c'),(0x637625,'origB','8d442460')):
        o=e.va2o(va); assert e.d[o:o+5]==bytes.fromhex(old+'e8'); patch(e,va,asm(f'call {L[n_]:#x}',va)+b'\x90'*4)
    # Council: Confirm used fixed 64 px pictures -> the stretchable button (same as Change)
    o=e.va2o(0x45adf9); assert e.d[o:o+6]==bytes.fromhex('8b8b60020000')
    patch(e,0x45adf9,asm('mov eax, dword ptr [ebx+0x260]; mov ecx, 0x16a; call 0x7242b0; jmp 0x45ae41',0x45adf9))
    for b in (0,4):
        rc(0x1e8d210,b+1,(None,)*4,0x1e8d2c0,(0,86,2,94,52,1,0)); rc(0x1e8d210,b+2,(None,)*4,0x1e8d2c0,(0,112,2,120,50,1,0))
    # Diplomacy header cells
    for i,rt,st in ((0,(24,214),(4,100,2,112,92,2,2)),(1,(242,166),(4,108,2,120,42,1,0)),(2,(412,106),(6,46,2,60,36,1,0)),(3,(522,114),(6,44,2,58,46,1,0)),(4,(640,120),(6,72,2,86,24,1,0)),
                    (5,(24,214),(4,100,2,112,92,2,0)),(6,(242,120),(6,44,2,58,48,1,0)),(7,(24,214),(0,106,2,112,92,2,0)),(8,(242,120),(6,44,2,58,48,1,0))):
        rc(0x1e8cf40,i,(rt[0],None,rt[1],None),0x1e8cfd0,st)
    # force pop-up (type 12, 0x71dca0): 438 -> 554 wide
    setsz(12,(438,120),(554,120)); imm(0x71dcc4,1,0x19c,528)
    for va,off,old,new in [(0x71dd12,3,0x52,158),(0x71dd28,2,0x67,179),(0x71dd31,3,0x48,84),(0x71dd47,2,0xb7,271),(0x71dd50,3,0x52,90),(0x71dd66,2,0x111,369),(0x71dd6f,3,0x48,70),(0x71dd85,2,0x161,447),(0x71dd8e,3,0x48,94),
                           (0x71ddb1,3,0x7a,172),(0x71ddc7,2,0x9e,191),(0x71ddd4,3,0x7a,172),(0x71ddea,2,0x12a,369),(0x71ddf7,3,0x7a,172),(0x71de1a,3,0x3e,124),
                           (0x71de3f,3,0x28,108),(0x71de58,2,0x67,179),(0x71de62,3,0x28,46),(0x71de7b,2,0xb7,271),(0x71de85,3,0x28,44),(0x71de9e,2,0x111,369),(0x71dea8,3,0x28,40),(0x71dec4,2,0x161,447),(0x71deca,1,0x28,90),
                           (0x71df08,2,0x9e,191),(0x71df26,2,0x12a,369),(0x71df9a,3,0x50,200),
                           (0x71dfba,2,0x37,125),(0x71dfca,3,0x28,44),(0x71dfea,2,0x91,231),(0x71e01a,2,0xe1,319),(0x71e04a,2,0x13b,407),(0x71e07a,2,0x18b,509),
                           (0x71e0aa,2,0x37,103),(0x71e0da,2,0xc8,281),(0x71e10a,2,0x154,459),(0x71e164,2,0x37,115)]:
        imm(va,off,old,new)
    o=e.va2o(0x50b4ac); assert e.d[o]==0xe8; patch(e,0x50b4ac,asm(f'call {L["tleft"]:#x}',0x50b4ac))
    codebytes(0x72efae,'8b452099'+'2bc2d1f8034518'+'6a02'+'8bf7'+'895d98895d9c895db8895dbc','')   # placeholder check
    patch(e,0x72efae,asm(f'jmp {L["plate"]:#x}',0x72efae))
    # tech pop-up (type 23, 0x71ebf0): title box 100 -> 350 px
    imm(0x71eca2,3,0x64,0x15e)
    # city panel Tech tab: 9 tech buttons (rects x,y,w,h at 0x1f34628) 84 -> 124 wide, second column x 92 -> 136
    for k in range(9):
        va=0x1f34628+16*k; x,y,w,h=struct.unpack_from('<4i',e.d,e.va2o(va)); assert w==84 and x in (8,92)
        struct.pack_into('<4i',e.d,e.va2o(va),8 if x==8 else 136,y,124,h)
    o=e.va2o(0x1d7b7e8); assert e.d[o:o+7]==bytes.fromhex('8bc3e8')+e.d[o+3:o+7]; patch(e,0x1d7b7e8,asm(f'jmp {L["btnstretch"]:#x}',0x1d7b7e8)+b'\x90\x90')   # image widgets: stretch the 84 px tech buttons to 124
    # ---- test75
    def sty(S,i,st): struct.pack_into('<7i',e.d,e.va2o(S+28*i),*st)
    def tab(va,rows):                          # consecutive rects: (old, new)
        for k,(a,b) in enumerate(rows): rect(va+16*k,a,b)
    # folder tabs (104x48): the label stays inside the slanted ends (condensed if needed)
    o=e.va2o(0x53709e); assert e.d[o:o+7]==bytes.fromhex('899424a8000000'); patch(e,0x53709e,asm(f'jmp {L["tabtxt"]:#x}',0x53709e)+b'\x90\x90')
    # Officer Encyclopedia
    imm(0x685325,1,0x1e52320,newstr(' (')); imm(0x685382,1,0x1e4e63c,0x1e4e660)     # name (style), as in Officer Info
    imm(0x6855c9,1,0x1e4ac10,newstr('%s'))                                           # no kana reading
    for i in range(1,5): btn(0x1e7f040,i,(221,None,180,None)); sty(0x1e7f0c0,i,(10,60,0,90,70,1,0))   # LDR WAR INT POL
    for i in (5,6): btn(0x1e7f040,i,(411,None,220,None)); sty(0x1e7f0c0,i,(8,64,0,78,136,0,0))         # Father / Mother
    btn(0x1e7f040,7,(221,None,264,None)); sty(0x1e7f0c0,7,(10,84,0,104,156,0,0))                       # Unit Type
    rect(0x1f13900,(441,263,120,28),(501,263,136,28)); rect(0x1f13910,(261,303,60,28),(217,303,84,28))  # tactic, 5x4 skill grid
    rect(0x1f13960,(23,458,110,36),(16,458,136,36))                                                      # Switch Face
    rect(0x1f139b0,(32,122,116,320),(6,122,142,320)); rect(0x1f139c0,(10,2,80,20),(8,2,116,20)); rect(0x1f139d0,(0,24,100,8),(0,24,126,8)); rect(0x1f139e0,(0,0,116,32),(0,0,142,32))   # officer list
    rect(0x1f13950,(10,8,440,332),(10,4,440,342))                                                        # biography: 14 lines
    # Assign officer: header cells, skill tags on the portrait cards ('Contacts' needs more than 'Collect')
    btn(0x1e8cbc0,0,(None,None,150,None)); sty(0x1e8cbe0,0,(10,130,2,0,0,0,2))
    o=e.va2o(0x1e8cc18); assert struct.unpack_from('<6i',e.d,o)==(210,40,0,1,250,560); struct.pack_into('<6i',e.d,o,210,62,0,1,280,530)
    rect(0x1f07110,(8,89,40,24),(2,89,42,24)); rect(0x1f07120,(48,89,40,24),(44,89,50,24)); rect(0x1f07130,(8,89,80,24),(4,89,88,24))
    rect(0x1eb5968,(80,171,40,24),(72,171,42,24)); rect(0x1eb5978,(120,171,40,24),(114,171,52,24))
    # city screen: details panel 188 -> 268 wide
    o=e.va2o(0x6eda07); assert e.d[o]==0xe8; patch(e,0x6eda07,asm(f'call {L["cdframe"]:#x}',0x6eda07))
    immf(0x6ef71c,188,268); immf(0x6ef752,188,268)
    tab(0x1f32a78,[((22,61,140,68),(22,61,226,68)),((23,31,40,20),(17,31,78,20)),((70,31,44,20),(108,31,66,20)),
        ((11,139,40,20),(11,139,70,20)),((92,139,80,20),(172,139,80,20)),((11,164,40,20),(11,164,70,20)),((92,164,80,20),(172,164,80,20)),
        ((11,189,40,20),(11,189,70,20)),((92,189,80,20),(172,189,80,20)),((11,214,40,20),(11,214,70,20)),((92,214,80,20),(172,214,80,20)),
        ((11,244,60,20),(11,244,110,20)),((82,244,90,20),(142,244,110,20)),((51,269,120,20),(61,269,191,20)),
        ((11,304,100,20),(11,304,160,20)),((132,304,40,20),(192,304,60,20)),((21,329,151,20),(61,329,191,20))])
    n=0                                                                                                   # its labels: centred -> left aligned
    for m_ in re.finditer(rb'\xd1\xf8\x6a\x02\x8d\xb5',bytes(e.d[e.va2o(0x6edd00):e.va2o(0x6ee800)])):
        o=e.va2o(0x6edd00)+m_.start(); e.d[o:o+4]=b'\x31\xc0\x6a\x00'; n+=1
    assert n==3,n
    # build bar: Expand card label, City Technology button; build cards (88x88): facility names
    for va in (0x6ed505,0x6ed45e): codebytes(va,'8d4309','8d4304')
    for va in (0x6ed508,0x6ed486): immf(va,0x46,0x50)
    immf(0x6ecaab,0x39e,908); immf(0x6ecab9,0x82,148)
    rect(0x1f071d0,(14,7,60,20),(3,7,82,20))
    # facility pop-up (type 18, 0x71e7d0 + 0x71eee0): 244 -> 404 wide
    setsz(18,(244,340),(404,340))
    for va,old,new in ((0x71e809,0x3c,200),(0x71e839,0xcc,376),(0x71e860,0x7a,180),(0x71e88b,0x50,112),(0x71e8ab,0x5e,130),(0x71e8ba,0x28,56),(0x71e8ff,0x52,112),(0x71e92a,0x50,112),
                       (0x71e968,0x60,130),(0x71e975,0x3c,84),(0x71e9ae,0x9c,218),(0x71e9bb,0x3c,84),(0x71ea0f,0xca,376),(0x71ea32,0x78,240),(0x71ea5e,0xa4,310),(0x71ea6e,0x32,70),
                       (0x71eabc,0xcc,376),(0x71eae3,0xb4,356),(0x71eff8,0x50,200),(0x71f01d,0xea,394),(0x71f0d1,0x68,186),(0x71f13a,0x68,186)): immf(va,old,new)
    codebytes(0x71f0b1,'996bf6762bc28bf8d1ff6bff1a','69f6c2000000d1f86bf81a')     # tech grid: columns 194 apart
    immf(0x71eb92,0x64,320)                                                       # tech tooltip title
    # City Technology screen: Technology cards (title font 24 -> 20, wider)
    codebytes(0x61a34e,'b901000000','b900000000'); immf(0x61a282,0x33,42); immf(0x61a290,0x78,146)
    # ... Basic / Military tabs: cells R 0x1e81750 / S 0x1e819a0
    CT=[(1,(331,170),(8,58,0,72,94,0,0)),(2,(321,172),(8,60,0,74,94,0,0)),(3,(321,172),(8,60,0,74,94,0,0)),(4,(321,172),(8,60,0,74,94,0,0)),
        (6,(495,150),(8,66,0,84,56,1,0)),(7,(495,150),(8,66,0,84,56,1,0)),(8,(495,150),(8,66,0,84,56,1,0)),(5,(647,160),(8,64,0,84,66,1,0)),(9,(647,160),(8,64,0,84,66,1,0)),
        (22,(627,180),(8,104,0,118,54,1,0)),(25,(627,180),(8,104,0,118,54,1,0))]
    CT+=[(i,(191 if i<16 else 411,230 if i<16 else 214),(8,124,0,138,88 if i<16 else 74,0,0)) for i in range(10,22)]
    CT+=[(i,(671,136),(10,56,0,70,58,1,0)) for i in (23,24,26,27)]
    CT+=[(35,(170,270),(8,60,0,74,186,1,0)),(36,(444,270),(8,80,0,92,168,1,0))]
    CT+=[(i,(x,152),(6,88,0,96,48,1,0)) for i,x in ((28,170),(31,170),(29,324),(32,324),(30,478),(33,478))]+[(34,(632,166),(4,110,0,114,46,1,0))]
    for i,(x,w),st in CT: rc(0x1e81750,i,(x,None,w,None),0x1e819a0,st)
    tab(0x1f027b0,[((501,14,88,28),(505,14,76,28)),((591,14,48,28),(583,14,50,28)),((641,14,48,28),(635,14,66,28)),((691,14,48,28),(703,14,46,28))])   # Major City / Capital / Front Line / Cut Off
    # ---- test76
    # exact centring / right alignment (the unit count was up to a character off)
    o=e.va2o(0x1d7844e); assert e.d[o]==0xe8 and bytes(e.d[o+5:o+16])==bytes.fromhex('8b4e20030b0fafc18b4d08'); patch(e,0x1d7844e,asm(f'call {L["mexact"]:#x}; mov ecx, dword ptr [ebp+8]',0x1d7844e)); e.d[o+8:o+16]=b'\x90'*8
    o=e.va2o(0x1d782a8); assert e.d[o]==0xe8 and bytes(e.d[o+5:o+10])==bytes.fromhex('8bc80faf0b'); patch(e,0x1d782a8,asm(f'call {L["mexB"]:#x}',0x1d782a8)+b'\x90'*5)
    # bonus officers (IDs 1150-1299): the system save keeps the Japanese names of the first run -> replaced on access
    codebytes(0x59cdd0,'3ddb050000',asm(f'jmp {L["offget"]:#x}',0x59cdd0).hex())
    def offnames():
        import scen
        def tab584(p):
            d=open(p,'rb').read(); n=struct.unpack_from('<I',d,4)[0]; q=list(struct.unpack_from('<%dI'%n,d,12))+[len(d)]
            return next(scen.crypt(d[q[k]:q[k+1]]) for k in range(n) if q[k+1]-q[k]==438000)
        G='/mnt/user-data/uploads/San12WPK/PK/Scenario/'; T=[(tab584(G+f'Scenario{k}.dat'),tab584(f'out/PK/Scenario/Scenario{k}.dat')) for k in (0,1)]
        n=0
        for i in range(150):
            for v,(a,b) in enumerate(T):
                r=a[(1150+i)*292:][:16]; q=b[(1150+i)*292:][:16]; g,f=r[4:9].split(b'\0')[0],r[9:14].split(b'\0')[0]
                if not (g or f) or q[4:14]==r[4:14]: break
                z=lambda x:x[:2] if x[0] else b'\0\0'
                patch(e,ONT+32*i+16*v,g[:4].ljust(4,b'\0')+f[:4].ljust(4,b'\0')+z(q[4:])+z(q[9:])); n+=1
        return n
    n=offnames(); print('bonus officer names',n); assert n>=100
    # text input: word wrap at the real letter widths, cursor from the same layout
    codebytes(0x53b6dc,'393d5c287203',(asm(f'jmp {L["edcar"]:#x}',0x53b6dc)+b'\x90').hex())
    codebytes(0x53be7b,'a130287203',asm(f'call {L["edtxt"]:#x}',0x53be7b).hex())
    # Assign: check mark at a fixed place left of the lettering; policy value wider
    codebytes(0x4dc538,'8944241cc7442420080000008944242489442428','8944242489442428b00889442420b0058944241c')
    codebytes(0x4dc51a,'c744242c28000000','c744242c05000000')
    btn(0x1e8cbc0,1,(None,None,None,None)); sty(0x1e8cbe0,1,(10,80,2,104,136,0,0))
    o=e.va2o(0x1e8cc18); assert struct.unpack_from('<6i',e.d,o)==(210,62,0,1,280,530); struct.pack_into('<6i',e.d,o,258,62,0,1,328,462)
    # Create District
    D=0x1e8bd78; Y=0x1e8bf58
    rc(D,0,(24,11,250,36)); btn(0x1eb9f80,0,(274,11,64,36)); btn(0x1eb9f80,1,(348,11,64,36))
    for i,y in ((1,57),(2,95)): rc(D,i,(24,y,242,36),Y,(6,104,0,114,126,0,2))
    for k in range(7): btn(0x1eba070,k,(270+124*(k%4 if k<4 else k-4),57 if k<4 else 95,124,36))
    rect(0x1eba0e0,(254,65,410,36),(265,57,506,36)); rect(0x1eba0f0,(254,105,310,36),(265,95,382,36))
    rect(0x1e8c318,(34,163,520,20),(34,144,520,20))
    rc(D,3,(24,168,130,36),Y,(6,118,0,0,0,0,2)); rc(D,4,(24,205,130,36),Y,(6,118,0,0,0,0,2))
    for k in range(6): btn(0x1eb9f80,2+k,(160+101*k,168,36,36)); rc(D,5+k,(198+101*k,168,62,36),Y,(2,58,0,0,0,0,8))
    for k in range(7):
        x,y=160+151*(k%4),205 if k<4 else 242
        btn(0x1eb9f80,8+k,(x,y,36,36)); rc(D,11+k,(x+38,y,168 if k==6 else 113,36),Y,(4,160 if k==6 else 108,0,0,0,0,8))
    rect(0x1eba170,(24,51,732,10),(24,47,742,10)); rect(0x1eba180,(24,141,732,10),(24,133,742,10)); rect(0x1eba190,(24,271,732,10),(24,280,742,10)); rect(0x1eba1a0,(766,15,10,386),(776,15,10,386))
    rc(D,18,(24,286,130,36),Y,(6,118,0,0,0,0,2))
    rc(D,19,(160,289,150,30),Y,(10,130,2,0,0,0,4)); rc(D,20,(614,289,130,30),Y,(10,110,2,0,0,0,4))
    rc(D,21,(44,326,80,30)); rc(D,22,(44,364,80,30))
    for k,(x,y) in enumerate(((124,325),(634,325),(124,365),(634,365))): rect(0x1eba100+16*k,(x,y,110,36),(x,323 if y==325 else 361,110,36))
    rect(0x1eba140,(234,325,400,36),(234,323,400,36)); rect(0x1eba150,(234,365,400,36),(234,361,400,36))
    # officer / force lists: names clear of the scroll bar
    for a in (0x1f05140,0x1f02fb0,0x1f03610): tab(a,[((32,42,116,320),(6,42,142,320)),((0,24,100,8),(0,24,126,8)),((10,2,80,20),(8,2,116,20)),((0,0,116,32),(0,0,142,32))])
    # Officer Info: Basic
    R=0x1e801b0; Y=0x1e80340
    for i in (0,1,2): rc(R,i,(381,None,152,None),Y,(8,54,0,66,84,0,0))
    for i in (3,4,5,6): rc(R,i,(533,None,112,None),Y,(6,42,0,50,30,1,0))
    immf(0x62606d,0x64,80); immf(0x626074,0x28,32)
    rc(R,7,(533,None,112,None),Y,(6,48,0,58,50,1,0))
    for i in (8,9,10,11): rc(R,i,(645,None,176,None),Y,(6,56,0,68,104,1 if i==11 else 0,0))
    for i in (12,13,14,15,16): rc(R,i,(821,None,190,None),Y,(6,78,0,90,96,0 if i in (12,14) else 1,0))
    rect(0x1f05250,(381,223,120,28),(381,211,140,28)); rc(R,17,(527,207,484,36),Y,(0,0,2,8,468,0,8))
    for i,st in ((18,(6,78,0,88,104,0,0)),(19,(6,114,0,124,68,1,0)),(20,(6,114,0,124,68,1,0))): rc(R,i,(381,245+30*(i-18),200,36),Y,st)
    rect(0x1f05260,(566,263,60,28),(591,247,84,28)); immf(0x6269b0,7,5)
    # Biography
    for i in (0,1): rc(0x1e80300,i,(421,None,168,None),0x1e80590,(8,56,0,70,92,0,0))
    rc(0x1e80300,2,(585,None,400,None),0x1e80590,(8,100,0,116,88,0,0)); rc(0x1e80300,3,(585,None,304,None),0x1e80590,(8,100,0,116,88,0,0))
    for a,m_ in ((0x1e80664,3),(0x1e80694,2)):
        for k in range(m_): rect(a+16*k,(90+100*k,80,0,int(k>0)),(116+96*k,86,0,int(k>0)))
    imm(0x62619d,1,0x1e57994,newstr('Sworn Brother'))
    # Gambit
    immf(0x625a81,0x1b,12); immf(0x625aa7,0x78,156)
    immf(0x6257a9,0x28,86); immf(0x6257b3,0x167,392); immf(0x6257cd,0x1e,40)
    # Force Info: Basic
    R=0x1e80a60; Y=0x1e80cc0
    F=[(0,191,220,(30,180,0,0,0,0,2)),(1,413,250,(8,44,0,58,186,0,0)),(2,665,150,(8,50,0,64,76,1,0)),(3,817,130,(8,44,0,58,60,1,0))]
    F+=[(i,311,176,(8,88,0,102,68,1 if i in (6,7) else 0,0)) for i in (4,5,6,7)]+[(i,489,160,(8,66,0,80,72,1,0)) for i in (8,9)]
    F+=[(i,651,180,(8,98,0,110,62,1,0)) for i in (10,11,12,13)]+[(i,833,180,(8,98,0,110,62,1,0)) for i in (14,15,16)]
    F+=[(17,191,144,(4,78,0,84,56,1,0)),(18,335,148,(4,82,0,88,56,1,0)),(19,483,160,(4,88,0,96,58,1,0)),
        (20,191,144,(4,78,0,84,56,1,0)),(21,335,148,(4,82,0,88,56,1,0)),(22,483,124,(4,60,0,66,54,1,0)),(23,607,192,(4,128,0,134,54,1,0)),
        (24,191,170,(4,98,0,104,62,1,0)),(25,361,440,(6,108,0,120,310,0,0)),(26,191,186,(6,64,0,78,100,1,0)),(27,191,186,(6,64,0,78,100,1,0)),
        (28,377,232,(6,106,0,116,110,0,0)),(29,377,232,(6,106,0,116,110,0,0)),(30,609,192,(4,62,0,70,116,2,0)),(31,609,192,(4,62,0,70,116,2,0))]
    for i,x,w,st in F: rc(R,i,(x,None,w,None),Y,st)
    tab(0x1e81180,[((130,120,2,0),(120,200,2,0)),((270,60,2,1),(334,96,2,1)),((70,40,2,0),(78,46,2,0)),((130,60,2,1),(126,56,2,1)),((110,40,2,0),(116,48,2,0)),((170,60,2,1),(166,62,2,1))])
    # ... Technique
    rc(0x1e80c60,1,(311,None,262,None),0x1e81040,(8,100,0,120,134,0,0)); rc(0x1e80c60,2,(577,None,190,None),0x1e81040,(8,118,0,134,46,1,0))
    for i in (3,4,5): rc(0x1e80c60,i,(301,None,92,None),0x1e81040,(4,84,2,0,0,2,2))
    imm(0x61d36a,1,0x1e57a40,newstr('In Research'))
    pt(0x1f06148,(33,6,80,20),(6,6,132,20))
    # City Technology map: list, legend
    rect(0x1eb3f10,(69,64,136,320),(17,64,188,320)); rect(0x1eb3f20,(0,22,120,32),(0,22,172,32)); rect(0x1eb3f30,(0,0,120,32),(0,0,172,32)); rect(0x1eb3e40,(0,0,116,32),(0,0,168,32)); rect(0x1eb3e30,(10,2,80,20),(8,2,140,20))
    rect(0x1eb3f50,(48,32,168,30),(27,32,168,30)); rect(0x1eb3f60,(48,32,168,30),(27,32,168,30))
    imm(0x4d56d0,3,0x1e58730,newstr('Acquired')); immf(0x4fd3d5,0x33,46); immf(0x4fd3dc,0x50,98)
    # Save / Load: title ends before the difficulty tag; tag and Total Time wider
    codebytes(0x687ac1,'8b0d28efe701','b9f8ffffff'); rect(0x1e7ef20,(899,55,84,28),(932,55,88,28)); rect(0x1e7ef30,(921,58,40,20),(935,58,82,20))
    rect(0x1e7ef90,(572,384,60,20),(558,384,86,20)); rect(0x1e7efa0,(642,384,90,20),(648,384,98,20))
    # ---- test78
    codebytes(0x1d78207,'e8b43c9cfe',asm(f'jmp {L["btnc"]:#x}',0x1d78207).hex())                # buttons, tabs, skill plates: exact centring
    # Reward: item pop-up (type 13, 0x71e1b0) 236 -> 324 wide; Target Officer label
    setsz(13,(236,92),(324,92))
    for va,old,new in ((0x71e1c5,0xc8,296),(0x71e1f1,0x8e,296),(0x71e215,0x7a,198),(0x71e22b,0x8e,218),(0x71e234,0x52,92),(0x71e25d,0x28,56),(0x71e280,0x50,110),
                       (0x71e299,0x8e,218),(0x71e2a3,0x28,48),(0x71e2d5,0x78,296),(0x71e2f5,0x36,72),(0x71e305,0x64,234),(0x71e325,0x5e,130),(0x71e335,0x28,82),(0x71e355,0xb8,268)): immf(va,old,new)
    sty(0x1e8c9f8,0,(6,112,0,122,88,2,0))
    for i in range(5,10): sty(0x1e8c9f8,i,(8,60,0,74,80,0,0))
    # Assign (domestic): left panel - skill plate above its effect text; map tags (46 px sprites); officer card tags = the same sprites
    tab(0x1f30538,[((16,280,48,28),(14,268,92,28)),((67,272,105,44),(14,296,158,22)),((16,330,48,28),(14,321,92,28)),((67,326,105,44),(14,349,158,22))])
    immf(0x6dae0e,0x64,158); immf(0x6dae16,0x2a,22)
    o=e.va2o(0x6dad66); assert e.d[o]==0xe8; patch(e,0x6dad66,asm(f'call {L["ctag"]:#x}',0x6dad66))
    pt(0x1f30f48,(0,0,110,72),(0,0,138,72)); pt(0x1f31068,(42,43,32,16),(42,43,46,16)); pt(0x1f31078,(74,43,32,16),(89,43,46,16))
    o=e.va2o(0x62f0b9); assert e.d[o]==0xe8; patch(e,0x62f0b9,asm(f'call {L["cardtag"]:#x}',0x62f0b9))
    # Created Forces
    tab(0x1f12fb8,[((21+254*(k%4),276+40*(k//4),130,36),(13+254*(k%4),276+40*(k//4),128,36)) for k in range(8)])
    for k in range(8): sty(0x1e7f1c8,k,(6,94,0,102,22,1,0))
    tab(0x1f13098,[((116+254*k,327,16,16),(119+254*k,327,16,16)) for k in range(4)]); tab(0x1f130d8,[((111+254*k,321,26,26),(114+254*k,321,26,26)) for k in range(4)])
    tab(0x1f13118,[((136+254*(k%4),276+40*(k//4),110,36),(141+254*(k%4),276+40*(k//4),110,36)) for k in range(8)])
    for k in range(4): tab(0x1f13220+48*k,[((30+254*k,244,80,20),(16+254*k,244,86,20)),((140+254*k,244,40,20),(104+254*k,244,56,20)),((200+254*k,244,40,20),(168+254*k,244,80,20))])
    # City Technology, Basic: header cells and tags re-spaced, income cells end before the map
    rc(0x1e81750,0,(191,None,122,None),0x1e819a0,(6,110,0,0,0,0,2)); rc(0x1e81750,1,(315,None,160,None),0x1e819a0,(6,58,0,72,86,0,0))
    tab(0x1f027b0,[((505,14,76,28),(480,14,76,28)),((583,14,50,28),(559,14,52,28)),((635,14,66,28),(614,14,76,28)),((703,14,46,28),(693,14,54,28))])
    for i in range(16,22): rc(0x1e81750,i,(411,None,206,None),0x1e819a0,(8,120,0,132,72,0,0))
    for i in (22,25): rc(0x1e81750,i,(619,None,174,None),0x1e819a0,(6,104,0,114,54,1,0))
    for i in (23,24,26,27): rc(0x1e81750,i,(663,None,130,None),0x1e819a0,(10,56,0,70,54,1,0))
    codebytes(0x5b4549,'405083c10451',(asm(f'jmp {L["facs"]:#x}',0x5b4549)+b'\x90').hex())       # "Recruiting Lv1", as on the city map
    # build cards: short names, clear of the frame
    rect(0x1f071d0,(3,7,82,20),(6,7,76,20))
    codebytes(0x630193,'83c4048bf8',asm(f'call {L["fcard"]:#x}',0x630193).hex())
    # ---- test79: glossary
    codebytes(0x6146e8,'8d04bf03c0',asm(f'call {L["gladv"]:#x}',0x6146e8).hex())
    codebytes(0x614446,'0f8d52030000','90'*6)                                                   # no break after 50 characters: lines are wrapped in the text (tools/glossary.py)
    codebytes(0x612a10,'578bf88bc6',asm(f'jmp {L["glidx"]:#x}',0x612a10).hex())
    # ---- test80
    imm(0x55c595,1,0x1e58730,newstr('Acquired'))                                    # City Technology report: Event
    # city pop-ups on the small map: name box 40 -> 86 (types 8 Sortie, 9 / 10 Duration, 19 Active Gambits)
    setsz(8,(249,44),(297,44)); setsz(9,(172,44),(220,44)); setsz(10,(172,44),(220,44)); setsz(19,(266,65),(374,65))
    for va,old,new in ((0x71d7dd,0x3c,86),(0x71d826,0x4e,107),(0x71d856,0x4e,107),(0x71d8c2,0xbd,237),
                       (0x71d908,0x3b,107),(0x71d936,0x3b,107),(0x71d974,0x28,86),(0x71d9a1,0x8d,189),(0x71d9d8,0x3b,107),(0x71da06,0x3b,107),(0x71da44,0x28,86),(0x71da71,0x8d,189),
                       (0x7206ab,0x28,86),(0x7206c9,0x3b,107),(0x720736,0xce,254),(0x720783,0x64,126),(0x720797,0x72,144),(0x7207a4,0x50,142),(0x7207e3,0xca,292),(0x7207f1,0x28,44),(0x720805,0xf4,342)): immf(va,old,new)
    # Sortie / reinforcement header: target army 168 px, city name 40 -> 88 px, Troops after it
    for i in (0,6): rc(0x1e8b558,i,(None,None,356,None),0x1e8b768,(8,62,2,84,168,0,2)); rc(0x1e8b558,i+1,(360,None,None,None))
    for i in (0,2): pt(0x1e8bb08+16*i,(230,23,40,20),(260,23,88,20))
    # battle gambit pop-up (0x47a5c0): 206 -> 278 wide (own side), 174 -> 272 (enemy); the description picture is 248 wide
    for va,old,new in ((0x47a66c,0xce,278),(0x47a687,0xba,258),(0x47a644,0xae,272),(0x47a65f,0x9a,250),(0x47a82e,0x78,200),(0x47aa3c,0x19,14),(0x47ab0e,0x50,148),(0x47ac11,0x7e,198)): immf(va,old,new)
    # officer detail screen (0x5165a0: Captive Handling, employment): cells wide enough for the English values
    for i,rt,st in ((2,(361,196),(8,72,2,88,98,0,0)),(3,(563,190),(8,56,2,74,106,0,0)),(4,(759,150),(10,60,2,90,40,1,0)),(9,(361,262),(8,84,2,100,152,0,0)),(11,(361,676),(8,62,2,90,98,0,0))):
        rc(0x1e8ad80,i,(rt[0],None,rt[1],None),0x1e8ae80,st)
    pt(0x1e8ae40,(210,80,0,1),(210,98,0,1)); pt(0x1e8ae50,(310,80,0,1),(330,98,0,1)); pt(0x1e8ae60,(410,80,0,1),(450,98,0,1)); pt(0x1e8ae70,(510,80,0,1),(570,98,0,1))
    for k in range(20): pt(0x1ebbb30+16*k,(391+80*(k%7),280+30*(k//7),80,28),(361+88*(k%7),280+30*(k//7),88,28))
    codebytes(0x516d1c,'8b480483c104',(asm(f'call {L["gshort"]:#x}',0x516d1c)+b'\x90').hex())
    # ---- test81: text entry boxes - real letter widths, word wrap inside the box, cursor / clicks / up / down from the same layout, no more text than the box holds
    for va,old,lb in ((0x721f1f,'399e80000000','eddraw'),(0x722002,'83be8000000000','edcaret'),(0x722a59,'83ba8000000000','edhit'),(0x722d30,'518b476053','edup'),(0x722da0,'558bec8b4e60','eddown'),(0x722d18,'3b566c7e09','edlim')):
        codebytes(va,old,(asm(f'jmp {L[lb]:#x}',va)+b'\x90'*(len(old)//2-5)).hex())
    # ---- test82
    # Force Info / Edit screens: no kana reading after the ruler, district, officer or item name
    ps=newstr('%s')
    for va in (0x5c2565,0x5c6c50,0x5c8669,0x5d1275,0x61c7e3,0x61f34f,0x6219e8,0x622e87): immf(va,0x1e4ac10,ps)
    imm(0x5d0faf,1,0x1e52320,newstr(' (')); imm(0x5d103f,1,0x1e4e63c,0x1e4e660)
    # Force Info, Basic: cells end before the map; the Emperor's name fits
    R=0x1e80a60; Y=0x1e80cc0
    for i in (4,5,6,7): rc(R,i,(311,None,196,None),Y,(8,88,0,100,90,1 if i in (6,7) else 0,0))
    for i in (8,9): rc(R,i,(509,None,140,None),Y,(6,62,0,70,64,1,0))
    rc(R,23,(607,None,186,None),Y,(4,124,0,130,52,1,0)); rc(R,25,(361,None,430,None),Y,(6,108,0,120,190,0,0))
    for i in (30,31): rc(R,i,(609,None,184,None),Y,(4,62,0,70,108,2,0))
    pt(0x1e81180,(120,200,2,0),(120,190,2,0)); pt(0x1e81190,(334,96,2,1),(322,96,2,1))
    # technique pop-up (type 14): 348 -> 408 wide, title and "Required Abilities" whole, tags after them
    setsz(14,(348,120),(408,120))
    for va,old,new in ((0x71e3aa,0x146,386),(0x71e3d7,0xdc,300),(0x71e3fa,0x14c,392),(0x71e425,0x50,142),(0x71e460,0x50,320),(0x71e4bc,0x62,158),(0x71e4ff,0xea,294),(0x71e5af,0x140,380)): immf(va,old,new)
    # Edit screens: names in the left lists start further left and use the whole column
    for a in (0x1eee3c0,0x1eeeb78,0x1eef368,0x1ef0a70,0x1ef0c20): pt(a,(42,16,80,20),(28,16,104,20))
    # Edit Cities
    R=0x1e855f0; Y=0x1e857b0
    rc(R,1,(392,None,166,None),Y,(8,58,0,72,88,0,0))
    for R,Y in ((0x1e85610,0x1e857e8),(0x1e856b0,0x1e85900)):
        for i in (0,1,2): rc(R,i,(392,None,240,None),Y,(8,60,0,76,156,0,0))
        for i in (3,4,5): rc(R,i,(641,None,170,None),Y,(8,64,0,80,80,1,0))
    rc(R,6,(400,None,90,None),Y,(6,78,2,0,0,2,2)); pt(0x1eee460,(482,162,90,36),(496,162,90,36))
    for i in (7,8): rc(R,i,(402,None,180,None),Y,(8,74,0,90,80,1,0))
    for i in range(10,15): rc(R,i,(609,None,188,None),Y,(4,128,0,136,46,1,0))
    tab(0x1eee260,[((562,11,88,28),(558,11,88,28)),((650,11,48,28),(648,11,54,28)),((698,11,48,28),(704,11,84,28)),((746,11,48,28),(790,11,60,28))]); pt(0x1eee390,(794,11,48,28),(852,11,48,28))
    for i in range(5): rc(0x1e854d0,i,(8,None,120,None),0x1e85530,(4,114,2,0,0,2,2))       # Arms editor
    # Edit District
    R=0x1e85180; Y=0x1e85220
    rc(R,0,(162,None,350,None)); rc(R,1,(516,None,176,None),Y,(8,50,0,66,104,0,0)); rc(R,2,(696,None,300,None),Y,(8,44,0,60,232,0,0))
    for i in (3,4): rc(R,i,(388,None,130,None),Y,(8,60,0,74,48,1,0))
    for i in (5,6): rc(R,i,(522,None,172,None),Y,(8,76,0,90,72,1,0))
    # Edit Forces: Basic
    R=0x1e84e40; Y=0x1e84f10
    pt(0x1e84e14,(162,8,360,36),(162,8,350,36)); rc(R,0,(516,None,130,None),Y,(8,48,0,62,60,1,0)); rc(R,1,(650,None,366,None),Y,(6,118,0,128,166,2,0))
    pt(0x1e850b4,(130,120,2,0),(128,166,2,0)); pt(0x1e850c4,(270,60,2,1),(306,54,2,1))
    for i,x,w,st in ((2,384,178,(8,88,0,100,74,0,0)),(3,564,230,(8,106,0,118,108,0,0)),(4,796,100,(8,34,0,46,46,1,0)),(5,898,114,(8,58,0,70,36,1,0))): rc(R,i,(x,None,w,None),Y,st)
    for i in (7,8,9): sty(Y,i,(8,96,2,112,88,1,0))
    # ... Technique
    for i in (0,1,2): rc(0x1e84ee0,i,(371,None,76,None),0x1e85028,(2,73,2,0,0,2,2))
    pt(0x1eef2c8,(33,6,80,20),(6,6,132,20))
    # Edit Officers: Basic
    R=0x1e842a0; Y=0x1e84690
    sty(Y,0,(4,54,2,0,0,2,2)); sty(Y,1,(8,46,0,58,88,0,0))
    for i in (2,3): sty(Y,i,(8,46,0,70,70,1,0))
    rc(R,4,(526,None,65,None),Y,(1,63,2,0,0,2,2)); rc(R,10,(363,None,264,None),Y,(8,82,0,98,160,0,2)); sty(Y,11,(4,54,2,0,0,2,2))
    for a in (0x1ef0b40,0x1ef0cf0): pt(a,(513,235,80,36),(632,235,80,36))
    # ... Individual
    Y=0x1e84830
    sty(Y,0,(2,57,2,0,0,2,2)); sty(Y,3,(6,56,0,66,38,1,2)); sty(Y,7,(4,54,2,0,0,2,2)); sty(Y,13,(4,54,2,0,0,2,2)); sty(Y,19,(2,57,2,0,0,2,2))
    for i in (5,6): sty(Y,i,(8,58,0,74,66,1,0))
    for R in (0x1e84370,0x1e84500): rc(R,4,(362,None,70,None),Y,(2,66,2,0,0,2,2))
    for a in (0x1ef0b80,0x1ef0d30): pt(a,(428,140,80,36),(434,140,80,36))
    # Edit Items
    R=0x1e84ba0; Y=0x1e84c10
    for i in (0,1): sty(Y,i,(8,110,0,124,120,0,2))
    for i in (2,3,4,5): sty(Y,i,(6,112,0,124,84,0,0))
    # Proposals: header, cards
    rc(0x1eb8de0,1,(126,None,350,None),0x1e8c328,(8,110,0,124,54,2,0)); rc(0x1eb8de0,2,(480,None,400,None),0x1e8c328,(8,118,0,132,178,2,0))
    pt(0x1e8c37c,(150,60,1,0),(180,46,1,0)); pt(0x1e8c38c,(230,40,2,1),(240,42,2,1)); pt(0x1e8c39c,(270,80,1,0),(286,54,1,0)); pt(0x1e8c3ac,(230,60,0,1),(326,64,2,1))
    immf(0x4f50d4,0x1e4ac18,newstr('%s %d'))
    pt(0x1eb8ec0,(153,247,48,28),(153,247,84,28)); pt(0x1eb8ed0,(203,247,48,28),(185,247,84,28))
    pt(0x1eb8f00,(217,285,60,20),(204,285,98,20)); pt(0x1eb8f10,(297,285,40,20),(306,285,34,20)); codebytes(0x4f6093,'83c128','83c13e')
    patch(e,0x4f644d,asm(f'call {L["carddesc"]:#x}',0x4f644d))
    # Negotiation: header, name panels, demand cards
    Y=0x1e760a8
    for i in (1,6,9): sty(Y,i,(6,108,2,122,46,2,0))
    for i in (0,3,4,7,8): sty(Y,i,(10,100,2,124,90,2,2))
    immf(0x6c899c,0x78,176)
    pt(0x1f2f4c0,(133,366,48,28),(134,366,84,28)); pt(0x1f2f4d0,(949,340,48,28),(944,340,76,28)); pt(0x1f2f410,(821,342,120,24),(784,342,156,24))
    immf(0x6c8ffe,0x78,156); immf(0x6c902e,0x3c,78)
    immf(0x6c91ce,0x50,72); immf(0x6c925c,0x5f,86); immf(0x6c928a,0x28,74); immf(0x6c92c3,0x8c,166); immf(0x6c92ed,0x78,102)
    immf(0x6c9391,0x5a,40); immf(0x6c93c2,0x28,110); immf(0x6c9454,0x8c,158); immf(0x6c9482,0x28,90)
    codebytes(0x6ca581,'b901000000','b900000000'); immf(0x6ca7f6,0x1e57e20,newstr('Needs %d Favor'))
    nn,ff=newstr('None'),newstr('Fair')
    for a,b in ((0x6cbef5,0x6cbefe),(0x6cfda5,0x6cfdac),(0x6d0ed8,0x6d0edf),(0x6d21c3,0x6d21ca)): immf(a,0x1e58c94,nn); immf(b,0x1e58acc,ff)
    ct=newstr('Set Terms')
    for a in (0x1f3b2f0,0x1f3b2f4): struct.pack_into('<I',e.d,e.va2o(a),ct)
    # ==== test83 ====
    # adviser's plate in the Sortie menu: first gambit + number of further ones; plate a little wider
    o=e.va2o(0x509cc5); assert e.d[o:o+5]==bytes.fromhex('8bf08b45ec'); patch(e,0x509cc5,asm(f'jmp {L["gplate"]:#x}',0x509cc5))
    immf(0x511a2d,4,0xfffffffc); immf(0x511a3b,0x80,0x90)
    # Edit / Info screens: name lists start further left (scroll bar stays), rows as much wider
    n=0; LB=struct.pack('<4i',32,42,116,320)+struct.pack('<12i',0,24,100,8,10,2,80,20,0,0,116,32)
    for m in list(re.finditer(re.escape(LB),bytes(e.d))):
        d=36 if e.o2va(m.start())==0x1ef12c0 else 20       # Edit Tactics: long names
        struct.pack_into('<16i',e.d,m.start(),32-d,42,116+d,320,0,24,100+d,8,10,2,80+d,20,0,0,116+d,32); n+=1
    assert n==13,n
    # Edit Tactics: header over the wider list, name without the kana reading, wider effect labels
    rect(0x1e8395c+32,(20,10,140,36),(0,10,160,36)); sty(0x1e83b60,2,(0,160,2,0,0,2,4)); immf(0x5d6764,0x1e4cc84,0x1e27470)
    for R,S_,n in ((0x1e839a0,0x1e83bc8,12),(0x1e83a60,0x1e83d18,10),(0x1e83b00,0x1e83e30,6)):
        for i in range(n):
            o=e.va2o(R+16*i); q=struct.unpack_from('<4i',e.d,o); assert q[0] in (186,910),(hex(R),i,q)
            if q[0]!=186: continue
            struct.pack_into('<4i',e.d,o,167,q[1],138,36); sty(S_,i,(1,136,2,0,0,2,2))
    # Edit Cities: "Commercial City" tag whole
    pt(0x1eee260,(558,11,88,28),(556,11,116,28)); pt(0x1eee270,(648,11,54,28),(674,11,54,28)); pt(0x1eee280,(704,11,84,28),(730,11,84,28)); pt(0x1eee290,(790,11,60,28),(816,11,60,28)); pt(0x1eee390,(852,11,48,28),(878,11,48,28))
    # Proposals: Upkeep clear of the label shading
    sty(0x1e8c328,1,(8,110,0,136,56,2,0)); pt(0x1e8c37c,(180,46,1,0),(194,42,1,0)); pt(0x1e8c38c,(240,42,2,1),(250,42,2,1)); pt(0x1e8c39c,(286,54,1,0),(292,50,1,0))
    # officer creation / promotion: surname, given name, style; no reading fields
    OFF=(-3000,None,None,None)
    for R,S_,dx,dy in ((0x1e82660,0x1e82920,263,13),(0x1e827c0,0x1e82b88,301,48)):
        rc(R,0,(dx,dy,84,36),S_,(6,72,2,0,0,2,2)); rc(R,1,(dx+234,dy,64,36),S_,(4,56,2,0,0,2,2)); rc(R,3,(dx,dy+39,84,36),S_,(6,72,2,0,0,2,2))
        for i in (2,4): rc(R,i,(0,0,0,0),S_,(0,0,2,0,0,0,0))
    for b,x,y in ((0x1ef7f50,387,48),(0x1ef7fa0,349,13)):
        for k,(X,Y) in enumerate(((x,y),(x+214,y),(-3000,y),(x,y+39),(-3000,y+39))):
            o=e.va2o(b+16*k); w=struct.unpack_from('<4i',e.d,o); struct.pack_into('<4i',e.d,o,X,Y,140 if X>0 else w[2],36)
    immf(0x5f3555,0x1e577d4,newstr('Given'))
    for va,a,b in ((0x5f31bf,0x50,0x4c),(0x5f320b,0x48,0x4c),(0x5f32bb,0x50,0x40),(0x5f32c7,0x48,0x44)):   # Tab order without the reading boxes
        o=e.va2o(va)+2; assert e.d[o]==a,(hex(va),e.d[o:o+2].hex()); e.d[o]=b
    for S_,I in ((0x1e82b88,(5,11,16,19)),(0x1e82f08,(0,))):
        for i in I: sty(S_,i,(2,57,2,0,0,2,2))
    pt(0x1ef7f10,(363,282,120,28),(363,282,120,28))
    immf(0x5f420a,0x78,0xaa)                                    # promoted officer: gambit plate
    # item creation: name box up to 24 letters, no reading; Description label whole
    rc(0x1e837d0,1,(0,0,0,0),0x1e83860,(0,0,2,0,0,0,0)); rc(0x1e837d0,8,(300,409,108,36),0x1e83860,(4,100,2,0,0,2,2))
    pt(0x1ef2c38,(412,81,160,36),(412,81,330,36)); pt(0x1ef2c48,(632,81,170,36),(-3000,81,170,36))
    codebytes(0x5dad76,'8b4f44','8b4f40')      # Tab stays in the name box
    # voice pop-up: title, four columns 116 px apart
    for va in (0x5ca9a5,0x5ec178,0x5f8549): o=e.va2o(va); assert struct.unpack_from('<I',e.d,o)[0]==0x1e57768; struct.pack_into('<I',e.d,o,VOICE)
    o=e.va2o(0x1e78db4); assert struct.unpack_from('<I',e.d,o)[0]==0x1e57768; struct.pack_into('<I',e.d,o,VOICE)
    for b in (0x1ef84f0,):
        pt(b,(87,71,460,116),(85,71,474,116))
        for k in range(14):
            o=e.va2o(b+16+8*k); x=struct.unpack_from('<i',e.d,o)[0]; struct.pack_into('<i',e.d,o,93+(x-97)//110*116)
    # Person pop-ups (Edit Officers, created officer): the same four columns
    for b,g,n in ((0x1ef0738,0x1ef0708,14),(0x1ef72c8,0x1ef7288,14)):
        o=e.va2o(g); q=struct.unpack_from('<4i',e.d,o); assert q[0]==84 and q[2]==460,q; struct.pack_into('<4i',e.d,o,82,q[1],474,q[3])
        for k in range(n):
            o=e.va2o(b+8*k); x=struct.unpack_from('<i',e.d,o)[0]; assert (x-94)%110==0,x; struct.pack_into('<i',e.d,o,90+(x-94)//110*116)
    pt(0x1ef07f8,(84,51,460,116),(82,51,474,116))
    # created officer, second page: labels and names whole, buttons a little wider, gambits across the whole panel
    sty(0x1e82f08,3,(4,66,2,76,30,1,0)); sty(0x1e82b88,18,(2,66,2,74,92,0,2))
    rc(0x1e827c0,18,(None,None,208,None),0x1e82b88,(2,66,2,72,132,0,2))
    for i,al in ((6,0),(7,0),(9,1),(10,1)): sty(0x1e82b88,i,(3,62,2,70,96 if al==0 else 80,al,0))
    for a in (0x1ef8130,0x1ef8380): pt(a,(471,312,90,36),(513,312,90,36))
    for i in range(4,8): rc(0x1e82e48,i,(262,None,224,None),0x1e82f08,(4,102,2,112,110,0,2))
    for i in range(8,11): rc(0x1e82e48,i,(646,None,222,None),0x1e82f08,(4,102,2,112,108,0,2))
    rc(0x1e82e48,11,(20,394,900,36),0x1e82f08,(4,72,2,82,154,0,2))
    for k in range(4): o=e.va2o(0x1e83088+16*k); assert struct.unpack_from('<2i',e.d,o)==(190+100*k,80),(k,struct.unpack_from('<4i',e.d,o)); struct.pack_into('<2i',e.d,o,246+164*k,154)
    for k in range(7):
        x=(490,566) if k<4 else (872,948)
        for c in (0,1): o=e.va2o(0x1ef83b0+32*k+16*c); assert struct.unpack_from('<4i',e.d,o)[2]==70; struct.pack_into('<i',e.d,o,x[c]); struct.pack_into('<i',e.d,o+8,76)
    pt(0x1ef8490,(898,394,90,36),(926,394,90,36))
    # item creation: Change / Cancel buttons a little wider
    rc(0x1e837d0,6,(666,157,102,36),0x1e83860,(0,102,2,0,0,2,2))
    tab(0x1ef2ce8,[((780,157,70,36),(772,157,76,36)),((850,157,70,36),(850,157,76,36)),((518,360,70,36),(518,360,76,36)),((588,360,70,36),(596,360,76,36))])
    # Register Officer list: Name column 130 wide, abilities 80 each
    CX=(0,130,220,300,380,460); CW=(130,90,80,80,80,80)
    for a,x0 in ((0x1ef6b38,686),(0x1ef6ba8,526),(0x1ef6c18,366)):
        for k in range(6):
            o=e.va2o(a+16*k); assert struct.unpack_from('<i',e.d,o)[0]==x0+90*k; struct.pack_into('<i',e.d,o,x0+CX[k]); struct.pack_into('<i',e.d,o+8,CW[k])
    for k in range(6): sty(0x1e831f8,k+1,(5,CW[k]-10,2,0,0,0,4))
    for k in range(5): o=e.va2o(0x1ef6c88+16*k); assert struct.unpack_from('<i',e.d,o)[0]==87+90*k; struct.pack_into('<i',e.d,o,CX[k+1]-3)
    o=e.va2o(0x1ef6620); assert struct.unpack_from('<i',e.d,o)[0]==80; struct.pack_into('<i',e.d,o,120)
    o=e.va2o(0x5e9e93); assert e.d[o:o+3]==bytes.fromhex('8d475a'); e.d[o+2]=80
    for va,a,b in ((0x5e9eaf,0xb4,160),(0x5e9ece,0x10e,240),(0x5e9eeb,0x168,320),(0x5e9fc1,0x5a,0x21c),(0x5e9fe3,0x21d,0x5b)): immf(va,a,b)
    # Victory banner: the 24 brush strokes are now slices of the word, left to right
    o=e.va2o(0x1ea1248); assert struct.unpack_from('<4i',e.d,o)==(241,232,48,144)
    for k,q in enumerate(json.load(open('out/victory_strokes.json'))): struct.pack_into('<4i',e.d,o+16*k,*q)
    # training cards: skill plates as wide as their names, titles centred in the whole header
    pt(0x1e8fd68,(21,47,46,24),(18,47,92,24)); pt(0x1e8fd78,(21,72,46,24),(18,72,92,24)); pt(0x1e8fd88,(74,49,40,20),(116,49,48,20)); pt(0x1e8fd98,(74,74,40,20),(116,74,48,20))
    pt(0x1e8fde8,(24,13,192,24),(6,13,228,24))
    pt(0x1e8f678,(110,436,100,36),(110,436,166,36))
    # ==== test84 ====
    # promoted officer's info page: "Name (Style)" without the reading
    imm(0x40faef,1,0x1e52320,newstr(' (')); imm(0x40fb7f,1,0x1e4e63c,0x1e4e660); immf(0x40fdbd,0x1e4ac10,ps)
    # message window: speaker's name 100 -> 130 wide; surname / given name on two lines when still too long
    pt(0x1ec2fa0,(118,64,100,28),(107,64,130,60)); patch(e,0x52e6fc,asm(f'call {L["spk"]:#x}',0x52e6fc))
    # Choose Person: skill plates as wide as their names (up to two; three keep the old size)
    o=e.va2o(0x409f0a); assert e.d[o]==0xe8; patch(e,0x409f0a,asm(f'call {L["chips"]:#x}',0x409f0a))
    # Assign: Workshop
    R,S_=0x1e8cc60,0x1e8cd60
    for i in range(1,5): sty(S_,i,(5,88,2,96,64,1,0))
    sty(S_,5,(5,60,2,70,80,1,0)); sty(S_,6,(4,92,2,0,0,0,2))
    for i in (7,12): rc(R,i,(24,None,230,None),S_,(4,112,2,122,98,0,2))
    for i in (8,13): rc(R,i,(246,None,94,None),S_,(4,40,2,46,42,1,0))
    rc(R,9,(334,None,232,None),S_,(4,124,2,132,96,0,0))
    for i in (10,14): rc(R,i,(562,None,144,None),S_,(5,80,2,90,48,1,0))
    for i in (11,15): rc(R,i,(702,None,190,None),S_,(5,112,2,122,62,1,0))
    pt(0x1e8cf30,(344,181,160,20),(344,181,212,20))
    # Expand: summary labels whole, City Traits left-aligned
    immf(0x639e49,0x12c,0x14a); immf(0x639e64,0x64,0x74); immf(0x639e9a,0x3c,0x66); immf(0x639eaa,0x5a,0x78); immf(0x639e01,0x78,0x86)
    o=e.va2o(0x1ede5d8)+32; assert struct.unpack_from('<2i',e.d,o)==(0,0); struct.pack_into('<2i',e.d,o,2,2)
    # ==== test85 ====
    # leftovers: weapons in stock "(Ram: 12 left)" (two screens), "- people"
    f1,f2=newstr('  %s  (%s: %d left)'),newstr('  %s(%s: %d left)')
    for v,o_,n_ in ((0x508c05,0x1e29ed0,f1),(0x508c89,0x1e29ee4,f2),(0x510e95,0x1e29ed0,f1),(0x510f19,0x1e29ee4,f2)): immf(v,o_,n_)
    immf(0x6a6c28,0x1e58bd0,newstr('-'))
    # ==== test87 ====
    # random names (tools/build_names.py): the given name comes from +9 of its entry, the readings stay empty (+11)
    codebytes(0x5f7a69,'83c104','83c109'); codebytes(0x5f7ac4,'83c104','83c109')
    codebytes(0x5f7ae9,'83c709','83c70b'); codebytes(0x5f7aed,'83c609','83c60b')
    # ==== test88 ====
    # radio lists: a label's box is 13 px per letter, at most 96 (it was 10 per letter: short words cut, long ones covering the next button)
    codebytes(0x731394,'8d1480a1347cf3018945f4',asm('call 0x731413; push 20; pop eax; mov dword ptr [ebp-0xc], eax',0x731394).hex())
    codebytes(0x7313a6,'03d2','9090'); codebytes(0x731413,'cc'*13,asm('imul edx, eax, 13; cmp edx, 96; jbe 0x73141e; push 96; pop edx; ret',0x731413).hex())
    o=e.va2o(0x1f37c30); assert struct.unpack_from('<i',e.d,o)[0]==100; struct.pack_into('<i',e.d,o,96)
    # Low / High pictures 24 -> 40 px wide, 10 px from the ends (tools/relabel_lowhigh.py)
    pt(0x1f37c38,(24,24,20,6),(40,24,10,6))
    # item abilities: types in four columns / six rows, everything below 24 px lower
    pt(0x1ef1fe0,(588,444,25,34),(588,468,25,34)); pt(0x1ef2ef8,(84,51,484,132),(84,51,484,156)); pt(0x1ef2f08,(84,197,484,108),(84,221,484,108))
    pt(0x1ef2f18,(88,257,388,36),(88,281,388,36)); pt(0x1ef2f28,(88,327,388,36),(88,351,388,36))
    for k in range(22): pt(0x1ef2f38+16*k,(94+89*(k%5),59+24*(k//5),20,20),(94+116*(k%4),59+24*(k//4),20,20))
    for k in range(7): pt(0x1ef3098+16*k,((94,210,326,450)[k%4],205+24*(k//4),20,20),(94+116*(k%4),229+24*(k//4),20,20))
    pt(0x1ef3108,(159,394,110,36),(159,418,110,36)); pt(0x1ef3118,(319,394,110,36),(319,418,110,36))
    pt(0x1ef3128,(94,59,416,116),(94,59,464,140)); pt(0x1ef3138,(94,205,456,44),(94,229,464,44))
    pt(0x1ef3148,(476,257,80,36),(476,281,80,36)); pt(0x1ef3158,(476,327,80,36),(476,351,80,36))
    pt(0x1e83740,(20,197,60,36),(20,221,60,36)); pt(0x1e83750,(19,327,60,36),(19,351,60,36))
    # created officer, Person: room for Male / Female
    pt(0x1ef7278,(84,51,120,36),(84,51,168,36)); pt(0x1ef72b8,(94,59,154,59),(94,59,172,59))
    # ==== test89 ====
    # Transport (rects 0x1e8a318, styles 0x1e8a468) and its supply-only sister screen (0x1e8aa30 / 0x1e8ab20): room for the
    # target city's name, the other three boxes 72 px to the right; Transport: also the acting officer's name and "Troops Transportable"
    for R,S_,s1 in ((0x1e8a318,0x1e8a468,(10,80,2,110,100,1,0)),(0x1e8aa30,0x1e8ab20,(10,80,2,110,90,0,0))):
        for i,old,new in ((0,(24,15,170,36),(24,15,242,36)),(1,(184,15,220,36),(256,15,220,36)),(2,(394,15,210,36),(466,15,210,36)),(3,(594,15,210,36),(666,15,210,36))):
            pt(R+16*i,old,new)
        assert struct.unpack_from('<14i',e.d,e.va2o(S_))==(10,80,2,110,40,0,2)+s1; sty(S_,0,(10,92,2,122,108,0,2))
    assert struct.unpack_from('<14i',e.d,e.va2o(0x1e8a468+28*4))==(10,80,2,110,80,0,2,10,120,2,150,80,1,0)
    pt(0x1e8a358,(24,65,210,36),(24,65,262,36)); sty(0x1e8a468,4,(8,114,2,142,110,0,2))
    pt(0x1e8a368,(224,65,250,36),(276,65,290,36)); sty(0x1e8a468,5,(8,168,2,196,76,1,0))
    pt(0x1ebc7c0,(474,65,100,36),(590,65,100,36)); pt(0x1ebc7d0,(574,65,100,36),(690,65,100,36)); pt(0x1ebc820,(474,65,200,36),(590,65,200,36))
    # ==== 1.1 ====
    # load the add-on (src/rtk12_en.c: Direct3D output, films, Steam overlay, raw sound) before the game looks at the monitors and makes its window
    assert S==0x371a0000; q=S+0x82000
    patch(e,q,b'RTK12_EN.dll\0'); patch(e,q+0x20,asm(f'push {q}; call dword ptr [0x1df4174]; jmp 0x528670',q+0x20))
    codebytes(0x67dca3,'e8c8a9eaff',asm(f'call {q+0x20}',0x67dca3).hex())
    # city view, name plates over the buildings (parts table 0x1f30f48, 20 x (x,y,w,h)): plate and name wider (sprites 196/197 are 84 wide),
    # level marks centred under the name again
    rect(0x1f30f58,(38,16,72,28),(38,16,100,28)); rect(0x1f30fd8,(50,17,48,18),(46,17,84,18)); rect(0x1f30fe8,(50,20,48,18),(46,20,84,18))
    rect(0x1f30f78,(54,35,44,8),(66,35,44,8))
    for k_ in range(5): rect(0x1f30f88+16*k_,(54+8*k_,35,12,8),(66+8*k_,35,12,8))
    # minimap city/corps pop-up (type 11, size table 0x1f367b0): 216x84 -> 316x84, rows re-spaced
    o=e.va2o(0x1f367b0+8*11); assert struct.unpack_from('<2i',e.d,o)==(216,84); struct.pack_into('<i',e.d,o,316)
    for va,off,old,new in [(0x71dab5,3,0xc3,295),(0x71dae1,3,0x7a,228),(0x71db05,3,0x48,100),(0x71db1b,2,0x5c,124),(0x71db24,3,0x70,180),
                           (0x71db4d,3,0x28,64),(0x71db70,3,0x28,64),(0x71db89,2,0x5c,132),(0x71db93,3,0x28,56),
                           (0x71dbc5,3,0x28,110),(0x71dbe3,2,0x36,128),(0x71dbf0,3,0x78,176),
                           (0x71dc13,2,0x36,80),(0x71dc23,3,0x50,150),(0x71dc43,2,0x36,80),(0x71dc73,2,0x86,184),(0x71dc83,3,0x46,112)]:
        imm(va,off,old,new)
    # Officer Info header: no kana reading after the name (call 0x6a6e40 -> mov eax, "")
    o=e.va2o(0x516aeb); assert e.d[o:o+5]==bytes.fromhex('e850031900'); e.d[o:o+5]=b'\xb8'+struct.pack('<I',0x1e2746c)
    # Officer Info (main screen) name line: "Name（Style）" + kana padded to 38 bytes, printed with "%s  %s"
    imm(0x6286ff,1,0x1e52320,newstr(' ('))          # '（' -> ' ('
    imm(0x62878f,1,0x1e4e63c,0x1e4e660)             # '）' -> ')'
    imm(0x6289c3,1,0x1e4ac10,newstr('%s'))          # drop the kana part (the game's formatter has no %.0s; extra args are ignored)
    # name + style format "%s（%s）" -> "%s (%s)" (full-width brackets leave wide gaps in a proportional font)
    o=e.va2o(0x1e58c9c); assert bytes(e.d[o:o+9])=='%s（%s）'.encode('cp932')+b'\0'; e.d[o:o+9]=b'%s (%s)\0\0'
    # list tabs without the kana Reading columns (tools/tabcols.py -> out/tab_patches.json: va -> [old, new])
    if os.path.exists('out/tab_patches.json'):
        TP=json.load(open('out/tab_patches.json'))
        # the merged Skill 1+2 tab is labelled "Skills": its header-load instructions read a new slot
        sk=newstr('Skills'); slot=newstr('____'); struct.pack_into('<I',e.d,e.va2o(slot),sk)
        for ld in TP['skills_ld']:
            ld=int(ld,16); o=e.va2o(ld); off=2 if e.d[o]==0x8b else 1; struct.pack_into('<I',e.d,o+off,slot)
        for va,(old,new) in TP['dw'].items():
            va=int(va,16); assert struct.unpack_from('<i',e.d,e.va2o(va))[0]==old,hex(va)
            struct.pack_into('<i',e.d,e.va2o(va),new)
    # list-screen column widths (tools/cols.py + tools/colwidths.py -> tr/col_widths.tsv): width is dword 0 of each 40-byte column record
    if os.path.exists('tr/col_widths.tsv'):
        for l in open('tr/col_widths.tsv',encoding='utf-8').read().splitlines()[1:]:
            va,cat,jp,en,old,new=l.split('\t'); va=int(va,16)
            assert struct.unpack_from('<i',e.d,e.va2o(va))[0]==int(old),(hex(va),jp)
            struct.pack_into('<i',e.d,e.va2o(va),int(new))
    # top-bar date (0x5930d0 year, 0x593140 month): "200年" -> "200 AD", "5月" -> "May"
    struct.pack_into('<I',e.d,e.va2o(0x593102),newstr(' AD '))                      # AD: "%u%s" n, suffix
    struct.pack_into('<I',e.d,e.va2o(0x593116),newstr('%s%u BC'))                 # BC: prefix, n (the formatter knows no %.0s; the suffix pushed for AD is ignored)
    assert e.d[e.va2o(0x593110)]==0x68; struct.pack_into('<I',e.d,e.va2o(0x593111),0x1e2746c)     # prefix -> empty
    tbl=nonlocal_op[0]; nonlocal_op[0]+=48
    for k,mn in enumerate('Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()):
        struct.pack_into('<I',e.d,e.va2o(tbl)+4*k,newstr(mn))
    f=newstr('%s')
    patch(e,0x593170,b'\xff\x34\x8d'+struct.pack('<I',tbl)+b'\x68'+struct.pack('<I',f))   # push [tbl+ecx*4] (ecx=month-1); push "%s"
    assert e.d[e.va2o(0x593188)]==0x0c; e.d[e.va2o(0x593188)]=0x08                 # add esp,0xc -> 8
    op=nonlocal_op[0]
    for va,*r in RECTS:
        o=e.va2o(va); v=list(struct.unpack_from('<4i',e.d,o)); v=[a if b is None else b for a,b in zip(v,r)]; struct.pack_into('<4i',e.d,o,*v)
    if SKIP_INTRO:   # play-movie: ids 0-2 (company logo, series logo, opening) take the 'not played' exit
        patch(e,0x72c9eb,asm('cmp edi, 2; jbe 0x72cb97',0x72c9eb))
    # font file name
    fv=e.find(b'PK/font/F_FONTJ.s12')[0]; patch(e,fv,b'PK/font/F_FONTE.s12')
    # strings
    report=[]; p=STR
    rows=[r for r in csv.reader(open(strings_tsv,encoding='utf-8-sig'),delimiter='\t')][1:]
    text=e.secs[0]; datas=[s for s in e.secs if s[0] in ('.rdata','.data')]
    for va,jp,en in rows:
        if not en.strip(): continue
        va=int(va,16); old=e.cstr(va).decode('cp932')
        if old!=jp.replace('\\n','\n').replace('\\e','\x1b'): report.append((hex(va),jp,'MISMATCH '+old)); continue
        enb=encode(en)+b'\0'
        patch(e,p,enb); new=p; p+=len(enb)+(-len(enb))%4
        n=0; pat=re.escape(struct.pack('<I',va))
        for m_ in re.finditer(pat,e.d[text[3]:text[3]+text[4]]):
            struct.pack_into('<I',e.d,text[3]+m_.start(),new); n+=1
        for s in datas:
            for m_ in re.finditer(pat,e.d[s[3]:s[3]+s[4]]):
                if m_.start()%4==0: struct.pack_into('<I',e.d,s[3]+m_.start(),new); n+=1
        report.append((hex(va),jp,f'{n} refs'))
    struct.pack_into('<I',e.d,e.va2o(0x1f3abc0),0x1e2746c)                   # army screen: separate 'Troops Left' text -> empty
    # Sortie/info panel tags (Capital / Front Line / Cut Off, 58 px): 'Front Line' does not fit -> 'Front' on the tag only
    o=e.va2o(0x4fb449); assert e.d[o:o+6]==bytes.fromhex('c70594cfb303'), e.d[o:o+6].hex()
    b_=encode('Front')+b'\0'; patch(e,p,b_); struct.pack_into('<I',e.d,o+6,p); p+=len(b_)+(-len(b_))%4
    # round buttons that wrap at '\n' only: two-line labels for this screen (code-site string immediates)
    for va,txt in ((0x67ef99,'Officer\nEncyclopedia'),(0x67efb3,'Gambit\nRecord')):   # Achievements: mov eax, str
        o=e.va2o(va-1); assert e.d[o]==0xb8, hex(va)
        b_=encode(txt)+b'\0'; patch(e,p,b_); struct.pack_into('<I',e.d,e.va2o(va),p); p+=len(b_)+(-len(b_))%4
    assert S==0x371a0000; overlay(e,S+0x80000)
    import glossary
    print('glossary',glossary.resort(e,newstr,GLX))
    open(dst,'wb').write(e.d)
    return report

def overlay(e,B):
    """English side-by-side files: nothing of the Japanese game is replaced.
    RTK12_EN.dat = 'R12E', count, 0, 0, then count x (archive k, entry, offset, size), then the data (tools/mkpatch.py).
    After the game has opened its 17 resfiles, the table entries of the replaced pictures are pointed at it (offset | 0x80000000);
    the two read routines take flagged entries from it with a positional ReadFile (one shared handle, safe across threads).
    Texts and scenarios: PK\\EN\\ instead of PK\\Msg\\ and PK\\Scenario\\."""
    CF,RF=0x1df418c,0x1df41ac; H=B+0xf00; N=B+0xf04; OV=B+0x1000; NAME=B+0xf10
    patch(e,NAME,b'RTK12_EN.dat\0'); struct.pack_into('<i',e.d,e.va2o(H),-1)
    code=f"""
  jmp ld
  .balign 16
rd1:
  mov eax, dword ptr [ecx+edx*8+0x10]
  test eax, eax
  js r1
  imul eax, dword ptr [ecx+8]
  ret
r1:
  add esp, 4
  and eax, 0x7fffffff
  push dword ptr [ebp+8]
  call rdf
  mov dword ptr [ebp-8], eax
  jmp 0x547f2f
  .balign 16
rd2:
  mov eax, dword ptr [ecx+edx*8+0x10]
  test eax, eax
  js r2
  imul eax, dword ptr [ecx+8]
  ret
r2:
  add esp, 4
  and eax, 0x7fffffff
  add eax, dword ptr [ebp+8]
  push dword ptr [ebp+0x10]
  call rdf
  mov dword ptr [ebp+8], eax
  mov esi, ebx
  jmp 0x547ff8
rdf:
  push ebp
  mov ebp, esp
  sub esp, 24
  mov dword ptr [ebp-4], 0
  mov dword ptr [ebp-24], 0
  mov dword ptr [ebp-20], 0
  mov dword ptr [ebp-16], eax
  mov dword ptr [ebp-12], 0
  mov dword ptr [ebp-8], 0
  lea eax, [ebp-24]
  push eax
  lea eax, [ebp-4]
  push eax
  push ebx
  push dword ptr [ebp+8]
  push dword ptr [{H:#x}]
  call dword ptr [{RF:#x}]
  mov eax, dword ptr [ebp-4]
  leave
  ret 4
ld:
  pushad
  push 0
  push 0x10000000
  push 3
  push 0
  push 1
  push 0x80000000
  push {NAME:#x}
  call dword ptr [{CF:#x}]
  mov dword ptr [{H:#x}], eax
  cmp eax, -1
  je ld_x
  push 0
  push {N:#x}
  push 0x1000
  push {OV:#x}
  push eax
  call dword ptr [{RF:#x}]
  cmp dword ptr [{OV:#x}], 0x45323152
  jne ld_x
  mov ecx, dword ptr [{OV+4:#x}]
  cmp ecx, 255
  ja ld_x
  mov esi, {OV+16:#x}
ld_l:
  dec ecx
  js ld_x
  mov eax, dword ptr [esi]
  cmp eax, 17
  jae ld_n
  mov edx, dword ptr [edi]
  mov edx, dword ptr [edx+eax*4]
  test edx, edx
  jz ld_n
  mov eax, dword ptr [esi+4]
  cmp eax, dword ptr [edx+4]
  jae ld_n
  lea edx, [edx+eax*8+0x10]
  mov eax, dword ptr [esi+8]
  or eax, 0x80000000
  mov dword ptr [edx], eax
  mov eax, dword ptr [esi+12]
  mov dword ptr [edx+4], eax
ld_n:
  add esi, 16
  jmp ld_l
ld_x:
  popad
  mov eax, 1
  ret
labs:
  .long rd1, rd2, ld
"""
    c=asm(code,B); assert len(c)<0xf00; patch(e,B,c); r1,r2,ld=struct.unpack('<3I',c[-12:])
    def cb(va,old,new):
        o=e.va2o(va); old=bytes.fromhex(old); assert bytes(e.d[o:o+len(old)])==old,(hex(va),e.d[o:o+len(old)].hex()); patch(e,va,new.ljust(len(old),b'\x90'))
    cb(0x547eef,'8b44d1100faf4108',asm(f'call {r1:#x}',0x547eef))
    cb(0x547fb1,'8b44d1100faf4108',asm(f'call {r2:#x}',0x547fb1))
    cb(0x547e38,'b801000000',asm(f'call {ld:#x}',0x547e38))
    q=B+0xf40
    for va,txt,refs in ((0x1e5233c,'%sPK\\EN\\S12MSG??.S12',(0x64c908,)),(0x1e52354,'%sPK\\EN\\%s',(0x64c99d,)),
                        (0x1e2b0fc,'PK\\EN\\Scenario%d.dat',(0x534f84,0x535365)),(0x1e558fc,'PK\\EN\\*.dat',(0x69f099,0x69f197))):
        b=txt.encode()+b'\0'; patch(e,q,b)
        for r in refs:
            o=e.va2o(r); assert struct.unpack_from('<I',e.d,o)[0]==va,hex(r); struct.pack_into('<I',e.d,o,q)
        q+=len(b)+(-len(b))%4
    assert q<B+0x1000

STANDIN={'\u2013':'-','\u2018':'`','\u2019':"'",'\u201c':'^','\u201d':'"','\u2014':'|','\u2026':'~'}
def encode(s):
    s=oq(s.replace('\\n','\n').replace('\\e','\x1b'))
    out=bytearray()
    for ch in s:
        ch=STANDIN.get(ch,ch)
        if ord(ch)<0x80: out.append(ord(ch))
        else: out+=ch.encode('cp932')   # Japanese names etc. pass through
    return bytes(out)

SKIP_INTRO='--skip-intro' in sys.argv; LOG='--log' in sys.argv
if __name__=='__main__':
    sys.argv=[a for a in sys.argv if a not in ("--skip-intro","--log")]
    r=build(*sys.argv[1:5])
    for x in r: print(*x,sep='\t')
