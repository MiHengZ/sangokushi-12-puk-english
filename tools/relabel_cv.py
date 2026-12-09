"""City view / command bar graphics in English.
 Data/UI/40_strategy/CityView.LZP : command buttons, Gambit / Proceed hexes, Proposals / Develop Gambit bars,
                                    command sub-menu words, plot labels (texture 2)
 PK/Data/UI/10_info/10_prt_cityinfo_fnt_*_pk.LZP : facility name plates (64x28 rows)
Outputs out/cityview.lzp and out/cityinfo_fnt_*.lzp"""
import sys,json,numpy as np,cv2
sys.path.insert(0,'tools'); import lzp,g1t,relabel,relabel_tags,textstyle
from PIL import Image,ImageDraw,ImageFont
S='/mnt/user-data/uploads/San12WPK/'

def word(a,box,text,two=None,cap=None,flat=False):
    P=64; ap=np.pad(a,((P,P),(P,P),(0,0))); x,y,w,h=box
    r=_word(ap,(x+P,y+P,w,h),text,two,cap,flat); return r[P:-P,P:-P]

def _word(a,box,text,two=None,cap=None,flat=False):
    """text-only sprite (transparent background): redraw keeping fill / outline / glow colours"""
    x,y,w,h=box; reg=a[y:y+h,x:x+w].astype(int); A=reg[...,3]
    if (A>150).sum()<10: print('  empty',box,text); return a
    solid=(A>200).astype(np.uint8)
    core=cv2.erode(solid,np.ones((3,3),np.uint8)).astype(bool); edge=solid.astype(bool)&~core
    if not core.any(): core=solid.astype(bool)
    lum=reg[...,:3].mean(2)
    fill=tuple(int(np.median(reg[...,i][core])) for i in range(3))
    ol=tuple(int(np.median(reg[...,i][edge])) for i in range(3)) if edge.any() else (20,16,14)
    soft=(A>15)&(A<=200); glow=None
    if flat:
        op=A>150; L=lum[op]
        fill=tuple(int(np.median(reg[...,i][op&(lum>=np.percentile(L,80))])) for i in range(3))
        o2=A>60; L2=lum[o2]; ol=tuple(int(np.median(reg[...,i][o2&(lum<=np.percentile(L2,10))])) for i in range(3)); 
        if sum(abs(fill[i]-ol[i]) for i in range(3))<40: ol=None
    elif soft.sum()>0.25*solid.sum():
        glow=tuple(int(np.median(reg[...,i][soft])) for i in range(3)); ga=float(np.median(A[soft]))/255
    b=a.copy(); b[y:y+h,x:x+w]=0
    lines=two or [text]; n=len(lines)
    c=cap or (h*0.42 if n==1 else h*0.30)
    out=b
    for k,t in enumerate(lines):
        cy=y+h/2 if n==1 else y+h*(0.30+0.40*k)
        if glow:
            tmp=np.zeros_like(out); tmp=relabel.draw(tmp,t,x+w/2,cy,c,glow,w-2,outline=glow)
            al=cv2.GaussianBlur(cv2.dilate(tmp[...,3],np.ones((3,3),np.uint8)),(0,0),2.0).astype(np.float32)/255*ga
            o=out.astype(np.float32); da=o[...,3:4]/255; A2=al[...,None]; oa=A2+da*(1-A2)
            o[...,:3]=(np.array(glow,np.float32)*A2+o[...,:3]*da*(1-A2))/np.maximum(oa,1e-6); o[...,3:4]=oa*255
            out=np.clip(o,0,255).astype(np.uint8)
        out=relabel.draw(out,t,x+w/2,cy,c,fill,w-2,outline=ol)
    return out

def load(p,tex=None):
    d=open(S+p,'rb').read(); o=bytearray(lzp.decompress(d)); go,gs=lzp.link_entries(o)[0]
    return d,o,go,gs

def save(o,go,gs,imgs,dst):
    g=bytes(o[go:go+gs])
    for j,im in imgs.items(): g=g1t.write_rgba(g,im,j)
    o[go:go+gs]=g; c=lzp.compress(bytes(o)); assert lzp.decompress(c)==bytes(o)
    open(dst,'wb').write(c); return c

