"""Command buttons at the bottom of the strategy map, redone: one clean face per state for all buttons that look alike, one
letter size, width, base line and pressed shift for all labels.  Works on the translated atlases:
 out/cityview.lzp   sprites 68-87 (Diplomacy ... Rewards), 125-128 (Main / Back), hexagons (Gambit, Proceed)
 out/panel_pk46.lzp sprites 16-31, 36-39 (Officers ... Gambit), 40-45 (tabs Basic / Military / Tech), the loose Tribes ... words
"""
import sys, struct, numpy as np, cv2
sys.path.insert(0, 'tools'); import lzp, g1t, citytags, textstyle
from PIL import Image, ImageFont, ImageDraw, ImageFilter
U = '/mnt/user-data/uploads/San12WPK/'; FN = '/home/claude/fonts/eb-garamond-600.ttf'
lum = lambda c: c[..., :3].astype(np.float32) @ np.array([.299, .587, .114], np.float32)
def dec(p, ent=None):
    d = open(p, 'rb').read()
    if ent is not None: a, s = struct.unpack_from('<II', d, 0x10 + 8 * ent); d = d[a:a + s]
    return bytearray(lzp.decompress(d))
def tex(o, i=0): a, s = lzp.link_entries(o)[0]; return np.array(g1t.read_rgba(bytes(o[a:a + s]), i))
def quad(vals, w0, order=4):
    """smooth surface through vals (h,w,4) where w0 > 0, robust"""
    h, w = vals.shape[:2]; yy, xx = np.mgrid[0:h, 0:w].astype(np.float32); u = xx / (w - 1) * 2 - 1; v = yy / (h - 1) * 2 - 1
    B = np.stack([u ** i * v ** j for i in range(order + 1) for j in range(order + 1) if i + j <= order], -1).reshape(h * w, -1); wg = w0.reshape(-1).astype(np.float32)
    k = np.ones(h * w, np.float32)
    for _ in range(12):
        W = np.sqrt(wg * k); fit = np.stack([B @ np.linalg.lstsq(B * W[:, None], vals[..., c].reshape(-1) * W, rcond=None)[0] for c in range(4)], -1)
        r = np.abs(lum(vals.reshape(-1, 4)) - lum(fit)); k = 1 / (1 + (r / 3) ** 2)
    return fit.reshape(h, w, 4)
def lettering(cells, box, grow, thr=22):
    """where the lettering (with its rim) is, per cell; box = the part of the face that can hold any"""
    x0, y0, x1, y1 = box; out = []
    for c in cells:
        L = lum(c)[y0:y1, x0:x1]; bg = cv2.medianBlur(np.pad(L, 12, mode='edge').clip(0, 255).astype(np.uint8), 23)[12:-12, 12:-12].astype(np.float32)
        m = np.zeros(c.shape[:2], np.uint8); m[y0:y1, x0:x1] = np.abs(L - bg) > thr
        out.append(cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * grow + 1,) * 2)).astype(bool))
    return np.stack(out)
def face(cells, box, grow=3, thr=22, order=4):
    """the common face of buttons that differ only in their lettering"""
    C = np.stack(cells).astype(np.float32); M = lettering(cells, box, grow, thr); n = (~M).sum(0); x0, y0, x1, y1 = box
    mean = (C * (~M)[..., None]).sum(0) / np.maximum(n, 1)[..., None]; out = np.where((n > 0)[..., None], mean, np.median(C, 0))
    fit = quad(out[y0:y1, x0:x1], np.minimum(n, 3)[y0:y1, x0:x1], order)
    m = np.zeros(out.shape[:2], np.float32); m[y0 + 3:y1 - 3, x0 + 3:x1 - 3] = 1; m = cv2.GaussianBlur(m, (0, 0), 1.5)[..., None]
    ff = out.copy(); ff[y0:y1, x0:x1] = fit; return np.clip(ff * m + out * (1 - m), 0, 255)
K = 8
def text(shape, t, cx, base, size, sx=1.0, bold=3):
    h, w = shape; f = ImageFont.truetype(FN, int(round(size * K))); im = Image.new('L', (int(w * K / sx), h * K))
    ImageDraw.Draw(im).text((im.width * cx / w, base * K), t, font=f, fill=255, anchor='ms')
    if bold > 1: im = im.filter(ImageFilter.MaxFilter(bold))
    return np.asarray(im.resize((w, h), Image.LANCZOS), np.float32) / 255
