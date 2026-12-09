"""Replace baked-in Japanese button labels in RGBA atlases with English."""
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
FONT='/home/claude/fonts/eb-garamond-600.ttf'

def find_label(a, cx, cy, rx=70, ry=16):
    """bbox of the label text (bright, unsaturated pixels) near (cx,cy)"""
    x0,y0=max(cx-rx,0),max(cy-ry,0); w=a[y0:cy+ry, x0:cx+rx].astype(int)
    r,g,b,al=w[...,0],w[...,1],w[...,2],w[...,3]
    mx=np.maximum(np.maximum(r,g),b); mn=np.minimum(np.minimum(r,g),b)
    cand=(mx-mn<40)&(al>180)
    top=np.percentile(mn[cand],99) if cand.any() else 255
    m=cand&(mn>max(90,top*0.72))
    ys,xs=np.nonzero(m)
    if len(xs)==0: return None
    return (x0+xs.min(), y0+ys.min(), x0+xs.max()+1, y0+ys.max()+1), int(np.median(mn[m])), m, (x0,y0)

def erase(a, bbox, m, org, pad=3):
    """inpaint the label text and its outline"""
    x0,y0=org; H,W=a.shape[:2]
    mask=np.zeros((H,W),np.uint8); mask[y0:y0+m.shape[0], x0:x0+m.shape[1]]=m.astype(np.uint8)*255
    bx0,by0,bx1,by1=bbox
    # everything in the text box that is lighter than the band also goes (antialiased edges, outline)
    mask=cv2.dilate(mask,np.ones((2*pad+1,2*pad+1),np.uint8))
    sub=np.zeros_like(mask); sub[by0-pad:by1+pad, bx0-pad:bx1+pad]=255; mask&=sub
    bgr=np.ascontiguousarray(a[...,[2,1,0]]); al=np.ascontiguousarray(a[...,3])
    bgr=cv2.inpaint(bgr,mask,5,cv2.INPAINT_TELEA); al=cv2.inpaint(al,mask,5,cv2.INPAINT_TELEA)
    out=a.copy(); out[...,:3]=bgr[...,[2,1,0]]; out[...,3]=al
    return out

def draw(a, text, cx, cy, cap, color, maxw, outline=(18,14,12)):
    """draw text centred at (cx,cy) with cap height ~cap px, white/grey fill + dark soft outline"""
    S=4
    size=cap*1.45
    while True:
        f=ImageFont.truetype(FONT,int(size*S))
        l,t,r,b=f.getbbox(text,anchor='ls')
        if (r-l)/S<=maxw or size<6: break
        size*=0.95
    capH=-f.getbbox('H',anchor='ls')[1]
    W=int((r-l)+12*S); Hh=int(f.size*2)
    im=Image.new('L',(W,Hh)); d=ImageDraw.Draw(im)
    base=Hh//2+capH//2
    d.text((6*S-l,base),text,font=f,fill=255,anchor='ls')
    im=im.filter(__import__('PIL.ImageFilter',fromlist=['x']).MaxFilter(3))  # slight extra weight
    fill=np.array(im.resize((W//S,Hh//S),Image.LANCZOS)).astype(np.float32)/255
    ol=cv2.GaussianBlur(cv2.dilate(fill,np.ones((3,3),np.uint8)),(0,0),0.8); ol=np.clip(ol*1.6,0,1)
    h,w=fill.shape; X=int(round(cx-w/2)); Y=int(round(cy-h/2))
    out=a.astype(np.float32)
    for layer,col in (((ol,outline),) if outline is not None else ())+((fill,color),):
        reg=out[Y:Y+h,X:X+w]; A=layer[...,None]
        src=np.array(col,np.float32)
        da=reg[...,3:4]/255
        oa=A+da*(1-A)
        rgb=(src*A+reg[...,:3]*da*(1-A))/np.maximum(oa,1e-6)
        reg[...,:3]=rgb; reg[...,3:4]=oa*255
    return np.clip(out,0,255).astype(np.uint8)

def relabel(a, cx, cy, text, rx=70, ry=16, widen=1.35):
    r=find_label(a,cx,cy,rx,ry)
    if r is None: raise ValueError(f'no label near {cx},{cy}')
    bbox,lum,m,org=r
    a=erase(a,bbox,m,org)
    bx0,by0,bx1,by1=bbox
    cap=(by1-by0)*0.72
    col=(lum,lum,lum)
    return draw(a,text,(bx0+bx1)/2,(by0+by1)/2,cap,col,maxw=(bx1-bx0)*widen), bbox
