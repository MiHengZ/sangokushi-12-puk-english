"""Battle screen atlases: BattleUI / BattleUI2 / BattleUI_PK / BattleHisaku / AfterBattle / SingleCombat(_PK) / MapWar / 50_UnitLocate."""
from battle_common import *
from relabel_battle_info import TAC
B = U + 'Data/UI/50_battle/'; P = U + 'PK/Data/UI/50_battle/'
W, DK = (250, 248, 240), (15, 12, 10)
def big(at, i, words, size, top=(250, 250, 250), bot=(214, 214, 214), halo=(18, 14, 14)):
    """large title: small-cap look (first letters bigger), soft dark halo"""
    x, y, w, h = at.E[i][:4]; parts = []; X = 0; s2 = size * .8
    ls = words.split('\n'); lead = size * .95; c = np.zeros((h, w, 4), np.float32); m = np.zeros((h, w), np.float32)
    def width(l): return sum(tw(q[0], size) + tw(q[1:].upper(), s2 if q != 'HQ' else size) for q in l.split(' ')) + size * .28 * (len(l.split(' ')) - 1)
    while max(map(width, ls)) > w - (24 if w > 200 else 6): size -= .5; s2 = size * .8
    for k, l in enumerate(ls):
        X = w / 2 - width(l) / 2; base = h / 2 + size * .33 + (k - (len(ls) - 1) / 2) * lead
        for q in l.split(' '):
            if q == 'HQ': m = np.maximum(m, mask((h, w), q, size, x=X, base=base, maxw=999)); X += tw(q, size) + size * .28; continue
            m = np.maximum(m, mask((h, w), q[0], size, x=X, base=base, maxw=999)); X += tw(q[0], size)
            m = np.maximum(m, mask((h, w), q[1:].upper(), s2, x=X, base=base, maxw=999)); X += tw(q[1:].upper(), s2) + size * .28
    over(c, np.clip(cv2.GaussianBlur(glow(m, 3, 2), (0, 0), 3) * 1.4, 0, 1), halo, .85) if w > 100 else None; over(c, glow(m, 1, .8), halo, .9)
    y0 = h / 2 - size * .5 * len(ls); at.put(i, over(c, m, grad(h, w, top, bot, y0, h - y0)))
def words(at, i, t, size, col=W, maxw=None, **kw):
    x, y, w, h = at.E[i][:4]; at.put(i, text(np.zeros((h, w, 4), np.float32), t, size, col, out=DK, ok=.95, r=1, s=.9, cx=w / 2, maxw=maxw or w - 8, **kw))
HEXC = {0: ((228, 222, 190), (60, 45, 5), .55), 1: ((255, 255, 252), (70, 50, 5), .75), 2: ((50, 45, 40), (255, 250, 200), .5), 3: ((165, 165, 165), (55, 55, 55), .6)}
HK = Atlas(B + 'BattleHisaku.LZP'); PK = Atlas(P + 'BattleUI_PK.LZP')
NAMES = ['Null', 'Far\nSight', 'Ambush', 'Empty\nFort', 'Reinforce', 'Return', 'No\nSortie', 'Inspire', 'Chain', 'No\nReturn', 'False\nReport', 'Tunnel', 'Command', 'Healing', 'Capture']
FACE = []
for st in range(4):
    f, n = mode_face([HK.get(4 * k + st) for k in range(10)] + [PK.get(48 + 4 * k + st) for k in range(5)], box=(26, 34, 94, 76)); FACE.append(f); print('hex face', st, 'min samples', int(n.min()))
def hexa(st, t, size=20):
    c = FACE[st].copy(); col, ol, ok = HEXC[st]; d = 1 if st == 2 else 0
    return text(c, t, size, col, out=ol, ok=ok, cx=60 + d, base=(60.5 if '\n' not in t else 51.5) + d, lead=19, maxw=74)
for k in range(10):
    for st in range(4): HK.put(4 * k + st, hexa(st, NAMES[k]))
HK.save('out/bhisaku.lzp'); sheet(HK, range(40), '/tmp/p_hk.png')

def strip(w, H, rows, cols, fn):
    s = np.zeros((H * rows, w * cols, 4), np.float32)
    for k, t in enumerate(TAC):
        c = np.zeros((H, w, 4), np.float32); fn(c, t); x, y = k // rows * w, k % rows * H; s[y:y + H, x:x + w] = c
    return s