def put(c, L, col, k=1.0):
    c = c.copy(); c[..., :3] += (np.array(col, np.float32) - c[..., :3]) * np.clip(L * k, 0, 1)[..., None]; return c
def rim(L, s=.55): return cv2.GaussianBlur(cv2.dilate(L, np.ones((3, 3), np.uint8)), (0, 0), s)
def label(c, t, cx, base, size, sx, st):
    col, rc, rk = st; L = text(c.shape[:2], t, cx, base, size, sx); return put(put(c, rim(L), rc, rk), L, col, 1.08)
#        lettering, rim colour, rim strength  (idle, pointed at, pressed, not available)
STY = [((66, 36, 40), (255, 255, 250), .40), ((104, 60, 62), (255, 255, 250), .45), ((62, 48, 50), (235, 255, 205), .45), ((66, 66, 66), (160, 160, 160), .30)]
SIZE, SX = 14, .885
def fill(c, m, ok, shifts=(), sig=4):
    """replace the pixels in m: smooth part from the clean pixels around (ok), grain from clean spots a shift away"""
    c = c.astype(np.float32); m = m.astype(bool); ok = (ok & ~m).astype(np.float32); g = lambda q: cv2.GaussianBlur(q, (0, 0), sig)
    low = g(c * ok[..., None]) / np.maximum(g(ok), 1e-4)[..., None]; det = c - low; D = np.zeros_like(c); W = np.zeros(m.shape, np.float32)
    for dx, dy in shifts:                                  # nearest clean spot counts, soft change from one spot to the next
        k = cv2.GaussianBlur(np.roll(cv2.erode(ok, np.ones((3, 3))), (-dy, -dx), (0, 1)), (0, 0), .8); k = k * (np.roll(ok, (-dy, -dx), (0, 1)) > 0); w = k * np.maximum(1 - W, 0)
        D += np.roll(det, (-dy, -dx), (0, 1)) * w[..., None]; W += w
    f = np.maximum(cv2.GaussianBlur(m.astype(np.float32), (0, 0), .8), m)[..., None]
    return np.clip((low + D) * f + c * (1 - f), 0, 255)
def grow(m, r): return cv2.dilate(m.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1,) * 2)).astype(bool)
def poly(shape, pts): m = np.zeros(shape, np.uint8); cv2.fillPoly(m, [np.array(pts, np.int32)], 1); return m.astype(bool)
def cell(a, e): x, y, w, h = e[:4]; return a[y:y + h, x:x + w]
def write(a, e, c): x, y, w, h = e[:4]; a[y:y + h, x:x + w] = np.clip(c, 0, 255).round().astype(np.uint8)
def hexes(A0, E, ids, ox, oy):
    # inner face of the hexagon (ox, oy = its left top corner in the sprite), without the two curls
    C=[cell(A0,E[i]).astype(np.float32) for i in ids]; sh=C[0].shape[:2]; pts=[(ox+x,oy+y) for x,y in ((11,40),(29,10),(65,10),(82,40),(64,71),(28,71))]
    inn=poly(sh,pts); inn[oy:oy+21,ox:ox+38]=0; inn[oy+61:oy+80,ox+52:ox+80]=0
    big=poly(sh,pts); t=np.zeros(sh,bool); t[oy+22:oy+60,ox+10:ox+84]=1
    c=C[1]; m=(c[...,:3].min(2)>115)&t; m[:, :]=cv2.morphologyEx(m.astype(np.uint8),cv2.MORPH_CLOSE,np.ones((2,2)))
    out=[]
    for s in range(4):
        q=np.roll(m,(1,1),(0,1)) if s==2 else m
        out.append(fill(C[s],grow(q,3)&big,inn,[(0,-22),(0,22),(6,-26),(-6,26),(0,-30),(0,30),(-12,-20),(12,20)]))
    return out
