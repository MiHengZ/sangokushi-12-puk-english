"""City panel atlas (resfiles_24_pk.bin entry 46): frame labels and tabs in English -> out/panel_pk46.lzp"""
import sys,struct,numpy as np
sys.path.insert(0,'tools'); import lzp,g1t,relabel
from PIL import Image
SRC='/mnt/user-data/uploads/San12WPK/resfiles_24_pk.bin'
a=open(SRC,'rb').read(); off,sz=struct.unpack_from('<II',a,0x10+8*46); ent=a[off:off+sz]
o=bytearray(lzp.decompress(ent)); go,gs=lzp.link_entries(o)[0]; g=bytes(o[go:go+gs])
img=g1t.read_rgba(g,0).copy()
ORIG=img.copy()
L=[]
# frames: (origin x, origin y, has bottom row)
for ox,oy,bottom in ((830,140,False),(642,584,True),(830,580,True)):
    for dy,t in ((57,'Serving'),(101,'Free'),(144,'Captive')):
        L.append((ox+142,oy+dy,t,30,14,1.7))
    if bottom:
        for dx,t in ((38,'Assigned'),(98,'Facilities'),(155,'Max')):
            L.append((ox+dx,oy+188,t,30,14,1.45))
# tabs
for cx,cy,t in ((32,880,'Military'),(95,880,'Tech'),(160,872,'Basic'),(222,876,'Military'),(477,861,'Basic'),(479,901,'Tech')):
    L.append((cx,cy,t,30,14,1.25))
def gold(img,cx,cy,t,rx,ry,wd):
    x0,y0=cx-rx,cy-ry; w=img[y0:cy+ry,x0:cx+rx].astype(int)
    r,gg,b,al=w[...,0],w[...,1],w[...,2],w[...,3]
    m=(r>120)&(r-b>45)&(al>150)
    ys,xs=np.nonzero(m); bb=(x0+xs.min(),y0+ys.min(),x0+xs.max()+1,y0+ys.max()+1)
    img=relabel.erase(img,bb,m,(x0,y0))
    cap=(bb[3]-bb[1])*0.62
    return relabel.draw(img,t,(bb[0]+bb[2])/2,(bb[1]+bb[3])/2,cap,(217,189,128),maxw=(bb[2]-bb[0])*wd),bb
for i,(cx,cy,t,rx,ry,wd) in enumerate(L):
    f=gold if i<len(L)-6 else relabel.relabel
    img,bb=f(img,cx,cy,t,rx,ry,wd); print(t,bb)
# tech buttons (82x26 sprites, pairs active/inactive in tech order); the game stretches them to the wider
# buttons (84 -> 124 px), so the English is drawn squeezed by the same factor
import json,cv2
from PIL import ImageDraw, ImageFont
TECH=['Swiftness Skill','Naval Skill','Long Shot Skill','Siege Skill','Siegecraft Skill','Disaster Prevention','Market Boost',
 'Farm Development','Security Up','Honor','Mass Production','Road Development','Chariot Research','Crossbow Research',
 'Shield Research','Tiger Cavalry Training','Fortification','Master Fortification','Camp Building','Master Camp Building',
 'Spear Camp','Cavalry Camp','Bow Camp','Train Physicians','Medical Facility','Drum Tower','Hinder HQ','Hinder HQ+',
 'Hinder Building','Hinder Building+','Hinder Camps','Hinder Camps+','See Through Camps','Incite Unrest','Hinder Production',
 'Hinder Sorties','Hinder Sorties+']
