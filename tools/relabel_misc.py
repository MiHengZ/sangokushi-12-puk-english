"""Remaining pictures: title screen prompt (20_shoki atlas sprite 61), duel rules window (resfiles_23_pk 78), gambit result captions / letters (resfiles_24_pk 56), names shown when a gambit starts (24_pk 57), facility cards (24_pk 50)."""
import sys, hashlib; sys.path.insert(0, 'tools'); sys.path.insert(0, 'work/scratch')
import numpy as np, cv2
from battle_common import *
from anm import ent
L = []
def note(raw, n, t): L.append(f'{len(raw)} {hashlib.sha256(raw).hexdigest()} {n} -- {t}')
def blank(h, w): return np.zeros((h, w, 4), np.float32)
def put(dst, src, x, y): h, w = src.shape[:2]; dst[y:y + h, x:x + w] = src
# --- title prompt: silver letters lit from the top left with a dark red lower-right side
def prompt(src='out/menu_base.lzp', out='out/menu_base.lzp'):
    A = Atlas(src); x, y, w, h = A.E[61][:4]; c = blank(h, w); m = mask((h, w), 'Click the mouse button', 33, cx=w / 2 - 1, base=25, maxw=w - 10)
    sh = lambda m, d: cv2.warpAffine(m, np.float32([[1, 0, d], [0, 1, d]]), (w, h))
    red = np.maximum.reduce([sh(m, d) for d in (.7, 1.4, 2.1)]); over(c, red, (72, 28, 22)); e = np.clip(m - .55 * sh(m, 1.1), 0, 1); over(c, m, (176, 172, 170)); over(c, e, (246, 246, 246)); A.a[y:y + h, x:x + w] = c; A.save(out)
# --- calligraphic captions: vertical gradient, lighter rim and coloured glow taken from the Japanese lettering of the same sprite
def styled(old, t, size, cx, base, maxw, k=1):
    h, w = old.shape[:2]; al = old[..., 3]; rgb = old[..., :3]; core = al > 250; ys = np.where(core.any(1))[0]; y0, y1 = ys[0], ys[-1]; g = []
    for y in range(y0, y1 + 1): g.append(np.median(rgb[y][core[y]], 0) if core[y].any() else g[-1])
    g = cv2.GaussianBlur(np.array(g, np.float32)[:, None], (1, 0), sigmaX=.1, sigmaY=5)[:, 0]; rim = np.percentile(rgb[core], 92, 0); gl = np.median(rgb[(al > 40) & (al < 130)], 0)
    c = blank(h, w); m = mask((h, w), t, size, cx=cx, base=base, maxw=maxw, cond=.8); top, bot = base - size * .72, base + size * .22
    G = np.stack([np.interp(np.arange(h), np.linspace(top, bot, len(g)), g[:, i]) for i in range(3)], -1)[:, None] * np.ones((1, w, 1), np.float32)
    o = glow(m, 5, 5, 1.0); over(c, o, gl, .75); over(c, glow(m, 2, 1.1, 1.2), gl * .75, .95); inn = np.clip(cv2.erode(cv2.GaussianBlur(m, (0, 0), .5), np.ones((3, 3), np.uint8)) * 1.15, 0, 1); over(c, m, rim); over(c, inn, G); return c
def captions():
    raw = ent(24, 56); open('/tmp/a56.lzp', 'wb').write(raw); A = Atlas('/tmp/a56.lzp')
    red = lambda c: c[..., :3][c[..., 3] > 250].mean(0)
    for i, t in ((12, 'Defense Plan Failed'), (13, 'Defense Plan Succeeded'), (14, 'Gambit Failed'), (15, 'Gambit Succeeded')):
        o = A.get(i); A.put(i, styled(o, t, 66, o.shape[1] / 2, 80, 600))
    u = np.clip(np.minimum(np.arange(100), 99 - np.arange(100)) / 9, 0, 1); win = np.ones((120, 100, 4), np.float32); win[..., 3] = u[None]
    for i, t in ((8, 'Defense'), (9, 'Plan'), (10, 'in'), (11, 'Effect')): o = A.get(i); A.put(i, styled(o, t, 32, 50, 71, 82) * win)
    A.save('out/gresult56.lzp'); note(raw, 'gresult56.lzp', 'gambit / defense plan result captions')
NAMES = ['Seek Talent Plan', 'Sow Discord', 'Plunder Plan', 'Rally Plan', 'Shrink Earth Plan', 'Seize Food Plan', 'Cut Roads Plan', 'Mediation Plan', 'Seal Plan', 'Seek Wealth Plan', 'Poison Spring Plan', 'Master Craftsman Plan', 'Rabble Plan', 'Forget Tactic Plan', 'City Lock Plan']
def names():
    raw = ent(24, 57); open('/tmp/a57.lzp', 'wb').write(raw); A = Atlas('/tmp/a57.lzp'); o = A.get(5); n = o.copy()
    for k, t in enumerate(NAMES): n[120 * k:120 * k + 120] = styled(o[120 * k:120 * k + 120], t, 68, 312, 80, 600)
    A.put(5, n); A.save('out/gname57.lzp'); note(raw, 'gname57.lzp', 'names shown when a gambit starts')
