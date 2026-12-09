"""Copy the look of the game's own lettering onto English text.
The original sprite is measured as a function of the distance from the glyph strokes (core colour, outline,
glow); the English text is rendered, its own distance field computed, and the same profile applied.
 transparent sprites : text_sprite(a, box, text, ...)
 buttons             : button_text(a, box, text, ...)  (text area replaced by a clean face, then lettered)"""
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
FONT = '/home/claude/fonts/eb-garamond-600.ttf'
S = 4      # supersampling
NB = 9     # distance bins

def lum(rgb): return rgb[..., :3].astype(np.float32) @ np.array([.299, .587, .114], np.float32)

def dist_out(core):
    return cv2.distanceTransform((~core).astype(np.uint8), cv2.DIST_L2, 5)

# ---------- measurement
def profile_transparent(reg):
    A = reg[..., 3].astype(np.float32); L = lum(reg)
    am = A.max()
    if am < 30: return None
    op = A > 0.78 * am
    lo, hi = np.percentile(L[op], 5), np.percentile(L[op], 95)
    core = op & (L > (lo + hi) / 2) if hi - lo > 40 else (A > 0.92 * am)
    d = np.rint(dist_out(core)).astype(int)
    pm = reg.astype(np.float32); pm[..., :3] *= A[..., None] / 255
    prof = np.zeros((NB, 4), np.float32)
    for b in range(NB):
        m = d == b
        if b > 0: m &= ~core
        if m.any(): prof[b] = pm[m].mean(0)
    return prof, core

def profile_on_base(reg, base, core):
    """opaque: colour per distance where it differs from the face"""
    d = np.rint(dist_out(core)).astype(int)
    prof = np.zeros((NB, 4), np.float32)
    for b in range(4):
        m = d == b
        if not m.any(): continue
        c = np.median(reg[m][:, :3].astype(np.float32), 0); bg = np.median(base[m][:, :3].astype(np.float32), 0)
        if b > 0 and np.abs(c - bg).sum() < 24: break
        prof[b, :3] = c; prof[b, 3] = 255
    prof[:, :3] *= prof[:, 3:4] / 255
    return prof

# ---------- rendering
def glyphs(text, cap, maxw, cond=0.82, bold=1):
    """hi-res coverage (float 0..1) of the text, cap height ~cap px, fitted to maxw (condense first, then shrink)"""
    size = cap * 1.45; sx = 1.0
    f = ImageFont.truetype(FONT, int(size * S)); l, t, r, b = f.getbbox(text, anchor='ls')
    w = (r - l) / S
    if w > maxw:
        sx = max(maxw / w, cond)
        if w * sx > maxw:
            size *= maxw / (w * sx); f = ImageFont.truetype(FONT, int(size * S)); l, t, r, b = f.getbbox(text, anchor='ls')
    capH = -f.getbbox('H', anchor='ls')[1]
    W = int(r - l + 16 * S); H = int(f.size * 2.2)
    im = Image.new('L', (W, H)); dr = ImageDraw.Draw(im)
    base = H // 2 + capH // 2
    dr.text((8 * S - l, base), text, font=f, fill=255, anchor='ls')
    if bold: im = im.filter(__import__('PIL.ImageFilter', fromlist=['x']).MaxFilter(2 * bold + 1))
    g = np.array(im).astype(np.float32) / 255
    if sx != 1.0:
        g = cv2.resize(g, (max(1, int(W * sx)), H), interpolation=cv2.INTER_AREA)
    return g

def layer(g, prof):
    """premultiplied RGBA layer at hi-res -> downsampled to 1x"""
    core = g > 0.5
    d = dist_out(core) / S
    far = d >= NB - 2
    d = np.clip(d, 0, NB - 1.001); i = d.astype(int); fr = (d - i)[..., None]
    L = prof[i] * (1 - fr) + prof[np.minimum(i + 1, NB - 1)] * fr
    L[core] = prof[0]; L[far] = 0
    h, w = g.shape; h1, w1 = h // S, w // S
    L = L[:h1 * S, :w1 * S].reshape(h1, S, w1, S, 4).mean((1, 3))
    return L   # premultiplied, 0..255