SX=124/84
boxes=[tuple(r[:4]) for r in json.load(open('work/techmatch.json'))][-74:]
assert len(boxes)==74
FONT=ImageFont.truetype(relabel.FONT,64)
def squeezed(a,box,text):
    x,y,w,h=box
    reg=a[y+2:y+h-2,x+2:x+w-2].astype(int); mn=reg[...,:3].min(2); mx=reg[...,:3].max(2)
    m=(mn>np.percentile(mn,82))&(mx-mn<60)&(reg[...,3]>150)
    col=tuple(int(np.median(reg[...,i][m])) for i in range(3))
    mask=np.zeros(a.shape[:2],np.uint8); mask[y+2:y+h-2,x+2:x+w-2]=m.astype(np.uint8)*255
    mask=cv2.dilate(mask,np.ones((3,3),np.uint8))
    sub=np.zeros_like(mask); sub[y+3:y+h-3,x+3:x+w-3]=255; mask&=sub
    bgr=cv2.inpaint(np.ascontiguousarray(a[...,[2,1,0]]),mask,4,cv2.INPAINT_TELEA)
    b=a.copy(); b[...,:3]=bgr[...,[2,1,0]]
    # render at 4x, fit to (w-8)*SX display px, then squeeze horizontally by 1/SX
    S=4; size=15.5
    while True:
        f=ImageFont.truetype(relabel.FONT,int(size*S)); l,t,r,bb=f.getbbox(text,anchor='ls')
        if (r-l)/S<=(w-10)*SX or size<8: break
        size*=0.95
    capH=-f.getbbox('H',anchor='ls')[1]
    W=int(r-l+12*S); H=int(f.size*2); im=Image.new('L',(W,H)); d=ImageDraw.Draw(im)
    d.text((6*S-l,H//2+capH//2),text,font=f,fill=255,anchor='ls')
    fill=np.array(im.resize((max(1,int(W/S/SX)),H//S),Image.LANCZOS)).astype(np.float32)/255
    ol=cv2.GaussianBlur(cv2.dilate(fill,np.ones((3,3),np.uint8)),(0,0),0.8); ol=np.clip(ol*1.6,0,1)
    hh,ww=fill.shape; X=int(round(x+w/2-ww/2)); Y=int(round(y+h/2-hh/2))
    out=b.astype(np.float32)
    for layer,c in ((ol,(14,16,12)),(fill,col)):
        rg=out[Y:Y+hh,X:X+ww]; A=layer[...,None]; da=rg[...,3:4]/255; oa=A+da*(1-A)
        rg[...,:3]=(np.array(c,np.float32)*A+rg[...,:3]*da*(1-A))/np.maximum(oa,1e-6); rg[...,3:4]=oa*255
    return np.clip(out,0,255).astype(np.uint8)
for k,box in enumerate(boxes):
    img=squeezed(img,box,TECH[k//2])
# ---- the rest of CityView_PK: city buttons, Proposals bars, gambit names, switch labels
import relabel_tags
from relabel_cv import word
BTN=[((31,792),'Battlefield'),((95,792),'Battlefield'),((328,817),'Battlefield'),((391,817),'Battlefield'),
     ((367,772),'Tribes'),((431,772),'Tribes'),((200,786),'Tribes'),((263,786),'Tribes'),
     ((95,836),'Gambit'),((287,860),'Gambit'),((351,861),'Gambit'),((415,861),'Gambit'),
     ((287,904),'Officers'),((351,905),'Officers'),((415,905),'Officers'),((479,940),'Officers'),
     ((159,912),'Tech'),((223,916),'Tech'),((31,921),'Tech'),((95,921),'Tech')]
import textstyle
SRC0=img.copy()
XS=(0,64,128,168,192,232,256,296,320,336,360,384,400,448)
def cellbox(cx,cy):
    x0=max(v for v in XS if v<=cx-20); Y0=max(0,cy-30); col=ORIG[Y0:cy+30,x0:x0+63,3]>90
    rows=col.any(1); c=cy-Y0; a=b=c
    while a>0 and rows[a-1]: a-=1
    while b<len(rows)-1 and rows[b+1]: b+=1
    xs=np.nonzero(col[a:b+1].any(0))[0]
    return (x0+int(xs.min()),Y0+a,int(xs.max()-xs.min()+1),b-a+1)
items=[(cellbox(cx,cy),t) for (cx,cy),t in BTN]; print([b for b,_ in items])
LOG=[]; img=textstyle.relabel_buttons(img,items,cap=10,side=9,bold=0,log=LOG); print(LOG)
# Proposals bars: text shape from the dark gold state
x,y,w,h=830,8,190,40; L=textstyle.lum(SRC0[y:y+h,x:x+w])
m=np.zeros((h+2,w+2),bool); m[6:h-6,30:w-22]=(L>75)[6:h-6,30:w-22]
m=cv2.dilate(m.astype(np.uint8),np.ones((5,5),np.uint8)).astype(bool)
for box in ((830,8,190,40),(830,64,190,40),(297,199,191,41),(270,256,190,40)):
    inf=textstyle.analyse_button(SRC0,box,mask=m)
    img=textstyle.button_text(img,box,'Proposals',inf,cap=10.5,maxw=box[2]-60,bold=0)
# Medical City tag (sprite 53): wider English tag in free space, sprite table re-pointed
import citytags
E=citytags.entries(o); assert E[53]==[460,284,44,20,0,0],E[53]
X,Y=414,969; assert not ORIG[Y-1:Y+21,X-1:X+citytags.TAGW+1,3].any()
img[Y:Y+20,X:X+citytags.TAGW]=citytags.make(ORIG[284:304,460:504],'Medical')
citytags.set_entry(o,53,[X,Y,citytags.TAGW,20,0,0])
LBL=[((264,307,77,30),'Tribes'),((258,737,73,26),'Tribes'),((6,742,73,25),'Tribes'),((89,740,74,28),'Tribes'),
     ((258,935,49,24),'Cancel'),((313,934,51,26),'Subjugate'),((370,934,49,25),'Subjugate'),((460,252,53,29),'Subjugate'),
     ((778,150,49,25),'Subjugate'),((129,941,51,27),'Forces'),((186,946,49,25),'Forces'),((2,950,49,25),'Forces'),
     ((59,951,48,23),'Cancel'),((241,969,52,27),'Cancel'),((299,971,48,23),'Cancel'),((352,968,53,29),'Forces')]
for box,t in LBL:
    img=textstyle.text_sprite(img,box,t)
GN=['Seek Talent Plan','Sow Discord','Plunder Plan','Rally Plan','Shrink Earth Plan','Seize Food Plan','Cut Roads Plan',
    'Mediation Plan','Seal Plan','Seek Wealth Plan','Poison Spring Plan','Master Craftsman Plan','Rabble Plan',
    'Forget Tactic Plan','City Lock Plan']
def rows(x0,x1,y0,y1):
    r=np.where((img[y0:y1,x0:x1,3]>100).any(1))[0]+y0; g=[];a0=r[0];p0=r[0]
    for v in r[1:]:
        if v>p0+1: g.append((a0,p0)); a0=v
        p0=v
    g.append((a0,p0)); return [q for q in g if q[1]-q[0]>6]
for x0,x1,y0,y1 in ((452,521,425,728),(511,579,722,1024),(579,647,722,1024)):
    gr=rows(x0,x1,y0,y1); assert len(gr)==15,(x0,gr)
    for (a0,a1),t in zip(gr,GN):
        cy=(a0+a1)//2; img=word(img,(x0,cy-10,x1-x0,20),t,cap=8,flat=True)
Image.fromarray(img).save('work/ui/pk46_en.png')
g2=g1t.write_rgba(g,img,0); o[go:go+gs]=g2
c=lzp.compress(bytes(o)); assert lzp.decompress(c)==bytes(o)
open('out/panel_pk46.lzp','wb').write(c)
import hashlib; print(len(ent),hashlib.sha256(ent).hexdigest(),len(c))
