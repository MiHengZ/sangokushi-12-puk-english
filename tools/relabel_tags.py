import sys,numpy as np,cv2;sys.path.insert(0,'tools');import relabel
from PIL import Image
def colored(a,box,pred,text,maxw,capf=0.62,outline=(8,14,8)):
    x,y,w,h=box; reg=a[y:y+h,x:x+w].astype(int)
    m=pred(reg[...,0],reg[...,1],reg[...,2])&(reg[...,3]>150)
    col=tuple(int(np.median(reg[...,i][m])) for i in range(3))
    mask=np.zeros(a.shape[:2],np.uint8); mask[y:y+h,x:x+w]=m.astype(np.uint8)*255
    mask=cv2.dilate(mask,np.ones((3,3),np.uint8))
    bgr=cv2.inpaint(np.ascontiguousarray(a[...,[2,1,0]]),mask,4,cv2.INPAINT_TELEA)
    b=a.copy(); b[...,:3]=bgr[...,[2,1,0]]
    ys,xs=np.nonzero(m)
    cx=x+(xs.min()+xs.max()+1)/2; cy=y+(ys.min()+ys.max()+1)/2; th=ys.max()-ys.min()+1
    return relabel.draw(b,text,cx,cy,th*capf,col,maxw,outline=outline)
green=lambda r,g,b:(g>110)&(g-r>45)&(g-b>45)
orange=lambda r,g,b:(r>170)&(g>90)&(b<120)&(r-b>80)

def button(a,cx,cy,text,bw=46,bh=26,cap=10.5,maxw=56,thr=28):
    x0,y0=int(cx-bw/2),int(cy-bh/2)
    reg=a[y0:y0+bh,x0:x0+bw]
    lum=cv2.cvtColor(np.ascontiguousarray(reg[...,:3]),cv2.COLOR_RGB2GRAY).astype(int)
    bgl=cv2.medianBlur(np.pad(lum,8,mode='edge').astype(np.uint8),17)[8:-8,8:-8].astype(int)
    d=lum-bgl; m=np.abs(d)>thr
    light=d[m].sum()>0          # text lighter than background?
    core=(d>thr*1.6) if light else (d<-thr*1.6)
    col=tuple(int(np.median(reg[...,i][core])) for i in range(3)) if core.any() else (230,230,230)
    mask=np.zeros(a.shape[:2],np.uint8); mask[y0:y0+bh,x0:x0+bw]=cv2.dilate(m.astype(np.uint8),np.ones((3,3),np.uint8))*255
    bgr=cv2.inpaint(np.ascontiguousarray(a[...,[2,1,0]]),mask,6,cv2.INPAINT_TELEA)
    b=a.copy(); b[...,:3]=bgr[...,[2,1,0]]
    bgcol=tuple(int(v) for v in np.median(b[y0:y0+bh,x0:x0+bw,:3].reshape(-1,3),axis=0))
    outline=(18,14,12) if light else tuple(min(255,v+25) for v in bgcol)
    return relabel.draw(b,text,cx,cy,cap,col,maxw,outline=outline)