def composite(a, L, cx, cy):
    h, w = L.shape[:2]; X = int(round(cx - w / 2)); Y = int(round(cy - h / 2))
    x0, y0 = max(X, 0), max(Y, 0); x1, y1 = min(X + w, a.shape[1]), min(Y + h, a.shape[0])
    L = L[y0 - Y:y1 - Y, x0 - X:x1 - X]
    reg = a[y0:y1, x0:x1].astype(np.float32)
    sa = L[..., 3:4] / 255; da = reg[..., 3:4] / 255
    oa = sa + da * (1 - sa)
    rgb = (L[..., :3] + reg[..., :3] * da * (1 - sa)) / np.maximum(oa, 1e-6)
    out = a.copy(); out[y0:y1, x0:x1, :3] = np.clip(rgb, 0, 255); out[y0:y1, x0:x1, 3:4] = np.clip(oa * 255, 0, 255)
    return out

# ---------- transparent text sprites
def text_sprite(a, box, text, cap=None, maxw=None, pad=6, prof=None, bold=0, capk=0.6):
    x, y, w, h = box
    reg = a[y:y + h, x:x + w]
    if prof is None:
        r = profile_transparent(reg)
        if r is None: return a
        prof, core = r
    else:
        core = None
    if core is not None:
        ys, xs = np.nonzero(core); cy = y + (ys.min() + ys.max() + 1) / 2; cx = x + (xs.min() + xs.max() + 1) / 2
        jh = ys.max() - ys.min() + 1
    else:
        cx, cy, jh = x + w / 2, y + h / 2, h * 0.6
    b = a.copy(); b[y:y + h, x:x + w] = 0
    g = glyphs(text, cap or jh * capk, maxw or (w - 2), bold=bold)
    return composite(b, layer(g, prof), cx, cy)

# ---------- buttons (opaque face)
def text_mask(reg, margin):
    L = lum(reg)
    bg = cv2.medianBlur(np.clip(L, 0, 255).astype(np.uint8), 11).astype(np.float32)
    m = np.abs(L - bg) > 22
    mx = max(6, margin - 3)
    mm = np.zeros_like(m); mm[margin:-margin, mx:-mx] = m[margin:-margin, mx:-mx]
    mm = cv2.morphologyEx(mm.astype(np.uint8), cv2.MORPH_OPEN, np.ones((2, 2), np.uint8)).astype(bool)
    return mm

def blank_face(reg, mask, grow=3):
    ys, xs = np.nonzero(mask)
    x0, x1 = xs.min() - grow, xs.max() + grow; y0, y1 = ys.min() - grow, ys.max() + grow
    out = reg.copy().astype(np.float32)
    def col(x):   # median of 3 neighbouring columns, smoothed vertically (no streaks from stray pixels)
        c = np.median(reg[y0 - 2:y1 + 3, x - 1:x + 2].astype(np.float32), 1)
        c = cv2.GaussianBlur(c[:, None, :], (1, 0), sigmaX=0.1, sigmaY=1.2)[:, 0, :] if False else c
        k = np.array([1, 2, 3, 2, 1], np.float32); k /= k.sum()
        c = np.stack([np.convolve(c[:, j], k, mode='same') for j in range(c.shape[1])], 1)
        return c[2:-2]
    cl = col(x0 - 1); cr = col(x1 + 1)
    for x in range(x0, x1 + 1):
        t = (x - x0 + 1) / (x1 - x0 + 2)
        out[y0:y1 + 1, x] = cl * (1 - t) + cr * t
    return out.astype(np.uint8), (x0, y0, x1, y1)