def card(c, t):       # tactic name on a unit card, 56x32; the command cost digits sit at the lower right (x >= 44, y >= 17)
    ls = split2(t, 54, 42, 11.5); one = len(ls) == 1
    if not one and ls[1] == '': return text(c, t, 11.5, (255, 255, 255), out=(0, 0, 0), ok=0, cx=28, base=14, maxw=54)
    text(c, ls, 11.5, (255, 255, 255), out=(0, 0, 0), ok=0, cx=[23] if one else [28, 22], base=20 if one else 12, lead=13, maxw=[54, 42] if not one else 44)
# ---- BattleUI_PK
free = {68: (664, 64), 69: (664, 116), 70: (664, 168), 71: (664, 220), 72: (664, 272)}
line = {}
for st, i in enumerate(range(68, 73)):
    c = PK.get(i); d = 1 if st in (2,) else 0; disc(c, 33 + d, 25 + d, 16 if st in (0, 1, 4) else 17, st < 2)
    col, ol = [((225, 235, 220), (10, 25, 10)), (W, (10, 30, 10)), ((30, 45, 20), (230, 255, 200)), ((30, 45, 20), (230, 255, 200)), ((130, 130, 130), (30, 30, 30))][st]
    line[i] = text(c, 'Icons', 14, col, out=ol, ok=.6, cx=33 + d, base=29.5 + d, maxw=27)
s28, s29 = PK.get(28), PK.get(29); grids = {}
old = {i: PK.get(i) for i in (2, 28, 29)}
for i in (45, 46, 47, 68, 69, 70, 71, 72, 2, 29): x, y, w, h = PK.E[i][:4]; PK.a[y:y + h, x:x + w] = 0
PK.move(45, (0, 0, 96, 480)); PK.move(46, (0, 480, 72, 360)); PK.move(47, (352, 768, 616, 256)); PK.move(29, (0, 840, 120, 28)); PK.move(2, (0, 868, 120, 44))
for i, (x, y) in free.items(): PK.move(i, (x, y, 68, 52)); PK.put(i, line[i])
E = PK.E
for i in range(73):                              # no two sprites may overlap (whole-atlas panels 34-37 excepted)
    for j in range(i):
        a, b = E[i], E[j]
        if min(a[0] + a[2], b[0] + b[2]) > max(a[0], b[0]) and min(a[1] + a[3], b[1] + b[3]) > max(a[1], b[1]): print('overlap', i, a[:4], j, b[:4])
g45, g46 = np.zeros((480, 96, 4), np.float32), np.zeros((360, 72, 4), np.float32)
for k, t in enumerate(NAMES):
    two = '\n' in t                                # used-up gambit on the grey hexagon: inner face is ~78 px (own side) / ~56 px (enemy side) wide
    c = np.zeros((32, 96, 4), np.float32); g45[32 * k:32 * k + 32] = over(c, mask((32, 96), t, 17 if two else 19, cx=48, base=13 if two else 22, lead=15, maxw=72), (25, 20, 15))
    c = np.zeros((24, 72, 4), np.float32); g46[24 * k:24 * k + 24] = over(c, mask((24, 72), t, 13 if two else 15, cx=36, base=10 if two else 17, lead=11, maxw=52), (25, 20, 15))
PK.put(45, g45); PK.put(46, g46); PK.put(47, strip(56, 32, 8, 11, card)) if False else None
s = strip(56, 32, 8, 11, card); PK.put(47, s)
words(PK, 2, 'Shaken Avoided', 15); words(PK, 3, 'Special Attack Up', 15.5)
CREAM = (240, 225, 200)
words(PK, 28, 'Adviser', 15, CREAM, maxw=50); words(PK, 29, 'Defending Adviser', 15, CREAM, maxw=117); big(PK, 41, 'Defenders\nRetreat', 60)
import importlib; _a = sys.argv; rc_ = importlib.import_module('relabel_common')
for st in range(4):
    c = rc_.face(rc_.GREEN, st).astype(np.float32); fill, ol = rc_.text('Deploy\nUnits', 13)
    if st == 2: fill, ol = (np.roll(np.roll(q, 1, 0), 1, 1) for q in (fill, ol))
    rc_.put(c, ol, rc_.STY[st][1], rc_.STY[st][2]); rc_.put(c, fill, rc_.STY[st][0], 1); PK.put({0: 4, 1: 5, 2: 6, 3: 7}[st], c)
for k in range(5):
    for st in range(4): PK.put(48 + 4 * k + st, hexa(st, NAMES[10 + k]))