def group(a0, a, E, ids, words, box, cx, base):
    """ids: first sprite of each button, four states each"""
    for s in range(4):
        d = (1, 1) if s == 2 else (0, 0); b = (box[0] + d[0], box[1] + d[1], box[2] + d[0], box[3] + d[1])
        F = face([cell(a0, E[i + s]) for i in ids], b)
        for i, t in zip(ids, words): write(a, E[i + s], label(F, t, cx + d[0], base + d[1], SIZE, SX, STY[s]))

LIGHT = [((244, 238, 214), (28, 20, 8), .85), ((255, 255, 255), (22, 16, 4), .9), ((44, 46, 40), (255, 255, 225), .5), ((132, 132, 132), (20, 20, 20), .7)]
BAR = [((222, 193, 104), (12, 10, 6), .8), ((255, 255, 255), (14, 18, 8), .85), ((66, 74, 48), (225, 255, 170), .5), ((112, 112, 112), (10, 10, 10), .7)]
def bars(a0, a, E, ids, t, idle=None):
    """long bars; ids: idle, pointed at, pressed, not available.  The shape of the lettering is taken from the last one"""
    C = [cell(a0, E[i]).astype(np.float32) for i in ids]; sh = C[0].shape[:2]; inn = np.zeros(sh, bool); inn[14:42, 24:172] = 1
    d = C[3]; m = np.zeros(sh, bool); m[17:39, 40:165] = lum(d)[17:39, 40:165] > 62; ys, xs = np.nonzero(m); cx = (xs.min() + xs.max() + 1) / 2
    for s, i in enumerate(ids):
        q = np.roll(m, (1, 1), (0, 1)) if s == 2 else m; k = int(s == 2); f = fill(C[s], grow(q, 3) & inn, inn, (), 5) if s != 2 else level(C[s], xs.min() - 6, xs.max() + 8, 16, 41)
        write(a, E[i], label(f, t, cx + k, 33 + k, 16, .93, (idle if idle and s == 0 else BAR[s])))
def level(c, x0, x1, y0, y1):
    """face without grain: every row runs smoothly from left to right of the lettering"""
    c = c.copy(); l = cv2.GaussianBlur(c[y0:y1, x0 - 4:x0].mean(1)[:, None], (1, 3), 0, sigmaY=.8)[:, 0]; r = cv2.GaussianBlur(c[y0:y1, x1:x1 + 4].mean(1)[:, None], (1, 3), 0, sigmaY=.8)[:, 0]
    t = (np.arange(x1 - x0) / (x1 - x0 - 1))[None, :, None]; c[y0:y1, x0:x1] = l[:, None] * (1 - t) + r[:, None] * t; return c
#        lettering, thin rim (colour, strength), glow (colour, strength)
WORD = [((236, 228, 224), (60, 44, 40), .75, (90, 66, 60), .55), ((255, 255, 246), (120, 96, 30), .7, (255, 240, 150), .75), ((255, 244, 150), (110, 88, 10), .75, (222, 196, 60), .75), ((84, 82, 82), (40, 38, 38), .5, (30, 28, 28), .35)]
WSIZE, WSX = 14.5, .85
def words(a, E, first, t):
    """loose words with a glow, four states; the glow follows the letters and is gone before the sprite ends"""
    for s in range(4):
        x, y, w, h = E[first + s][:4]; col, rc, rk, gc, gk = WORD[s]; L = text((h, w), t, w / 2, h / 2 + 5, WSIZE, WSX)
        k = lambda n: np.clip(np.minimum(np.arange(n), np.arange(n)[::-1]) / 4, 0, 1); edge = k(h)[:, None] * k(w)[None]
        G = np.clip(cv2.GaussianBlur(cv2.dilate(L, np.ones((3, 3))), (0, 0), 2.2) * 1.5, 0, 1) * gk * edge; R_ = np.clip(rim(L) * rk, 0, 1); L = np.clip(L * 1.08, 0, 1)
        P = np.zeros((h, w, 3), np.float32); A = np.zeros((h, w), np.float32)
        for m, c in ((G, gc), (R_, rc), (L, col)): P = np.array(c, np.float32) * m[..., None] + P * (1 - m)[..., None]; A = m + A * (1 - m)
        write(a, E[first + s], np.dstack([P / np.maximum(A, 1e-4)[..., None], A * 255]))