def analyse_button(a, box, margin=10, mask=None):
    x, y, w, h = box
    reg = a[y:y + h, x:x + w]
    m = text_mask(reg, margin) if mask is None else mask[:h, :w]
    base, bb = blank_face(reg, m)
    diff = np.abs(reg.astype(np.float32) - base.astype(np.float32))[..., :3].sum(-1)
    txt = diff > 40
    if mask is not None: txt &= mask[:h, :w]
    Lr, Lb = lum(reg), lum(base)
    dv = (Lr - Lb)[txt]; p5, p95 = np.percentile(dv, 3), np.percentile(dv, 97)
    dark = -p5 > p95
    core = txt & (((Lr - Lb) < p5 * 0.5) if dark else ((Lr - Lb) > p95 * 0.5))
    if core.sum() < 10: core = txt
    ys, xs = np.nonzero(core)
    c = ((xs.min() + xs.max() + 1) / 2, (ys.min() + ys.max() + 1) / 2, ys.max() - ys.min() + 1)
    A = (reg[..., 3] > 240).astype(np.uint8)
    n_, lab, st, _ = cv2.connectedComponentsWithStats(A, 4)
    big = 1 + int(np.argmax(st[1:, 4])); fy, fx = np.nonzero(lab == big)
    fc = ((fx.min() + fx.max() + 1) / 2, (fy.min() + fy.max() + 1) / 2)
    return dict(core=core, reg=reg.copy(), fc=fc, base=base, bb=bb, prof=profile_on_base(reg, base, core), centre=c, face=np.median(reg[h // 2 - 3:h // 2 + 3, 3:8, :3].reshape(-1, 3), 0))

def button_text(a, box, text, info, cap, maxw, centre=None, prof=None, bold=1):
    x, y, w, h = box
    b = a.copy(); b[y:y + h, x:x + w] = info['base']
    cx, cy = centre or info['centre'][:2]
    g = glyphs(text, cap, maxw, bold=bold)
    return composite(b, layer(g, info['prof'] if prof is None else prof), x + cx, y + cy)

def relabel_buttons(a, items, cap, margin=10, side=12, bold=1, log=None):
    """items: [(box, text)]. Buttons of the same size and state share one profile and one text centre,
    so every label sits and moves exactly alike."""
    src = a.copy()
    infos = [analyse_button(src, tuple(b), margin) for b, _ in items]
    def width(i): return infos[i]['bb'][2] - infos[i]['bb'][0]
    groups = {}
    for i, ((b, _), inf) in enumerate(zip(items, infos)):
        r_, g_, b_ = inf['face']; l_ = (r_ + g_ + b_) / 3
        cls = 'green' if g_ - r_ > 30 else 'red' if r_ - g_ > 40 else ('dark' if l_ < 100 else 'grey' if l_ < 175 else 'white' if l_ < 212 else 'bright')
        key = (b[2] // 3, b[3] // 3, cls, round(l_ / 14)); inf['cls'] = (cls, round(l_))
        groups.setdefault(key, []).append(i)
    # lettering too wide to leave clean face on both sides: borrow the face of a same-size button with short
    # lettering, colour-matched to this one's frame
    for i, (b, _) in enumerate(items):
        if width(i) <= b[2] - 18: continue
        don = [j for j in range(len(items)) if j != i and tuple(items[j][0][2:]) == tuple(b[2:])
               and infos[j]['cls'][0] == infos[i]['cls'][0] and width(j) <= b[2] - 18]
        if not don: continue
        j = min(don, key=lambda j: np.abs(infos[j]['face'] - infos[i]['face']).sum())
        k = (infos[i]['face'] + 1) / (infos[j]['face'] + 1)
        nb = infos[j]['base'].astype(np.float32); nb[..., :3] *= k
        nb[..., 3] = src[b[1]:b[1] + b[3], b[0]:b[0] + b[2], 3]
        infos[i]['base'] = np.clip(nb, 0, 255).astype(np.uint8); infos[i]['bb'] = infos[j]['bb']; infos[i]['donor'] = 1
        if log is not None: log.append(("donor", i, j))
    for key, idx in groups.items():
        pool = idx if len(idx) > 1 else [j for j in range(len(items)) if infos[j]['cls'][0] == infos[idx[0]]['cls'][0]]
        ox = float(np.median([infos[i]['centre'][0] - infos[i]['fc'][0] for i in pool]))
        oy = float(np.median([infos[i]['centre'][1] - infos[i]['fc'][1] for i in pool]))
        cx, cy = ox, oy
        good = lambda i: 'donor' not in infos[i] and width(i) <= items[i][0][2] - 18
        cand = [i for i in idx if good(i)] or [j for j in range(len(items)) if good(j) and infos[j]['cls'][0] == infos[idx[0]]['cls'][0]] or idx
        order = sorted(cand, key=lambda i: lum(infos[i]['prof'][:1])[0])
        best = order[len(order) // 2]
        prof = infos[best]['prof']
        # one clean face per group: the member with the narrowest lettering
        rep = min(idx, key=lambda i: infos[i]['bb'][2] - infos[i]['bb'][0])
        for i in idx:
            if tuple(items[i][0][2:]) == tuple(items[rep][0][2:]): infos[i]['base'] = infos[rep]['base']
        if log is not None: log.append((key, len(idx), round(cx, 1), round(cy, 1)))
        for i in idx:
            b, t = items[i]
            fc = infos[i]['fc']
            a = button_text(a, tuple(b), t, infos[i], cap, b[2] - 2 * side, centre=(fc[0] + ox, fc[1] + oy), prof=prof, bold=bold)
    return a