def erase(c, box, bright, thr=12, d=2):
    x0, y0, x1, y1 = box; r = c[y0:y1, x0:x1]; l = lum(r); bg = cv2.medianBlur(np.clip(l, 0, 255).astype(np.uint8), 31).astype(np.float32); m = (l > bg + thr) if bright else (l < bg - thr)
    M = np.zeros(c.shape[:2], np.uint8); M[y0:y1, x0:x1] = m; M = cv2.dilate(M, np.ones((2 * d + 1,) * 2, np.uint8)); c[..., :3] = cv2.inpaint(np.clip(c[..., :3], 0, 255).astype(np.uint8), M, 4, cv2.INPAINT_TELEA); return c
def cards():
    raw = ent(24, 50); open('/tmp/a50.lzp', 'wb').write(raw); A = Atlas('/tmp/a50.lzp')
    T = [('Barracks', 'Soldiers with\nhigh LDR gather'), ('Patrol Office', 'Officials with\nhigh WAR gather'), ('Plot Office', 'Officials with\nhigh INT gather'), ('Market', 'Officials with\nhigh POL gather'), ('Workshop', 'People of all\nkinds gather')]
    C = [A.get(i) for i in range(5)]; hd = np.median(np.stack(C), 0)[8:40]     # header bar
    for i, (t, b) in enumerate(T):
        c = C[i].copy(); r = c[12:36, 40:112, :3]; cl = np.median(c[10:36, 14:30, :3], 1, keepdims=True); cr = np.median(c[10:36, 118:134, :3], 1, keepdims=True); col = np.percentile(r[lum(r) >= np.percentile(lum(r), 92)], 50, 0)
        u = np.linspace(0, 1, 104)[None, :, None]; c[10:36, 22:126, :3] = cl * (1 - u) + cr * u
        text(c, t, 19, col, ok=.35, cx=74, base=30.5, maxw=126)
        z = c[110:152, 16:132]; q = c[112:150, 12:16, :3].mean(1, keepdims=True), c[112:150, 132:136, :3].mean(1, keepdims=True); dk = np.percentile(z[lum(z) <= np.percentile(lum(z), 6)][..., :3], 50, 0)
        lit = np.percentile(z[..., :3].reshape(-1, 3), 75, 0); l = lum(c); M = np.zeros(l.shape, np.uint8); M[111:151, 14:134] = l[111:151, 14:134] < 165; M = cv2.dilate(M, np.ones((5, 5), np.uint8)); M[:111] = 0
        c[..., :3] = cv2.inpaint(np.clip(c[..., :3], 0, 255).astype(np.uint8), M, 5, cv2.INPAINT_TELEA); s = cv2.GaussianBlur(c[..., :3], (0, 0), 4); K = cv2.GaussianBlur(M.astype(np.float32), (0, 0), 1.5)[..., None]; c[..., :3] = c[..., :3] * (1 - K) + s * K
        text(c, b, 17, dk, out=lit, ok=.4, cx=74, base=124.5, lead=17.5, maxw=134); A.put(i, c)
    A.save('out/fcards50.lzp'); note(raw, 'fcards50.lzp', 'facility cards (who gathers where)')
