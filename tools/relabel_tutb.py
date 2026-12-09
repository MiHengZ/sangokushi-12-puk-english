"""Battle tutorial pictures (resfiles_23_pk.bin entries 79-119, raw 532x400 BGRA): lettering removed (inpainted) and redrawn in English.
item = (mode, erase box, text, options); modes: F flat panel (colour taken from the old lettering), C cyan status words over the map, X big attack words (cyan / red)"""
import sys, os, struct, hashlib; sys.path.insert(0, 'tools')
import numpy as np, cv2
from PIL import Image
from battle_common import tw, mask, glow
from relabel_fx import word
CY, RED = (112, 232, 238), (232, 92, 72)
def F(x0, x1, y0, y1, t, **k): return ('F', (x0, y0, x1, y1), t, k)
def C(x0, x1, y0, y1, t, **k): return ('C', (x0, y0, x1, y1), t, k)
def X(x0, x1, y0, y1, t, col, **k): return ('X', (x0, y0, x1, y1), t, dict(col=col, **k))
def tags(x, y, dx, dy, w, h, on, size): 
    n = ['Champion', 'Duelist', 'Swiftness', 'Naval', 'Long Shot', 'Siege', 'Siegecraft', 'Calm', 'Strategist', 'Schemer']
    return [F(x + dx * (k % 5), x + dx * (k % 5) + w, y + dy * (k // 5), y + dy * (k // 5) + h, t, size=size, maxw=w + 5) for k, t in enumerate(n)]
AU = lambda *b: C(*b, 'Attack Up'); IU = lambda *b: C(*b, 'INT Up'); AD = lambda *b: C(*b, 'Attack Down')
def big(y): return [F(236, 296, y, y + 19, '')]
PANEL = [F(84, 122, -9, 7, 'Line', al='L', size=14), F(178, 212, -9, 7, 'Archers', al='R', size=14), F(226, 263, -9, 7, 'Type', al='L', size=14), F(305, 342, -9, 7, 'Rep. Crossbow', al='R', size=14, maxw=76),
    F(84, 122, 14, 29, 'LDR', al='L', size=15), F(174, 212, 14, 29, 'WAR', al='L', size=15), F(264, 302, 14, 29, 'INT', al='L', size=15), F(84, 121, 34, 51, 'Tactic', al='L', size=14.5, maxw=38), F(125, 204, 34, 51, 'Long Shot Strike', al='L', size=14.5, maxw=98),
    F(235, 315, 34, 51, 'Command Cost', al='L', size=14.5, maxw=88), F(112, 354, 59, 79, 'Raises own attack, range and vision;', al='L', x=93, size=15.5, maxw=285), F(112, 334, 83, 103, 'special-attacks all unit types', al='L', x=93, size=15.5, maxw=285),
    *tags(94, 116, 60, 30, 38, 16, 0, 13), F(84, 122, 181, 198, 'Combo', al='L', size=14.5, maxw=42), F(448, 486, 102, 120, 'List', size=17),
    F(440, 455, 143, 159, 'LDR', al='R', x=458, size=10.5), F(240, 255, 263, 279, 'LDR', al='R', x=258, size=10.5), F(340, 355, 263, 279, 'LDR', al='R', x=358, size=10.5), F(440, 455, 263, 279, 'LDR', al='R', x=458, size=10.5),
    F(216, 256, 216, 228, 'Sun Ce', size=14, cy=221), F(316, 356, 216, 228, 'L\u00fc Meng', size=14, cy=221), F(416, 456, 211, 229, 'Zhou Yu', size=14.5, maxw=80), F(206, 266, 330, 349, 'Sun Shangxiang', size=14.5, maxw=84), F(316, 356, 330, 349, 'Sun Quan', size=14.5, maxw=80), F(416, 456, 330, 349, 'Zhu Zhi', size=14.5, maxw=80),
    F(515, 532, 327, 346, 'Gambit', al='L', x=516, size=14.5, maxw=60), F(515, 532, 362, 381, 'Gambit', al='L', x=516, size=14.5, maxw=60)]
UNITBOX = lambda x, y, s: None
T = {
 79: [F(66, 127, 275, 303, 'Null', size=22), F(158, 197, 309, 337, 'Might\nof Wei', size=11, lead=12, cx=180, maxw=31), F(215, 253, 309, 337, 'Attack &\nDefense', size=11.5, lead=12, maxw=40), F(276, 313, 316, 331, 'Fire\nAttack', size=11.5, lead=12), F(333, 369, 316, 331, 'Valiant', size=11.5), F(391, 428, 316, 331, 'Assault', size=11.5),
      F(447, 487, 309, 334, 'Feint &\nStrike', size=11.5, lead=12, th=.25, inv=1), F(507, 532, 307, 329, 'Auto', size=11.5, cx=518), F(492, 522, 345, 371, 'Icons', size=13)],
 85: [AU(138, 201, 14, 28), AU(405, 468, 84, 98), AU(237, 299, 128, 143), AU(52, 116, 165, 180), AU(372, 435, 208, 223), AU(216, 279, 240, 255)],
 86: [F(252, 336, 86, 126, 'Cavalry', size=26, maxw=88, x=250, al='L'), F(98, 182, 274, 313, 'Spearmen', size=26, maxw=92, x=98, al='L'), F(407, 489, 274, 313, 'Archers', size=26, maxw=88, x=406, al='L')],
 87: [F(241, 282, 127, 147, 'Xu Chu', al='L', size=17, maxw=90)] + [F(243, 270, y0, y1, t, al='L', size=11.5, maxw=m) for y0, y1, t, m in ((150, 165, 'Line', 27), (166, 181, 'Troops', 34), (275, 290, 'Target', 34), (183, 198, 'LDR', 27), (199, 214, 'Attack', 34))]
     + [F(297, 326, 150, 165, 'Spearmen', al='R', size=11.5, maxw=52), F(335, 363, 150, 165, 'Type', al='L', size=11.5), F(392, 422, 150, 165, 'Light Spear', al='R', size=11.5, maxw=56), F(335, 363, 166, 181, 'Wounded', al='L', size=11.5, maxw=48),
        F(304, 332, 183, 198, 'WAR', al='L', size=11.5), F(304, 332, 199, 214, 'Defense', al='L', size=11.5, maxw=36), F(366, 394, 183, 198, 'INT', al='L', size=11.5), F(366, 394, 199, 214, 'Demol.', al='L', size=11.5, maxw=36),
        F(265, 292, 220, 236, 'Valiant', size=12, maxw=66), F(321, 378, 220, 235, 'Command Cost', al='L', size=11.5, maxw=62)] + [F(268, 279, 275, 290, '')] + tags(243, 240, 36, 18, 31, 14, 0, 8.5),
 88: [F(x, x + 21, y, y + 23, c, size=17) for y in (49, 182) for x, c in ((15, 'H'), (48, 'E'), (81, 'M'), (433, 'H'), (466, 'E'), (499, 'M'))] + [F(231, 299, 50, 70, '1st Round', size=17), F(231, 299, 183, 203, '3rd Round', size=17), F(231, 299, 316, 337, '5th Round', size=17),
      F(166, 202, 155, 193, 'Heaven', size=15, cx=184, col=(255, 235, 170), maxw=44, glow=1)],
 89: [F(243, 280, 65, 104, 'Heaven', size=18, maxw=56), F(117, 155, 255, 291, 'Man', size=18), F(372, 409, 255, 291, 'Earth', size=18)],
 90: [F(81, 118, 51, 70, 'Death-\nblow', size=12, lead=11.5), F(125, 161, 77, 96, 'Deflect', size=12, maxw=36)] + [F(x, x + 27, 63, 92, 'Earth', size=13, cy=75, col=(48, 140, 42), dark=1, both=.1) for x in (193, 253, 313)] + [F(372, 400, 63, 92, 'Man', size=13, cy=75),
      F(499, 527, 81, 106, 'OK', size=18, cx=513), F(247, 282, 260, 293, 'Earth', both=.12, size=16, cy=273, col=(255, 225, 150), glow=1)],
 91: [F(218, 254, 88, 107, 'Death-\nblow', size=12, lead=11.5), F(268, 293, 70, 99, 'Heaven', size=13, cx=282, cy=85, maxw=42, col=(250, 220, 145), glow=1), F(332, 401, 87, 109, '4th Round', size=17), F(217, 253, 274, 290, 'Deflect', size=12, maxw=38), F(268, 294, 255, 283, 'Earth', size=13, cx=282, cy=268, col=(250, 220, 145), glow=1),
      F(262, 301, 283, 302, 'Deflect', size=13, maxw=42), F(332, 401, 272, 293, '4th Round', size=17)],
 92: [F(90, 116, 85, 113, 'H', size=19), F(127, 153, 85, 113, 'E', size=19), F(164, 192, 85, 113, 'M', size=19), F(262, 307, 57, 98, 'Earth', size=18, cx=285, cy=80, col=(255, 235, 170), glow=1), F(340, 418, 87, 110, '4th Round', size=19),
      F(86, 116, 281, 311, 'H', size=19, col=(240, 74, 48)), F(126, 154, 281, 311, 'E', size=19, col=(240, 74, 48)), F(165, 196, 281, 311, 'M', size=19, col=(240, 74, 48)), F(340, 418, 284, 306, '5th Round', size=19)],
 93: [F(168, 249, 116 + 39 * k, 138 + 39 * k, t, size=18, maxw=112) for k, t in enumerate(('Unit Actions', 'Tactics', 'Gambits', 'Duels'))] + [F(300, 339, 118 + 39 * k, 137 + 39 * k, 'Auto', size=18) for k in range(4)] + [F(381, 421, 118 + 39 * k, 138 + 39 * k, 'Manual', size=18, maxw=66) for k in range(4)]
     + [F(284, 305, 290, 310, 'Close', size=18), F(45, 83, 283, 308, 'Feint &\nStrike', size=11.5, lead=12, th=.25, inv=1), F(8, 23, 287, 304, 'sault', al='R', x=24, size=11.5), F(105, 129, 282, 304, 'Auto', size=11.5, cx=114, cy=290, cursor=1), F(89, 121, 317, 348, 'Icons', size=13)],
 94: [F(0, 69, 244, 286, 'Ambush', al='L', x=2, size=24, maxw=74), F(115, 169, 301, 328, 'Volunteers', size=13, maxw=53, x=115, al='L'), F(196, 250, 301, 328, 'Thousand-\nLi Ride', size=12.5, lead=13, maxw=54, cx=222), F(276, 331, 301, 328, 'Army\nof One', size=13, lead=13, cx=303), F(361, 412, 296, 336, 'Skills\nDown', size=13, lead=13, cx=386), F(438, 496, 296, 331, 'Spear\nDefense Up', size=13, lead=13, th=.25, inv=1, maxw=54, cx=466)],
 95: [IU(97, 147, 83, 98), IU(50, 101, 149, 164), IU(155, 206, 163, 178), IU(48, 99, 208, 223), IU(35, 85, 272, 286), IU(156, 206, 278, 292)],
 96: [AD(248, 311, 69, 84), AD(381, 444, 78, 93), AD(233, 297, 108, 123), AD(280, 344, 142, 157), AD(430, 494, 147, 162), AD(343, 406, 197, 213)],
 98: [C(26, 152, 65, 84, 'Special Attack Up', size=15.5)],
 100: [F(435, 483, 17, 40, 'Unit', size=25), F(357, 392, 90, 108, 'Zhao Yun', al='L', size=15.5, maxw=80), F(32, 80, 359, 382, 'Gate', size=23)] + [F(360, 383, y0, y1, t, al='L', size=10, maxw=m) for y0, y1, t, m in ((110, 124, 'Line', 24), (124, 137, 'Troops', 30), (138, 151, 'LDR', 25), (151, 164, 'Attack', 27), (215, 228, 'Target', 30))]
      + [F(404, 428, 110, 124, 'Cavalry', al='R', size=10, maxw=40), F(436, 461, 110, 124, 'Type', al='L', size=10), F(484, 509, 110, 124, 'Light Cav.', al='R', size=10, maxw=48), F(436, 461, 124, 137, 'Wounded', al='L', size=10, maxw=42), F(411, 435, 138, 151, 'WAR', al='L', size=10), F(411, 435, 151, 164, 'Defense', al='L', size=10, maxw=27),
         F(462, 487, 138, 151, 'INT', al='L', size=10), F(462, 487, 151, 164, 'Demol.', al='L', size=10, maxw=32), F(371, 407, 170, 183, 'Lone Rider', size=10.5, maxw=56), F(423, 471, 170, 183, 'Command Cost', al='L', size=10, maxw=52)] + tags(360, 185, 30, 15, 27, 13, 0, 7.5),
 106: [F(417, 489, 30, 54, 'Defenders', size=23, maxw=100), F(50, 121, 344, 369, 'Attackers', size=23, maxw=100)],
 107: [X(243, 348, 145, 189, 'Poison Arrow', RED)], 108: [X(225, 330, 193, 236, 'Inner Strength', CY)], 109: [X(210, 319, 204, 247, 'Combo Attack', CY)], 110: [X(165, 268, 203, 246, 'Evade', CY)],
 112: [X(272, 377, 168, 214, 'Frenzied Thrust', RED)], 113: [X(255, 355, 192, 236, 'Rush', RED, cx=321, keep=(354, 190, 400, 240))], 114: [X(291, 399, 230, 274, 'Savage Strike', RED)], 115: [X(371, 480, 180, 224, 'Enraged', RED)], 116: [X(126, 273, 214, 260, 'Triple Shot', CY)],
 117: PANEL, 119: PANEL,
 118: [F(211, 261, 48, 67, 'Total Troops', al='L', x=205, size=13.5, maxw=71), F(246, 306, 67, 86, 'Cao Cao Army', al='R', size=16, maxw=100), F(211, 261, 90, 109, 'Total Troops', al='L', x=205, size=13.5, maxw=71), F(246, 306, 109, 128, 'Sun Quan Army', al='R', size=16, maxw=106),
       F(125, 382, 191, 213, "Brother, let's break through at once!", al='L', size=17.5, maxw=300), F(125, 173, 231, 253, 'Yes, ', al='L', size=17.5), F(184, 248, 231, 253, 'Sun Shangxiang', al='L', x=155, size=17.5, maxw=120), F(250, 260, 231, 253, '!', al='L', x=267, size=17.5)],
}
def orange(a): return (a[..., 0] > 205) & (a[..., 1] > 50) & (a[..., 1] < 135) & (a[..., 2] < 70)
def relabel(im, items, frame=True):
    H, Wd = im.shape[:2]; a = im[..., :3].astype(np.float32); org = orange(im) & frame; prot = cv2.dilate(org.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0; er = np.zeros((H, Wd), np.uint8); todo = []; L0 = a.mean(2)
    keepall = np.zeros((H, Wd), bool)
    for mode, (x0, y0, x1, y1), t, k in items:
        X0, Y0, X1, Y1 = max(0, x0), max(0, y0), min(Wd, x1), min(H, y1); reg = a[Y0:Y1, X0:X1]; R = reg.astype(int); ok = ~prot[Y0:Y1, X0:X1]
        if k.get('cursor'):
            q = np.zeros((H, Wd), np.uint8); cv2.fillPoly(q, [np.array([(116, 294), (117, 313), (121, 320), (131, 324), (140, 308), (132, 303)])], 1); ok &= q[Y0:Y1, X0:X1] == 0; prot |= q > 0
        if mode == 'F':
            l = L0[Y0:Y1, X0:X1]; bg = np.median(l[ok]); lo, hi = np.percentile(l[ok], 2), np.percentile(l[ok], 98); light = (hi - bg > bg - lo) if 'inv' not in k else k['inv'] == 0
            m = (l > bg + (hi - bg) * .32) if light else (l < bg - (bg - lo) * k.get('th', .32)); m = (np.abs(l - bg) > (hi - lo) * k['both']) if 'both' in k else m; st = (l > bg + (hi - bg) * .8) if light else (l < bg - (bg - lo) * .8); col = k.get('col') or np.median(reg[st & ok], 0); m &= ok; d = 2 if (y1 - y0) < 30 else 3
            m = cv2.dilate(m.astype(np.uint8), np.ones((2 * d + 1, 2 * d + 1), np.uint8)); er[Y0:Y1, X0:X1] |= m; todo.append((mode, (x0, y0, x1, y1), t, k, col, light and not k.get('dark')))
        elif mode == 'C':
            m = (R[..., 1] - R[..., 0] > 28) & (R[..., 2] - R[..., 0] > 28) & (R[..., 1] > 105); m = cv2.dilate(m.astype(np.uint8), np.ones((5, 5), np.uint8))
            Y2, X2 = min(H, Y1 + 2), min(Wd, X1 + 2); er[Y0:Y1, X0:X1] |= m; todo.append((mode, (x0, y0, x1, y1), t, k, CY, True))
        else:
            c = k['col']; m = ((R[..., 1] - R[..., 0] > 40) & (R[..., 2] - R[..., 0] > 40)) if c == CY else ((R[..., 0] - R[..., 1] > 45) & (R[..., 0] - R[..., 2] > 45))
            m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_OPEN, np.ones((2, 2), np.uint8)); m = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11)))
            if 'keep' in k: q = k['keep']; prot[q[1]:q[3], q[0]:q[2]] = True
            er[Y0:Y1, X0:X1] |= m; todo.append((mode, (x0, y0, x1, y1), t, k, c, True))
    er[prot] = 0; u8 = np.clip(a, 0, 255).astype(np.uint8); rgb = cv2.inpaint(np.ascontiguousarray(u8), er, 3, cv2.INPAINT_TELEA).astype(np.float32)
    if any(q[0] != 'F' for q in items):                                        # give filled map areas back some grain
        g = np.random.default_rng(1).normal(0, 9, (H, Wd)); g = cv2.GaussianBlur(g, (0, 0), .7)[..., None] * 1.6; e2 = np.zeros((H, Wd), np.float32)
        for mode, b, *_ in items:
            if mode != 'F': e2[max(0, b[1]):b[3], max(0, b[0]):b[2]] = 1
        rgb += g * (er * e2)[..., None]
    P = 120
    for mode, (x0, y0, x1, y1), t, k, col, light in todo:
        if not t: continue
        ls = t.split('\n'); size = k.get('size', 13.5); mw = k.get('maxw', max((x1 - x0) * 1.12, max(tw(l, size) for l in ls) * .9 if mode != 'F' else 0)); lead = k.get('lead', size); al = k.get('al', 'C'); cy = k.get('cy', (y0 + y1) / 2)
        if mode == 'X':
            c, hx, hy = word(t, 27); h, w = c.shape[:2]; X0 = int(k.get('cx', (x0 + x1) / 2) - w / 2); X0 = max(4, min(Wd - w - 4, X0)); Y0 = int(cy - h / 2); A = c[..., 3:] / 255; ink = c[..., :1] / 255; q = rgb[Y0:Y0 + h, X0:X0 + w]
            v = np.linspace(1.08, .84, h)[:, None, None]; new = ink * np.array(col, np.float32) * v + (1 - ink) * 8; q[:] = q * (1 - A) + new * A; continue
        def M(sz):
            sc = min(1, mw / max(tw(l, sz) for l in ls)); return sz, sc
        while mw / max(tw(l, size) for l in ls) < .82: size -= .25
        wmax = max(tw(l, size) for l in ls) * min(1, mw / max(tw(l, size) for l in ls)); base = cy + size * .32 - lead * (len(ls) - 1) / 2 + P
        kw = dict(cx=(k.get('cx', (x0 + x1) / 2)) + P) if al == 'C' else dict(x=(k.get('x', x0) if al == 'L' else k.get('x', x1) - wmax) + P)
        m = mask((H + 2 * P, Wd + 2 * P), ls, size, base=base, maxw=mw, lead=lead, cond=.5, **kw)
        if mode == 'C': s = np.maximum(glow(m, 1, .8), glow(m, 2, 1.4, .9) * .9) * .9
        elif light: s = np.clip(cv2.GaussianBlur(np.roll(m, (1, 1), (0, 1)), (3, 3), 0) * .75, 0, 1)
        else: s = m * 0
        if k.get('glow'):
            g = np.clip(cv2.GaussianBlur(glow(m, 3, 2), (0, 0), 2.5) * .9, 0, 1)[P:-P, P:-P, None]; rgb = rgb * (1 - g * .5) + np.array((190, 60, 35)) * g * .5
        m, s = m[P:-P, P:-P, None], s[P:-P, P:-P, None]; rgb = rgb * (1 - s) + np.array((14, 16, 18) if light else (0, 0, 0)) * s; rgb = rgb * (1 - m) + np.array(col, np.float32) * m
    rgb = np.where(prot[..., None], a, rgb); out = im.copy(); out[..., :3] = np.clip(rgb, 0, 255).round().astype(np.uint8); return out
if __name__ == '__main__':
    f = open('/mnt/user-data/uploads/San12WPK/resfiles_23_pk.bin', 'rb').read(); L = []; os.makedirs('out/tut', exist_ok=True)
    for n, items in T.items():
        o, s = struct.unpack_from('<II', f, 16 + 8 * n); raw = f[o:o + s]; a = np.frombuffer(raw, np.uint8).reshape(400, 532, 4)[..., [2, 1, 0, 3]].copy(); r = relabel(a, items, n in (79, 90, 100, 117, 119)); Image.fromarray(r[..., :3]).save(f'work/tut/eb{n}.png')
        b = r[..., [2, 1, 0, 3]].tobytes(); assert len(b) == len(raw); open(f'out/tut/tutb{n}.raw', 'wb').write(b); L.append(f'{len(raw)} {hashlib.sha256(raw).hexdigest()} tutb{n}.raw -- battle tutorial picture {n}')
    open('out/tut/manifest_partb.txt', 'w').write('\n'.join(L) + '\n'); print(len(L), len({l.split()[1] for l in L}))
