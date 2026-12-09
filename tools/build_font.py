"""Build PK/font/F_FONTE.s12: EB Garamond Latin glyphs drawn into the Japanese font file.
Single-byte English text: 0x21-0x7E (except digits) are redirected by the EXE to full-width slots
(REMAP), digits stay in half-width slots (redrawn, tabular), advances come from WIDTHS."""
import sys, json, numpy as np
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0,'tools'); from s12font import Font
FONT='/home/claude/fonts/eb-garamond-500.ttf'
EM={20:19,24:23,64:61}; BASE={20:15,24:18,64:48}
STANDIN={'`':'‘',"'":'’','^':'“','"':'”','|':'—','~':'…'}
POOL=[0x849F+i for i in range(32)]  # box-drawing slots, unused in English text
def targets(font):
    rm={}; pool=[c for c in POOL if c in font.idx]
    for b in range(0x21,0x7F):
        if 0x30<=b<=0x39: continue
        fw=chr(b+0xFEE0)
        try: code=int.from_bytes(fw.encode('cp932'),'big')
        except UnicodeEncodeError: code=None
        if code not in font.idx or b in (0x22,0x27,0x5c,0x7e,0x60,0x5e,0x7c): code=pool.pop(0)
        rm[b]=code
    return rm
def render(ch,size,cell_w,center=False,feat=None):
    f=ImageFont.truetype(FONT,EM[size])
    im=Image.new('L',(cell_w*2,size)); d=ImageDraw.Draw(im)
    adv=f.getlength(ch,features=feat)
    l,t,r,b=f.getbbox(ch,anchor='ls',features=feat)
    x=cell_w//2 if not center else cell_w//2+(cell_w-adv)/2
    if not center and l<0: x-=l   # keep left overhang inside the cell
    d.text((x,BASE[size]),ch,font=f,fill=255,anchor='ls',features=feat)
    a=np.asarray(im)[:,cell_w//2:cell_w//2+cell_w].astype(int)
    return np.round(a/17).astype(int), int(round(adv))
CPOOL=[c for c in list(range(0x839f,0x83b7))+list(range(0x83bf,0x83d7))+list(range(0x8440,0x8461))+list(range(0x8470,0x8492)) if c!=0x847f]
CX=0.80   # condensed set: horizontal scale used by the engine when a label is too wide for its box
def render_c(ch,size,feat=None):
    f=ImageFont.truetype(FONT,EM[size]); W=size*3
    im=Image.new('L',(W,size)); d=ImageDraw.Draw(im)
    adv=f.getlength(ch,features=feat); l,t,r,b=f.getbbox(ch,anchor='ls',features=feat)
    x=size-min(l,0); d.text((x,BASE[size]),ch,font=f,fill=255,anchor='ls',features=feat)
    im=im.resize((int(W*CX),size),Image.LANCZOS)
    x0=int(round((x+min(l,0))*CX))   # left edge of the cell (keeps left overhang)
    a=np.asarray(im)[:,x0:x0+size].astype(int)
    return np.round(a/17).astype(int), max(1,int(round(adv*CX)))
def build(src,dst,meta):
    font=Font(src); rm=targets(font); widths={}; widthsc={}
    cp=[c for c in CPOOL if c in font.idx]; crm={b:cp[b-0x21] for b in range(0x21,0x7F)}
    for s in (20,24,64):
        w=[0]*95
        for b in range(0x20,0x7F):
            ch=chr(b); ch=STANDIN.get(ch,ch)
            if 0x30<=b<=0x39:
                g,_=render(ch,s,s//2,center=True,feat=['tnum']); font.put(s,'half',font.half_index(b),g); w[b-0x20]=s//2
            elif b==0x20:
                f=ImageFont.truetype(FONT,EM[s]); w[0]=int(round(f.getlength(' ')*1.15))
            else:
                g,adv=render(ch,s,s); font.put(s,'full',font.full_index(rm[b]),g); w[b-0x20]=adv
        widths[s]=w
        wc=[0]*95; f=ImageFont.truetype(FONT,EM[s]); wc[0]=max(2,int(round(f.getlength(' ')*1.15*CX)))
        for b in range(0x21,0x7F):
            ch=STANDIN.get(chr(b),chr(b))
            g,adv=render_c(ch,s,feat=['tnum'] if 0x30<=b<=0x39 else None)
            font.put(s,'full',font.full_index(crm[b]),g); wc[b-0x20]=adv
        widthsc[s]=wc
    font.save(dst)
    json.dump({'remap':{str(k):v for k,v in rm.items()},'widths':widths,'cremap':{str(k):v for k,v in crm.items()},'cwidths':widthsc},open(meta,'w'),indent=0)
    return rm,widths
if __name__=='__main__':
    rm,w=build(sys.argv[1],sys.argv[2],sys.argv[3]); print(w[24])