def rules():
    raw = ent(23, 78); o = np.frombuffer(raw, np.uint8).reshape(572, 780, 4)[..., [2, 1, 0, 3]].astype(np.float32); c = o.copy()
    HC = np.median(o[84:98, 40:115, :3][lum(o[84:98, 40:115]) > 150], 0); BC = np.median(o[106:122, 78:285, :3][lum(o[106:122, 78:285]) > 190], 0); TC = np.median(o[26:50, 305:475, :3][lum(o[26:50, 305:475]) > 150], 0)
    ar = o[160:209, 105:132].copy()
    erase(c, (300, 22, 480, 54), True); u = np.linspace(0, 1, 640)[None, :, None]; F0 = lambda q: cv2.GaussianBlur(q, (1, 0), sigmaX=.1, sigmaY=1.2)
    for y0, y1 in ((102, 135), (160, 213), (238, 295), (320, 377), (402, 435), (460, 516)):      # body lines: the panel is smooth, so rebuild each row from its two ends
        a_, b_ = F0(np.median(o[y0:y1, 58:70, :3], 1, keepdims=True).astype(np.float32)), F0(np.median(o[y0:y1, 712:730, :3], 1, keepdims=True).astype(np.float32)); c[y0:y1, 71:711, :3] = a_.reshape(-1, 1, 3) * (1 - u) + b_.reshape(-1, 1, 3) * u
    for y in (90, 148, 226, 308, 390, 448): pass
    ys = [y - 14 + int(np.argmax(np.diff(lum(o[y - 14:y - 2, 200:240]).mean(1)))) + 1 for y in (90, 148, 226, 308, 390, 448)]; bars = o[ys[4]:ys[4] + 24, 34:210, :3].copy(); bars[:, 6:72] = bars[:, 73:79].mean(1, keepdims=True)      # one clean header bar (from the shortest heading)
    for y in ys: c[y:y + 24, 34:210, :3] = bars
    text(c, 'Duel Rules', 27, TC, cx=390, base=47, ok=.5)
    for y, t in ((90, 'Start'), (148, 'Tech Card Clash'), (226, 'New Cards'), (308, 'Special Cards'), (390, 'Sets'), (448, 'Result')): text(c, '<' + t + '>', 21, HC, x=43, base=y + 6.5, ok=.5)
    B = lambda y, t, x=79: text(c, t, 20.5, BC, x=x, base=y + 6.5, ok=.5)
    B(114, 'You are dealt 5 Tech Cards.'); x = 79
    d = np.clip(ar[..., :3] - np.median(ar[..., :3].reshape(-1, 3), 0), 0, 255)
    for k, t in enumerate(('Heaven', 'Earth', 'Man', 'Heaven ...')):
        B(184, t, x); x += tw(t, 20.5) + 10
        if k < 3: xi = int(round(x)); c[160:209, xi:xi + 27, :3] = np.clip(c[160:209, xi:xi + 27, :3] + d, 0, 255); x = xi + 27 + 8
    x += 28; B(184, '(', x); x += 14
    m = np.zeros((572 * 4, 780 * 4), np.uint8); cv2.circle(m, (int(x * 4), 184 * 4 + 2), 27, 255, 6, cv2.LINE_AA); X2 = x + 86
    for s in (-1, 1): cv2.line(m, (int((X2 - 6) * 4), 184 * 4 + 2 - 24 * s), (int((X2 + 6) * 4), 184 * 4 + 2 + 24 * s), 255, 6, cv2.LINE_AA)
    over(c, cv2.resize(m, (780, 572), interpolation=cv2.INTER_AREA).astype(np.float32) / 255, BC); B(184, ': win', x + 13); B(184, ': loss)', X2 + 12)
    B(250, 'You draw new cards when you lose a round or complete a Set.'); B(274, 'You draw none when you win or tie.')
    B(332, '"Deathblow" doubles the power of your Tech Cards.'); B(356, '"Deflect" damages the enemy when your card loses the clash.')
    B(414, 'Complete Heaven, Earth and Man to double your power next round.')
    B(472, 'If your Morale Gauge is shorter than the enemy\'s when the duel ends,'); B(496, 'your unit loses troops in proportion to the morale lost.')
    c[..., 3] = o[..., 3]; b = np.clip(c, 0, 255).round().astype(np.uint8)[..., [2, 1, 0, 3]].tobytes(); assert len(b) == len(raw); open('out/duelrules.raw', 'wb').write(b); note(raw, 'duelrules.raw', 'duel rules window')
# --- diplomacy atlas (resfiles_24_pk 53): captions over the portraits, region maps, item tag. Input: tools/relabel_dialog.py's out/pk53.lzp ('Unavailable' tag)
def diplomacy(src='work/scratch/pk53_81.lzp', out='out/pk53.lzp'):
    A = Atlas(src)
    for i, t, z in ((10, 'Envoy', 27), (11, 'Counterpart', 27), (16, 'Adviser', 31)):
        o = A.get(i); h, w = o.shape[:2]; col = (255, 226, 186) if i < 16 else (246, 236, 220); c = blank(h, w); sh = mask((h, w), t, z, cx=w / 2 + 1.2, base=h / 2 + z * .28 + 1.4, maxw=w - 8)
        over(c, glow(sh, 2, 1.4, 1.1), (60, 34, 20), .85); over(c, mask((h, w), t, z, cx=w / 2, base=h / 2 + z * .28, maxw=w - 8), col); A.put(i, c)
    for i, t in ((4, 'Hebei'), (5, 'Central\nPlains'), (6, 'Northwest'), (7, 'Wu-Yue'), (8, 'Jing-Chu'), (9, 'Ba-Shu')):
        c = A.get(i); r = c[4:52, 8:96]; dk = (62, 22, 18); c[:58, :110] = 0
        two = '\n' in t; text(c, t, 22 if two else 23.5, dk, out=(238, 234, 226), ok=.95, r=2, s=1.1, x=10, base=22 if two else 33, lead=22, maxw=104); A.put(i, c)
    f = A.get(27); f[1:-1, 12:-1, 3] = np.median(f[2:-2, 14:-3, 3]); f[1:-1, 1:-1, :3] = np.percentile(f[2:-2, 2:-2, :3].reshape(-1, 3), 12, 0); A.put(27, text(f, 'Item', 14.5, (238, 232, 216), cx=31, base=13.5, ok=.4, maxw=42)); A.save(out)
if __name__ == '__main__':
    import os, shutil
    if not os.path.exists('work/scratch/menu_base_80.lzp'): shutil.copy('out/menu_base.lzp', 'work/scratch/menu_base_80.lzp')
    if not os.path.exists('work/scratch/pk53_81.lzp'): shutil.copy('out/pk53.lzp', 'work/scratch/pk53_81.lzp')
    prompt('work/scratch/menu_base_80.lzp'); captions(); names(); cards(); rules(); diplomacy(); open('out/manifest_misc.txt', 'w').write('\n'.join(L) + '\n')