PK.save('out/bui_pk.lzp'); sheet(PK, [i for i in range(73) if i not in (36, 37)], '/tmp/p_pk.png')
# ---- BattleUI / BattleUI2
UPD = {176: 'Attack Up', 177: 'Attack Down', 178: 'Defense Up', 179: 'Defense Down', 180: 'Demolition Up', 181: 'Demolition Down', 182: 'Mobility Up', 183: 'Mobility Down', 184: 'WAR Up', 185: 'WAR Down', 186: 'INT Up', 187: 'INT Down',
       188: 'Vision Up', 189: 'Vision Down', 190: 'LDR Up', 191: 'LDR Down', 192: 'Range Up', 193: 'Range Down', 194: 'Attack Speed Up', 195: 'Attack Speed Down', 196: 'Duration Extended', 197: 'Command +1', 198: 'Command +1'}
def wipe(c, x0, y0, x1, y1):
    t = np.linspace(0, 1, x1 - x0)[None, :, None]; c[y0:y1, x0:x1] = c[y0:y1, x0 - 3:x0].mean(1, keepdims=True) * (1 - t) + c[y0:y1, x1:x1 + 3].mean(1, keepdims=True) * t
for fn, out in (('BattleUI.LZP', 'bui'), ('BattleUI2.LZP', 'bui2')):
    M = Atlas(B + fn)
    for i, t in enumerate(('All Units\nRouted', 'HQ Fallen', 'Time Up', 'Attackers\nRetreat', 'Defenders\nRetreat', 'Full\nSurrender', 'Enemy\nSurrenders')): big(M, i, t, 60 if '\n' in t else 72)
    for st in range(4): M.put(26 + st, hexa(st, 'Select\nGambit'))
    M.put(37, hexa(3, 'Gambit'))
    for i, st in ((155, 1), (156, 3)):
        c = M.get(i); inpaint(c, (18, 26, 74, 58), 14, i == 155, 1); col, ol, ok = ((255, 252, 235), (70, 50, 5), .7) if i == 155 else ((25, 25, 25), (120, 120, 120), .4)
        M.put(i, text(c, 'Gambit', 16.5, col, out=ol, ok=ok, cx=46, base=47, maxw=52))
    for st, i in enumerate(range(42, 47)):
        c = M.get(i); d = 1 if st == 2 else 0; disc(c, 17.5 + d, 17.5 + d, 15.3 if st != 3 else 16.3, st < 2)
        col, ol = [((225, 235, 220), (10, 25, 10)), (W, (10, 30, 10)), ((30, 45, 20), (230, 255, 200)), ((30, 45, 20), (230, 255, 200)), ((130, 130, 130), (30, 30, 30))][st]
        M.put(i, text(c, 'Auto', 12.5, col, out=ol, ok=.6, cx=17.5 + d, base=21.8 + d, maxw=26))
    for i, t in UPD.items(): words(M, i, t, 15.5)
    words(M, 158, 'Ready', 14, maxw=46); M.put(161, np.zeros((16, 24, 4), np.float32))
    c = M.get(215); c[:, 101:] = 0; M.put(215, c)
    c = M.get(201); c[1:16, 10:28] = np.median(c[1:16, 30:44], 1)[:, None]; c[:, 1:9] = c[:, 30:31]; c[:, 0:1] = 0; c[:, 9:10] = c[:, 30:31]; M.put(201, text(c, 'LDR', 11, (235, 230, 222), cx=13.5, base=12.3, maxw=21))
    for i in (211, 283):
        c = M.get(i); L = lum(c)
        for y0 in (17, 59):
            wipe(c, 146, y0 - 1, 204, y0 + 18); text(c, 'Total Troops', 13.5, (222, 190, 130), x=141, base=y0 + 13, maxw=72)
        M.put(i, c)
    words(M, 217, 'Paused', 25); words(M, 221, 'Battle Resumed', 22, maxw=146)
    c = M.get(222)
    for k, t in enumerate(('Unit Actions', 'Tactics', 'Gambits', 'Duels')): wipe(c, 26, 18 + 39 * k, 120, 45 + 39 * k); text(c, t, 17, (222, 190, 130), cx=73, base=37 + 39 * k, maxw=96)
    M.put(222, c); words(M, 255, 'Command Up', 23); words(M, 256, 'Command Down', 23, maxw=150)
    M.save(f'out/{out}.lzp')