if __name__=='__main__':
    import hashlib
    # ---------- CityView.LZP ----------
    d,o,go,gs=load('Data/UI/40_strategy/CityView.LZP'); g=bytes(o[go:go+gs])
    t0=g1t.read_rgba(g,0).copy(); t2=g1t.read_rgba(g,2).copy()
    bx=json.load(open('work/cv_boxes.json'))
    WORDS={'官爵':'Title','増築':'Expand','製造':'Produce','研究':'Research','求人':'Employ','加増':'Raise Pay','新設':'Create',
           '呼寄':'Summon','輸送':'Transport','編制':'Organize','褒美':'Reward','方針':'Policy','移動':'Move','処罰':'Punish',
           '出陣':'Sortie','建設':'Build','配属':'Assign'}
    seq={3:'建設',4:'建設',5:'建設',44:'官爵',45:'増築',46:'増築',47:'増築',48:'増築',49:'官爵',50:'官爵',51:'官爵',52:'製造',53:'製造',
         54:'研究',55:'研究',56:'研究',57:'研究',58:'製造',59:'製造',60:'求人',61:'求人',62:'求人',63:'求人',64:'加増',65:'加増',66:'加増',
         67:'加増',68:'新設',69:'呼寄',70:'呼寄',71:'輸送',72:'輸送',73:'輸送',74:'編制',75:'呼寄',76:'輸送',77:'編制',78:'編制',79:'編制',
         80:'褒美',81:'方針',82:'方針',83:'方針',84:'移動',85:'移動',86:'移動',87:'処罰',88:'処罰',89:'出陣',90:'出陣',91:'出陣',92:'褒美',
         93:'処罰',94:'出陣',95:'褒美',96:'褒美',97:'方針',98:'新設',99:'新設',100:'新設',101:'建設',102:'呼寄',103:'配属',104:'処罰',
         105:'移動',106:'配属',107:'配属',108:'配属'}
    src0=t0.copy()
    for k,jp in seq.items():
        t0=textstyle.text_sprite(t0,tuple(bx[k]),WORDS[jp])
    BTN={20:'Diplomacy',21:'Diplomacy',22:'Diplomacy',23:'Diplomacy',24:'District',26:'District',27:'District',28:'District',
         25:'Main',41:'Main',43:'Main',29:'Military',30:'Military',31:'Military',35:'Military',32:'Personnel',33:'Personnel',
         36:'Personnel',37:'Personnel',34:'Rewards',38:'Rewards',39:'Rewards',40:'Rewards',42:'Back'}
    LOG=[]
    t0=textstyle.relabel_buttons(t0,[(bx[k],t) for k,t in BTN.items()],cap=10,side=9,bold=0,log=LOG); print(LOG)
    # Proposals / Develop Gambit / In Progress bars (4 states each): the text shape is taken from the dark state
    # (bright lettering on a near-black bar) and used to clean all four states
    for words,dark in (((0,1,6,7),0),((8,9,10,12),8),((13,11,14,15),13)):
        t={0:'Proposals',8:'Develop Gambit',13:'In Progress'}[dark]
        x,y,w,h=bx[dark]; reg=src0[y:y+h,x:x+w]; L=textstyle.lum(reg)
        m=np.zeros((h+2,w+2),bool); m[6:h-6,30:w-22]=(L>75)[6:h-6,30:w-22]
        m=cv2.dilate(m.astype(np.uint8),np.ones((5,5),np.uint8)).astype(bool)
        for k in words:
            box=tuple(bx[k]); inf=textstyle.analyse_button(src0,box,mask=m)
            t0=textstyle.button_text(t0,box,t,inf,cap=10.5,maxw=box[2]-60,bold=0)
    for (x,y) in ((336,200),(456,200),(576,220),(696,220)):
        t0=relabel_tags.button(t0,x+46,y+42,'Gambit',bw=60,bh=34,cap=12,maxw=66)
    for (x,y) in ((912,446),(0,654),(104,654),(208,654)):
        t0=relabel_tags.button(t0,x+46,y+42,'Proceed',bw=60,bh=34,cap=12,maxw=66)
    GL=['Seek Talent Plan','Sow Discord','Plunder Plan','Rally Plan','Shrink Earth Plan','Seize Food Plan','Cut Roads Plan',
        'Mediation Plan','Seal Plan','Seek Wealth Plan']
    for k,t in enumerate(GL):
        for x0,x1 in ((576,644),(644,712),(712,780)):
            t0=word(t0,(x0,k*20,x1-x0,20),t,cap=8,flat=True)
    # plot labels (texture 2): two columns, 11 rows
    PL=['Market','Farm','Barracks','Workshop','Plot Office','Gambit Hall','Academy','Recruiting','Recruiting','Patrol Office','Empty Lot']
    al=t2[0:200,0:100,3]>30; rows=np.where(al.any(1))[0]
    grp=[];s=rows[0];p=rows[0]
    for r in rows[1:]:
        if r>p+1: grp.append((s,p)); s=r
        p=r
    grp.append((s,p)); print('plot label rows',grp)
    assert len(grp)==11,grp
    for (y0,y1),t in zip(grp,PL):
        for x0,x1 in ((0,49),(49,98)):
            t2=word(t2,(x0,y0-1,x1-x0,y1-y0+3),t,cap=(y1-y0)*0.52,flat=True)
    Image.fromarray(t0).save('work/ui/cv0_en.png'); Image.fromarray(t2).save('work/ui/cv2_en.png')
    # city trait / status tags: wider English tags in free space of texture 0, sprite table re-pointed
    import citytags
    T2=g1t.read_rgba(g,2)
    TAGS={165:'Normal',166:'Major City',167:'Academic',168:'Agricultural',169:'Commercial',170:'Cut Off'}
    SLOTS=[(0,974),(76,974),(338,990),(414,990),(490,990),(566,990)]
    E=citytags.entries(o)
    for (i,txt),(sx,sy) in zip(TAGS.items(),SLOTS):
        x,y,w,h,tx,f=E[i]; assert (w,h,tx)==(44,20,2),E[i]
        if i!=170: x,y=E[165][:2]   # green tags all built from the clean two-character 通常 tag
        im=citytags.make(T2[y:y+h,x:x+w],txt); X,Y=sx+2,sy+1
        assert not t0[Y-1:Y+21,X-1:X+citytags.TAGW+1,3].any()
        t0[Y:Y+20,X:X+citytags.TAGW]=im
        citytags.set_entry(o,i,[X,Y,citytags.TAGW,20,0,0])
    # Assign map: stat names over the buildings (4 rows of 32x16): cream lettering, black outline, like the digits next to them
    x,y,w,h=E[198][:4]; assert (x,y,w,h)==(432,440,32,64)
    dg=T2[360:376,328:448].astype(int); m=(dg[...,3]>240)&(dg[...,:3].mean(2)>200); col=tuple(int(np.median(dg[...,i][m])) for i in range(3))
    t2[y:y+h,x:x+w]=0; K=8
    for k,s_ in enumerate(('LDR','WAR','INT','POL')):
        f=ImageFont.truetype('/home/claude/fonts/eb-garamond-600.ttf',14*K); tw=f.getlength(s_)
        im=Image.new('L',(40*K,16*K)); ImageDraw.Draw(im).text((20*K-tw/2,12.4*K),s_,font=f,fill=255,anchor='ls'); fw=28.0
        if tw/K>fw: im=im.resize((int(40*K*fw*K/tw),16*K)); q=Image.new('L',(40*K,16*K)); q.paste(im,((40*K-im.width)//2,0)); im=q
        fine=np.asarray(im,np.float32)/255; fine=fine[:,4*K:36*K]
        ol=cv2.dilate(fine,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(3*K+1,3*K+1)))
        ds=lambda q:q.reshape(16,K,32,K).mean((1,3))
        A=np.clip(ds(fine)*1.2,0,1); B=np.maximum(ds(ol),A); rgb=np.array(col,np.float32)*(A/np.maximum(B,1e-6))[...,None]
        t2[y+16*k:y+16*k+16,x:x+w]=np.dstack([rgb,B*255]).clip(0,255).astype(np.uint8)
    c=save(o,go,gs,{0:t0,2:t2},'out/cityview.lzp')
    print('CityView',len(d),hashlib.sha256(d).hexdigest(),len(c))
    # ---------- PK facility plates ----------
    FP=[('Market',None),('Farm',None),('Barracks',None),('Workshop',None),('Plot Office',['Plot','Office']),('Gambit Hall',['Gambit','Hall']),
        ('Academy',None),('Recruiting',None),('Patrol Office',['Patrol','Office'])]
    for nm in ('0','1','state','disable'):
        p=f'PK/Data/UI/10_info/10_prt_cityinfo_fnt_{nm}_pk.LZP'
        d,o,go,gs=load(p); im=g1t.read_rgba(bytes(o[go:go+gs]),0).copy()
        for k,(t,two) in enumerate(FP):
            im=word(im,(0,k*20,64,20),t,cap=7.6 if t=='Patrol Office' else 9,flat=True)
        Image.fromarray(im).save(f'work/ui/fnt_{nm}_en.png')
        c=save(o,go,gs,{0:im},f'out/cityinfo_fnt_{nm}.lzp')
        print(nm,len(d),hashlib.sha256(d).hexdigest(),len(c))