def single(c, i):
    c = c.astype(np.float32); b = np.zeros(c.shape[:2], bool); b[12:37, 11:58] = 1; v = lum(c)
    m = b & (c[..., 1] > {125: 125, 126: 175}[i] if i in (125, 126) else v < {127: 118, 128: 68}[i]); m = grow(m, 4 if i == 127 else 3); k = int(i == 127); x0, y0, x1, y1 = 8 + k, 9 + k, 60 + k, 40 + k      # smooth face under the lettering
    f = c.copy(); f[y0:y1, x0:x1, :3] = quad(c[y0:y1, x0:x1], ~m[y0:y1, x0:x1])[..., :3]
    e = cv2.GaussianBlur(cv2.erode(cv2.GaussianBlur(grow(m, 3).astype(np.float32), (0, 0), 3), np.ones((1, 1))), (0, 0), 1); z = np.zeros(m.shape, np.float32); z[y0 + 2:y1 - 2, x0 + 2:x1 - 2] = 1
    w = np.maximum(m, np.clip(e * 1.6, 0, 1) * cv2.GaussianBlur(z, (0, 0), 1))[..., None]; return f * w + c * (1 - w)
def bright(cells, box, thr, g=3):
    """like face(), for light lettering on a dark ground"""
    C = np.stack(cells).astype(np.float32); x0, y0, x1, y1 = box; M = np.zeros(C.shape[:3], bool); M[:, y0:y1, x0:x1] = lum(C)[:, y0:y1, x0:x1] > thr; M[:, :16, :17] = 0; M = np.stack([grow(m, g) for m in M]); n = (~M).sum(0)
    out = (C * (~M)[..., None]).sum(0) / np.maximum(n, 1)[..., None]; inn = np.zeros(n.shape, bool); inn[y0:y1, x0:x1] = 1
    return fill(out, n == 0, inn & (n > 0), (), 4) if (n == 0).any() else out
def main():
    o0 = dec(U + 'Data/UI/40_strategy/CityView.LZP'); o = dec('/mnt/user-data/outputs/t78/cityview.lzp'); E = citytags.entries(o0); a0, a = tex(o0), tex(o)
    group(a0, a, E, (68, 72, 76, 80, 84), ('Diplomacy', 'District', 'Military', 'Personnel', 'Rewards'), (14, 17, 67, 49), 40, 38)
    for i, t, st in ((125, 'Main', ((246, 228, 228), (70, 8, 24), .55)), (126, 'Main', ((255, 255, 255), (120, 20, 48), .55)), (127, 'Main', ((60, 34, 34), (255, 205, 200), .5)), (128, 'Back', ((44, 44, 44), (135, 135, 135), .4))):
        k = int(i == 127); write(a, E[i], label(single(cell(a0, E[i]), i), t, 34 + k, 29 + k, SIZE, SX, st))
    for ids, ox, oy, t in ((range(110, 114), 21, 21, 'Gambit'), (range(114, 118), 1, 7, 'Proceed')):
        for s, (i, f) in enumerate(zip(ids, hexes(a0, E, ids, ox, oy))): k = int(s == 2); write(a, E[i], label(f, t, ox + 46.5 + k, oy + 46 + k, 18, .93, LIGHT[s]))
    bars(a0, a, E, (89, 90, 91, 92), 'Proposals'); bars(a0, a, E, (93, 94, 95, 96), 'Develop Gambit'); bars(a0, a, E, (97, 98, 99, 100), 'In Progress', ((250, 140, 140), (16, 6, 6), .8))
    for n, t in enumerate('Create,Punish,Sortie,Summon,Transport,Organize,Reward,Policy,Move,Title,Produce,Research,Employ,Raise Pay,Assign,Build,Expand'.split(',')): words(a, E, 4 * n, t)
    p0 = dec(U + 'resfiles_24_pk.bin', 46); p = dec('out/panel_pk46.lzp') if not BASE46 else dec(BASE46); F = citytags.entries(p0); b0, b = tex(p0), tex(p)
    group(b0, b, F, (16, 20, 24, 28, 36), ('Officers', 'Tech', 'Tribes', 'Battlefield', 'Gambit'), (4, 4, 59, 36), 31, 25)
    for s, st in enumerate((((190, 176, 160), (20, 12, 10), .7), ((255, 246, 232), (40, 10, 0), .8))):
        f = bright([cell(b0, F[i + s]) for i in (40, 42, 44)], (9, 9, 56, 33), (70, 100)[s])
        for i, t in zip((40, 42, 44), ('Basic', 'Military', 'Tech')): write(b, F[i + s], label(f, t, 32, 25, SIZE, SX, st))
    bars(b0, b, F, (46, 47, 48, 49), 'Proposals')
    for n, t in enumerate(('Cancel', 'Tribes', 'Forces', 'Subjugate')): words(b, F, 4 * n, t)
    return (o, a0, a, E), (p, b0, b, F)
