"""Tutorial pictures (resfiles_24_pk.bin entries 110-137, raw 532x400 BGRA) and 'Tactics Camp Effect' pop-ups (resfiles_25_pk.bin 99-110, 256x128 g1t).
Boxes are in the coordinates of a 0.9323-scale contact sheet tile (+14 px): (x0,y0,x1,y1,text[,align[,maxw]]). Orange highlight frames stay on top."""
import sys, os, hashlib; sys.path.insert(0, 'tools')
import numpy as np, cv2, g1t
from PIL import Image, ImageDraw, ImageFont
FONT = '/home/claude/fonts/eb-garamond-600.ttf'; K = 496 / 532
SERV = [(131,124,167,140,'Serving','L',52),(131,164,167,180,'Free','L',52),(131,204,167,220,'Captive','L',52)]
def panel(dx=0, dy=0, name='Liu Bei'):
    return [(a+dx,b+dy,c+dx,d+dy,*r) for a,b,c,d,*r in SERV+[(62,221,104,237,name,'C',74),(34,245,70,261,'Assigned','C',50),(88,245,125,261,'Facilities','C',52),(142,245,178,261,'Max')]]
STAT = [(34,379,70,391,'Order','L',60),(146,379,166,391,''),(34,289,70,305,'Troops','L',90),(34,312,88,328,'Recruit','L',90),(34,335,70,351,'Wounded','L',90),(34,358,70,374,'Defense','L',80)]
TABS = lambda x, y: [(x,y,x+40,y+20,'Basic','C',42),(x+52,y,x+90,y+20,'Military','C',44),(x+102,y,x+141,y+20,'Tech','C',42)]
GOLD = lambda x, y: (x, y, x+11, y+15, 'Gold', 'L', 22)
TECH = lambda: [(189,126,347,162,'Road Development','C',196),(125,174,211,201,'Market','L',100),(125,212,213,239,'Workshop','L',100),(125,251,213,278,'Academy','L',100)]
T = {
110:[(8,316,68,346,'Diplomacy','C',54),(74,316,134,346,'Rewards','C',54),(140,316,200,346,'District','C',50),(218,334,276,360,'Proceed','C',62)],
111:[(250,226,287,242,'Empty Lot','C',50),(168,309,206,325,'Empty Lot','C',50),(358,288,396,304,'Empty Lot','C',50),(451,180,487,196,'Farm')],
112:[(33,24,115,42,'190 AD  Jan','L',88),(155,24,191,42,'Liu Bei','L',56),(238,24,276,42,'Fame','L',38),(322,24,341,42,'Gold','L',34),(424,24,462,42,'Food','L',38)]+TABS(37,62)+[(41,94,80,112,'Pingyuan','C',44),(92,95,123,110,'Agricultural','C',38)]+panel()+STAT+[(441,338,477,354,'Empty Lot','C',50)],
113:[(71,139,107,155,'Empty Lot','C',50),(264,219,301,235,'Market','C',46),(138,232,175,248,'Market','C',40),(52,367,98,382,'Recruiting','C',56)],
114:[(51,94,96,109,'Recruiting','C',56),(8,318,56,344,'District','C',50),(80,336,138,362,'Proceed','C',62),(400,298,448,320,'Main','C',48)],
115:[(24,10,72,29,''),(30,55,66,73,'Renown','C',38),(74,47,167,65,'Fame rises','L',96),(74,70,112,88,'every turn','L',96),(429,39,466,54,'Empty Lot','C',50),(346,122,384,137,'Empty Lot','C',50),(436,180,470,196,'LDR'),(472,197,492,213,'Barracks','L',60),(462,219,491,235,'Drill','L',30)]
   +[(x,318,x+38,334,'POL','L',40) for x in (140,230,321,412)]+[(x,337,x+34,354,'Commerce','C',36) for x in (139,229,320,411)]+[(x,337,x+36,354,'Renown','C',36) for x in (176,268,358,449)],
116:[(330,90,368,105,'Empty Lot','C',50),(137,120,174,135,'Farm'),(457,72,492,87,'Market','C',44),(247,221,291,236,'Recruiting','C',56),(45,230,83,245,'Empty Lot','C',50),(147,330,185,345,'Market','C',44)],
117:[(6,38,43,56,'Fame','L',38),(88,38,109,56,'Gold','L',34),(190,38,230,56,'Food','L',38),(313,38,367,56,'Gambit P','L',52),(418,327,466,348,'Assign','C',54),(481,327,494,348,'Build','L',50)],
118:[(6,38,88,56,'190 AD  Jan','L',88),(126,38,164,56,'Liu Bei','L',56),(210,38,248,56,'Fame','L',38),(293,38,313,56,'Gold','L',34),(396,38,435,56,'Food','L',38)]+TABS(9,75)+[(14,108,50,126,'Pingyuan','C',40),(62,109,96,125,'Agricultural','C',38)]+panel(-29,13)
   +[(12,322,69,337,'Naval Skill','C',68),(90,322,148,337,'Disaster Prev.','C',70),(12,350,69,365,'Farm Dev.','C',68),(90,350,148,365,'Security Up','C',70),(12,377,69,390,'Road Dev.','C',68),(90,377,148,390,'Fortification','C',70)],
119:[(5,22,68,41,'per Lv +10','L',86),(119,22,269,41,'Cavalry Defense per Lv +10','L',174),(319,22,392,41,'Cavalry Mobility','L',76),
    (119,52,192,70,'Archer Defense','L',78),(319,52,392,70,'Archer Range','L',80),(5,88,68,106,'per Lv +10','L',86),(119,88,269,106,'Archer Defense per Lv +10','L',174),(319,88,430,106,'Archer Range','L',112),
    (119,127,173,145,'Logistics','L',78),(319,127,373,145,'Medicine','L',78),(5,163,87,181,'Siege Performance','L',82),(119,163,287,181,'Food Used on the March','L',166),(319,163,430,181,'Wounded Recovery','L',112),
    (119,192,190,210,'Raise Volunteers','L',72),(319,192,392,210,'Civil Support','L',78),(119,228,230,246,'Recruits by Fame','L',112),(319,228,488,246,'Gold and Food by Fame','L',168),(268,309,312,331,'Back','C',44)]
   +[(143,70,169,85,'Bow','C',30),(187,70,215,85,'WAR'),(344,70,371,85,'Bow','C',30),(389,70,417,85,'WAR')]
   +[(x,y,x+13,y+15,'Gold','C',20) for x,y in ((48,70),(253,70),(452,70),(48,145),(253,145),(452,145),(48,210),(253,210),(452,210))]
   +[(126,145,154,160,'POL'),(187,145,215,160,'LDR'),(326,145,354,160,'POL'),(389,145,417,160,'INT'),(126,210,154,225,'WAR'),(187,210,215,225,'LDR'),(326,210,354,225,'POL'),(389,210,417,225,'INT')]
   +[(4,70,15,85,''),(4,145,15,160,''),(4,210,15,225,'')],
120:[(195,188,239,203,'Academy','C',50),(304,250,348,265,'Academy','C',50),(400,146,438,161,'Farm'),(117,273,154,288,'Empty Lot','C',50),(408,353,446,368,'Market','C',44),(242,370,280,385,'Barracks','C',48)],
121:[(9,15,62,28,'Recruit','L',80),(8,37,46,53,'Wounded','L',80),(8,60,46,76,'Defense','L',76),(8,83,46,99,'Order','L',60),(134,82,156,100,' mo'),(8,106,101,122,'Gambit Points Gain','L',118),(8,139,63,155,'Gold Balance','L',98),(8,162,83,178,'Food Income','L',98),
    (412,37,455,52,'Academy','C',50),(330,120,373,135,'Academy','C',50),(460,222,494,237,'Empty Lot','C',46),(220,357,278,379,'Proposals','C',84),(327,340,388,357,'Seek Talent','C',56),(418,320,462,343,'Military','C',50),(485,320,495,343,''),(403,361,494,380,'Lord Liu Bei, ','L',92)],
122:[(243,81,379,113,'Choose Demand','C',160),(93,169,150,188,'Yuan Shao','L',68),(205,169,243,188,'Favor','L',40),(364,169,439,188,'Chance','L',78),(458,169,493,188,'None','L',36),(111,224,186,243,'Proposal','L',80),(252,224,271,243,'Gold','C',34),(223,257,243,276,'Gold','L',40),(223,285,280,304,'Gold Balance','L',80),(293,328,333,347,'Change','C',70)],
123:[(127,48,262,81,'Choose Tribute','C',160),(5,137,53,156,'Shao','L',46),(89,137,128,156,'Favor','L',40),(247,137,322,156,'Chance','L',76),(349,137,388,156,'Yes'),(5,191,70,210,'Proposal','L',72),(124,191,164,210,'Tribute','C',50),(208,191,302,210,'No Demands','C',100),(106,225,127,244,'Gold','L',40),(106,253,163,272,'Gold Balance','L',84),(156,298,235,312,'Choose Terms','C',90)],
124:[(126,81,481,101,'Automatically raise the salary of officers who want it','L',352),(95,124,173,143,'Target Officer','L',88),(273,124,350,143,'Salary Raise','L',84),(186,160,219,175,'Discontent','C',34),(277,160,311,175,'Gratitude','C',34),(140,222,181,241,'Loyalty','L',46),(231,222,271,241,'Loyalty','L',46)],
125:[(135,105,176,125,'Target','L',56),(209,105,268,125,'Kong Rong','L',72),(322,105,362,125,'Beihai','L',44),(377,105,418,125,'Troops','L',50),(135,153,176,172,'Reinf.','L',56),(242,153,319,172,'Call Reinforcements','C',134),(125,191,184,211,'Reserves','L',54),(303,191,379,211,'Total Troops','L',84),(472,191,492,211,'Average','L',60),(116,229,193,249,'Acting Officer','L',82),(213,231,290,246,'Auto Organize','C',76),(311,231,388,246,'All Officers','C',74),(414,231,491,246,'Max Troops','C',74)],
126:[(207,35,249,51,'Barracks','C',46),(192,199,233,218,'Light Cavalry','C',100)],
127:[(207,35,249,51,'Barracks','C',46),(192,199,233,218,'Light Cavalry','C',100),(180,226,220,243,'Light Cavalry','L',110),(180,252,304,272,'Ram (Rams Left','L',140),(180,278,304,298,'Catapult (Catapults Left','L',150),(180,304,304,324,'Heavy Cavalry (Armor Left','L',136)],
128:[(258,194,335,208,'Auto Assign','C',78),(368,191,408,211,'List'),(254,228,295,248,'Sort'),(342,228,383,248,'Related','C',60),(286,272,312,295,'Close','C',44)],
129:[(10,319,56,344,'District','C',50),(82,334,140,361,'Proceed','C',62)],
130:[(9,318,55,343,'District','C',50),(81,334,139,361,'Proceed','C',62)],
131:[(33,24,115,42,'195 AD  Jun','L',88),(153,24,191,42,'Liu Bei','L',56),(236,24,247,42,'F','L',40)]+TABS(37,62)+[(40,94,80,112,'Xinye','C',42),(91,95,124,110,'Commercial','C',38),(139,95,172,110,'Cut Off','C',38)]+panel(name='Guan Yu')+STAT,
132:[(3,24,56,42,'AD  Jul','L',62),(94,24,132,42,'Liu Bei','L',56),(179,24,218,42,'Fame','L',38),(262,24,282,42,'Gold','L',34),(366,24,405,42,'Food','L',38),(3,62,18,81,'Basic','R',42),(30,62,69,81,'Military','C',44),(80,62,119,81,'Tech','C',42),(2,94,21,111,'yuan','L',19),(32,95,65,110,'Agricultural','C',38)]
   +[(a-59,b-1,c-59,d-1,*r) for a,b,c,d,*r in SERV]+[(5,219,43,237,'Liu Bei','C',52),(2,244,9,261,''),(29,244,67,261,'Facilities','C',50),(83,244,121,261,'Max'),(2,288,11,305,''),(2,309,38,330,''),(2,334,11,351,''),(2,357,11,374,''),(2,379,30,391,''),(87,379,108,391,''),(378,335,421,350,'Academy','C',50)],
133:TECH(),134:TECH(),135:TECH(),136:TECH(),
137:[(3,32,74,52,'Food Left','L',80),(275,242,318,262,'Adviser','C',64)],
}
def orange(a): return (a[...,0] > 205) & (a[...,1] > 50) & (a[...,1] < 135) & (a[...,2] < 70)
def draw(size, fill, text, box, align, maxw):
    """RGBA layer with the text, condensed (down to 74 %) and then reduced to fit maxw"""
    S = 4; x0, y0, x1, y1 = box; h = y1 - y0; px = min(h * 0.98, 30)
    while True:
        f = ImageFont.truetype(FONT, int(round(px * S))); w = f.getlength(text) / S; sx = min(1, maxw / w)
        if sx >= 0.76 or px < 8: break
        px -= 0.5
    bb = f.getbbox('H', anchor='ls'); cap = -bb[1] / S
    lay = Image.new('L', (int(w * S) + 8 * S, int(px * 2 * S)), 0); ImageDraw.Draw(lay).text((4 * S, int(px * 1.4) * S), text, font=f, fill=255, anchor='ls')
    lay = lay.resize((max(1, int(round(lay.width / S * sx))), lay.height // S), Image.LANCZOS)
    tw = w * sx; left = {'L': x0, 'C': (x0 + x1) / 2 - tw / 2, 'R': x1 - tw}[align] - 4 * sx; base = (y0 + y1) / 2 + cap / 2
    m = np.zeros((size[1] + 400, size[0] + 400), np.float32); X, Y = int(round(left)) + 200, int(round(base - int(px * 1.4))) + 200
    a = np.asarray(lay).astype(np.float32) / 255; m[Y:Y + a.shape[0], X:X + a.shape[1]] = a
    return np.clip(m[200:-200, 200:-200] * 1.15, 0, 1)
def relabel(im, items, conv=lambda v: v, d=2):
    a = im.copy(); org = orange(a); prot = cv2.dilate(org.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool); H, W = a.shape[:2]; todo = []
    er = np.zeros((H, W), np.uint8); L0 = a[..., :3].astype(int).mean(2)
    for it in items:
        x0, y0, x1, y1, t = it[:5]; al = it[5] if len(it) > 5 else 'C'; mw = it[6] if len(it) > 6 else (x1 - x0) * 1.15
        x0, y0, x1, y1 = [conv(v) for v in (x0, y0, x1, y1)]
        X0, Y0, X1, Y1 = max(0, int(x0) - 2), max(0, int(y0) - 2), min(W, int(np.ceil(x1)) + 2), min(H, int(np.ceil(y1)) + 2)
        reg = L0[Y0:Y1, X0:X1]; ok = ~prot[Y0:Y1, X0:X1]; bg = np.median(reg[ok]) if ok.any() else 0
        lo, hi = np.percentile(reg[ok], 3), np.percentile(reg[ok], 97); light = hi - bg > bg - lo
        m = (reg > bg + (hi - bg) * 0.35) if light else (reg < bg - (bg - lo) * 0.35); m &= ok
        strong = (reg > bg + (hi - bg) * 0.85) if light else (reg < bg - (bg - lo) * 0.85); strong &= ok
        col = np.median(a[Y0:Y1, X0:X1, :3][strong], axis=0) if strong.any() else np.array([230, 225, 210])
        er[Y0:Y1, X0:X1] |= m.astype(np.uint8); todo.append(((x0, y0, x1, y1), t, al, mw * (conv(1) - conv(0)), col, light))
    er = cv2.dilate(er, np.ones((2 * d + 1, 2 * d + 1), np.uint8)); er[prot] = 0
    rgb = cv2.inpaint(np.ascontiguousarray(a[..., :3]), er, 3, cv2.INPAINT_TELEA).astype(np.float32)
    for box, t, al, mw, col, light in todo:
        if not t: continue
        m = draw((W, H), None, t, box, al, mw)
        if light:                               # soft dark edge as on the original light lettering
            sh = cv2.GaussianBlur(np.roll(m, (1, 1), (0, 1)), (3, 3), 0) * 0.75; rgb = rgb * (1 - sh[..., None]) + 14 * sh[..., None]
        rgb = rgb * (1 - m[..., None]) + col * m[..., None]
    out = a.copy(); out[..., :3] = np.clip(rgb, 0, 255).astype(np.uint8); out[org] = im[org]; return out
CAMP = {'t': "Tactics Camp Effect", 1: "1. Defenders' attack and defense up", 2: "2. Routed units can break through", '3g': "3. Gate strength greatly raised", '3l': "3. Attackers gradually lose troops",
        '4v': "4. Defenders' vision up", '4m': "4. Defenders' mobility up", '4w': "4. Wounded in the camp recover"}
CB = {99:['3g'],101:['3g','4v'],103:['3g','4m'],105:['3g','4w'],107:['3l'],109:[]}
if __name__ == '__main__':
    lines = []; os.makedirs('out/tut', exist_ok=True)
    for n, items in T.items():
        raw = open(f'work/tut/p{n}.raw', 'rb').read(); a = np.frombuffer(raw, np.uint8).reshape(400, 532, 4)[:, :, [2, 1, 0, 3]].copy()
        o = relabel(a, [(x0, y0 - 14, x1, y1 - 14, *r) for x0, y0, x1, y1, *r in items], conv=lambda v: v / K)
        Image.fromarray(o).save(f'work/tut/e{n}.png'); b = o[:, :, [2, 1, 0, 3]].tobytes(); assert len(b) == len(raw)
        open(f'out/tut/tut{n}.raw', 'wb').write(b); lines.append(f'{len(raw)} {hashlib.sha256(raw).hexdigest()} tut{n}.raw -- tutorial picture {n}')
    for n0, ks in CB.items():
        for n in (n0, n0 + 1):
            g = open(f'work/tut/{n}.g1t', 'rb').read(); a = g1t.read_rgba(g, 0).copy(); L = a[..., :3].astype(int).mean(2)
            m = np.zeros(L.shape, np.uint8); m[8:27, 29:206] = L[8:27, 29:206] > 75; m[32:97, 8:207] = L[32:97, 8:207] > 60; m = cv2.dilate(m, np.ones((5, 5), np.uint8))
            nl = 2 + len(ks); m[34 + 16 * nl:] = 0; m[:7] = 0; m[28:31] = 0; m[:, :8] = 0; m[:, 207:] = 0; m[:28, :29] = 0
            rgb = a[..., :3].astype(np.float32)
            for y in range(L.shape[0]):
                if m[y].any(): ok = (m[y] == 0) & (np.arange(L.shape[1]) > 7) & (np.arange(L.shape[1]) < 207) & (np.arange(L.shape[1]) > (28 if y < 28 else 0)); rgb[y][m[y] > 0] = np.median(rgb[y][ok], axis=0) if ok.any() else rgb[y - 1][20]
            for k, (t, box) in enumerate([(CAMP['t'], (31, 9, 200, 26))] + [(CAMP[t], (10, 33 + 16 * j, 204, 48 + 16 * j)) for j, t in enumerate([1, 2] + ks)]):
                M = draw((L.shape[1], L.shape[0]), None, t, box, 'L', 192); sh = np.roll(M, (1, 1), (0, 1)) * 0.6
                rgb = rgb * (1 - sh[..., None]) + 10 * sh[..., None]; rgb = rgb * (1 - M[..., None]) + np.array([238, 226, 208]) * M[..., None]
            o = a.copy(); o[..., :3] = np.clip(rgb, 0, 255).astype(np.uint8); Image.fromarray(o).save(f'work/tut/ec{n}.png'); b = g1t.write_rgba(g, o, 0)
            open(f'out/tut/camp{n}.g1t', 'wb').write(b); lines.append(f'{len(g)} {hashlib.sha256(g).hexdigest()} camp{n}.g1t -- Tactics Camp effect pop-up {n}')
    open('out/tut/manifest_part.txt', 'w').write('\n'.join(lines) + '\n'); print(len(lines), len({l.split()[1] for l in lines}))
