"""Paint English mock text over RTK12 screenshots, rendered the way the game's 4-bit font would look."""
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont
U='/mnt/user-data/uploads/'
SHOTS={'options':U+'66a8bceb-image.png','pause':U+'2379c7d3-image.png','advisor':U+'96bacee1-image.png','story':U+'a06841e9-image.png'}
F='/home/claude/fonts/'
def capratio(path):
    t=TTFont(path); os2=t['OS/2']; return getattr(os2,'sCapHeight',0)/t['head'].unitsPerEm or 0.65
def erase(img,box,mode):
    x0,y0,x1,y1=box; a=img[y0:y1,x0:x1].copy()
    g=cv2.cvtColor(a,cv2.COLOR_RGB2GRAY).astype(int)
    bg=cv2.medianBlur(g.astype(np.uint8),21).astype(int)
    m=((g-bg>28) if mode=='light' else (bg-g>28)).astype(np.uint8)
    m=cv2.dilate(m,np.ones((5,5),np.uint8))
    img[y0:y1,x0:x1]=cv2.inpaint(a,m*255,5,cv2.INPAINT_TELEA)
def draw(img,font,cell,x,y,runs,align='left',width=None):
    """runs: list of (text,(r,g,b)). y = top of the game's text cell. Alpha quantised to 16 levels."""
    path,cap=font; size=round(cell*0.62/cap)  # cap height ~62% of the cell, like the Japanese glyphs
    f=ImageFont.truetype(path,size)
    total=sum(f.getlength(t) for t,_ in runs)
    if align=='center': x=x+(width-total)/2
    H,W=img.shape[:2]
    for t,col in runs:
        layer=Image.new('L',(W,H)); ImageDraw.Draw(layer).text((x,y+cell*0.82),t,font=f,fill=255,anchor='ls')
        al=(np.asarray(layer)//16*17/255.0)[...,None]
        img[:]=(img*(1-al)+np.array(col)*al).astype(np.uint8)
        x+=f.getlength(t)
    return total
W=(236,228,210); D=(40,36,32); ORG=(255,96,48); BLU=(120,200,255); GOLD=(232,206,150)
def options(img,font):
    for b in [(470,395,1050,428),(475,446,622,672),(556,690,1362,786)]: erase(img,b,'light')
    for i,n in enumerate([3,2,2,2,4]):
        for j in range(n): erase(img,(658+200*j,451+48*i,842+200*j,475+48*i),'dark')
    for x,w,t in [(470,185,'Game Settings 2'),(660,190,'Battle Settings'),(860,190,'System Settings')]:
        draw(img,font,20,x,401,[(t,GOLD if x==470 else W)],'center',w)
    labels=['Officer Deaths','Promotions','New Treasures','In-Game Editing','Apply Edits']
    opts=[['None','Standard','Many'],['On','Off'],['Appear','Do Not Appear'],['On','Off'],['Both','Officers Only','Tactics Only','Neither']]
    for i,(l,o) in enumerate(zip(labels,opts)):
        y=453+48*i
        draw(img,font,20,475,y,[(l,GOLD)],'center',147)
        for j,t in enumerate(o): draw(img,font,20,650+200*j,y,[(t,D)],'center',197)
    help=['Sets whether changes made with Officer Edit and Tactic Edit are applied.',
          '“Both” applies the changes from both Officer Edit and Tactic Edit,',
          '“Officers Only” and “Tactics Only” apply only the chosen one,',
          'and “Neither” applies no changes.']
    for i,t in enumerate(help): draw(img,font,20,566,695+22*i,[(t,W)])
def pause(img,font):
    for i in range(10): erase(img,(860,392+40*i,1058,416+40*i),'dark')
    erase(img,(915,802,1003,828),'dark')
    for i,t in enumerate(['Save','Load','Edit','Options','Battle Practice','Records','Help','Start Menu','Demo Play','Quit Game']):
        draw(img,font,20,856,393+40*i,[(t,D)],'center',206)
    draw(img,font,20,911,805,[('Back',D)],'center',96)
def advisor(img,font):
    erase(img,(610,790,1160,890),'light')
    draw(img,font,24,622,794,[('Xun Yu',W)])
    L=[[('Also, depending on the ',W),('total Lv',ORG),(' of the facilities',W)],
       [('in a city, you gain ',W),('City Technologies',ORG),(' that',W)],
       [('greatly strengthen the city.',W)]]
    for i,r in enumerate(L): draw(img,font,24,722,794+32*i,r)
def story(img,font):
    erase(img,(712,790,1185,890),'light')
    L=[[('Yuan Shao',BLU),(', master of Hebei after defeating ',W),('Gongsun Zan',BLU),(',',W)],
       [('and ',W),('Cao Cao',BLU),(', who held ',W),('Emperor Xian',BLU),(' and spread across the',W)],
       [('Central Plains... a clash of the two powers was at hand.',W)]]
    for i,r in enumerate(L): draw(img,font,24,722,794+32*i,r)
FUN={'options':options,'pause':pause,'advisor':advisor,'story':story}
def render(name,font):
    img=np.array(Image.open(SHOTS[name]).convert('RGB')); FUN[name](img,font); return img