PLATE = ['Market', 'Farm', 'Barracks', 'Workshop', 'Plot Office', 'Gambit Hall', 'Academy', 'Recruiting', 'Recruiting', 'Patrol Office', 'Empty Lot']
def plates(o, E, a):
    """names over the buildings of a city: 11 rows of 18, 84 wide instead of 48 (box widened in build_exe.py); the two sheets
    (idle / pointed at) were identical, so both sprites use the same one now"""
    t = tex(o, 2); t[0:200, 0:96] = 0
    for k, n in enumerate(PLATE):
        L = text((18, 84), n, 42, 13, 15.5, .89, 3); O = np.clip(rim(L, .5) * .95, 0, 1); L = np.clip(L * 1.08, 0, 1); A = np.maximum(L, O + L * (1 - O)); R_ = (np.array((236, 222, 206), np.float32) * L[..., None] + np.array((22, 18, 14), np.float32) * (O * (1 - L))[..., None]) / np.maximum(L + O * (1 - L), 1e-4)[..., None]
        t[k * 18:k * 18 + 18, 0:84] = np.dstack([R_, (L + O * (1 - L)) * 255]).clip(0, 255).round().astype(np.uint8)
    for i in (196, 197): assert E[i][:5] in ([0, 0, 48, 200, 2], [48, 0, 48, 200, 2]); citytags.set_entry(o, i, [0, 0, 84, 200, 2, 0])
    # the backdrops (190-193, 72 x 28) are copied 1:1 by the game: real 100 wide ones, on the old ones' ground and two unused spots
    old = [cell(t, E[i]).copy() for i in range(190, 194)]; now = citytags.entries(o)
    for i in range(190, 194): assert E[i][2:5] == [72, 28, 2]; write(t, E[i], np.zeros((28, 72, 4)))
    for i, c, (x, y, k) in zip(range(190, 194), old, ((0, 452, 2), (144, 456, 2), (330, 482, 2), (146, 993, 0))):
        for j, e in enumerate(now): assert 190 <= j < 194 or e[4] != k or x + 100 <= e[0] or e[0] + e[2] <= x or y + 28 <= e[1] or e[1] + e[3] <= y, (i, j, e)
        q = c.astype(np.float32); q[..., :3] *= q[..., 3:] / 255; q = cv2.resize(q, (100, 28), interpolation=cv2.INTER_LINEAR); q[..., :3] /= np.maximum(q[..., 3:], 1) / 255
        (a if k == 0 else t)[y:y + 28, x:x + 100] = q.clip(0, 255).round().astype(np.uint8); citytags.set_entry(o, i, [x, y, 100, 28, k, 0])
    s, n = lzp.link_entries(o)[0]; o[s:s + n] = g1t.write_rgba(bytes(o[s:s + n]), t, 2)
def save(o, a, dst):
    s, n = lzp.link_entries(o)[0]; o[s:s + n] = g1t.write_rgba(bytes(o[s:s + n]), a, 0); c = lzp.compress(bytes(o)); assert lzp.decompress(c) == bytes(o); open(dst, 'wb').write(c)
import glob, os
BASE46 = max((q for q in glob.glob('/mnt/user-data/outputs/t*/panel_pk46.lzp') + glob.glob('/mnt/user-data/outputs/d*/panel_pk46.lzp') if '/t92' not in q), key=os.path.getmtime, default=None)
if __name__ == '__main__':
    (o, _, a, _E), (p, _, b, _) = main(); plates(o, _E, a); save(o, a, 'out/cityview.lzp'); save(p, b, 'out/panel_pk46.lzp')