sheet(M, [i for i in range(284) if i in list(range(7)) + list(range(26, 30)) + [37] + list(range(42, 47)) + [155, 156, 158, 161] + list(range(176, 199)) + [201, 211, 215, 217, 221, 222, 255, 256, 283]], '/tmp/p_bui.png')
# ---- results, duel, map, camps seen
AB = Atlas(B + 'AfterBattle.LZP')
for i, t, top, bot in ((0, 'Defeat', (255, 90, 80), (190, 20, 25)), (1, 'Draw', (255, 225, 195), (205, 160, 130)), (2, 'Victory', (245, 235, 120), (190, 160, 20))): big(AB, i, t, 30, top, bot)
words(AB, 3, 'Attackers', 20, (255, 235, 210), maxw=90); words(AB, 4, 'Defenders', 20, (255, 235, 210), maxw=90); AB.save('out/afterbattle.lzp')
SC = Atlas(P + 'SingleCombat_PK.LZP'); S0 = Atlas(B + 'SingleCombat.LZP'); MW = Atlas(B + 'MapWar.LZP')
def glowtitle(at, i, t, size, halo=(200, 90, 20)): big(at, i, t, size, (255, 245, 215), (225, 185, 120), halo)
glowtitle(SC, 13, 'Duel', 100); GO = ((240, 230, 110), (170, 140, 40)); big(SC, 15, 'VS', 84, *GO, (40, 30, 5)); big(MW, 1, 'VS', 84, *GO, (40, 30, 5))
for ids, col in (((7, 9, 11), (245, 215, 120)), ((8, 10, 12), (110, 110, 110)), ((29, 30, 31), (255, 85, 50))):
    for i, t in zip(ids, 'HEM'): words(SC, i, t, 20, col, maxw=22)
def plate(at, i, t, st):
    g = {17: (17, 23), 22: (22, 27)}[17 if at is SC else 22]
    c = np.zeros((58, 64, 4), np.float32) if st in (4, 5) or (at is S0 and st == 4) else mode_face([at.get(q + st) for q in g], 20 if st != 3 else 12, (9, 17, 55, 41))[0]
    if st == 4: over(c, np.clip(cv2.GaussianBlur(glow(mask((58, 64), t, 13, cx=32, base=(33 if '\n' not in t else 27), lead=12.5, maxw=50), 4, 3), (0, 0), 3) * 1.2, 0, 1), (225, 60, 30), .7)
    col, ol = [((235, 225, 190), (60, 45, 5)), ((255, 255, 250), (70, 50, 5)), ((50, 42, 30), (255, 250, 200)), ((140, 140, 140), (30, 30, 30)), ((255, 225, 150), (120, 20, 5)), ((120, 120, 120), (30, 30, 30))][st]; d = 1 if st == 2 else 0
    at.put(i, text(c, t, 13, col, out=ol, ok=.7, cx=32 + d, base=(33 if '\n' not in t else 27) + d, lead=12.5, maxw=46))
for k in range(6): plate(SC, 17 + k, 'Death-\nblow', k); plate(SC, 23 + k, 'Deflect', k)
for k in range(5): plate(S0, 22 + k, 'Death-\nblow', k); plate(S0, 27 + k, 'Counter', k)
CARD = {}
for k, t in enumerate(('Heaven', 'Earth', 'Man')):
    for st in range(5):
        i = 7 + 5 * k + st; c = S0.get(i)
        if st == 4: c = np.zeros_like(c); over(c, np.clip(cv2.GaussianBlur(glow(mask((76, 60), t, 16, cx=30, base=33, maxw=52), 4, 3), (0, 0), 3) * 1.2, 0, 1), (225, 60, 30), .7)
        else: c = mode_face([S0.get(7 + 5 * j + st) for j in range(3)], 14, (10, 12, 50, 44))[0]
        col, ol = [((75, 22, 22), (235, 232, 222)), ((140, 100, 100), (240, 238, 230)), ((60, 130, 50), (235, 255, 220)), ((85, 80, 72), (150, 155, 145)), ((255, 235, 170), (120, 20, 5))][st]
        S0.put(i, text(c, t, 16, col, out=ol, ok=.5, cx=30, base=33, maxw=48))
words(S0, 37, 'Round', 16, (245, 225, 180), maxw=50)
for k, t in enumerate(('1st', '2nd', '3rd', '4th', '5th')): words(S0, 39 + k, t, 15, (245, 225, 180), maxw=27)
UL = Atlas(P + '50_UnitLocate.LZP'); c = UL.get(45); h, w = c.shape[:2]; wipe(c, 40, 5, w - 40, h - 5); UL.put(45, text(c, 'Seeing Through Camps', 17, (255, 225, 190), out=(110, 10, 5), cx=w / 2, base=h / 2 + 5.5, maxw=w - 24))
for at, n in ((SC, 'duel_pk'), (S0, 'duel'), (MW, 'mapwar'), (UL, 'unitlocate')): at.save(f'out/{n}.lzp')
for at, r, n in ((AB, range(5), 'a'), (SC, [i for i in range(34) if i not in (3, 4, 5, 6, 14, 33)], 'b'), (S0, [i for i in range(7, 44)], 'c'), (MW, [1], 'd'), (UL, [45], 'e')): sheet(at, r, f'/tmp/p_x{n}.png')
