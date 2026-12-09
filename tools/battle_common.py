"""Helpers for the battle atlases: load / save, clean faces, English lettering (EB Garamond)."""
import sys, struct, numpy as np, cv2
sys.path.insert(0, 'tools'); import lzp, g1t
from citytags import entries, set_entry
from PIL import Image, ImageFont, ImageDraw
U = '/mnt/user-data/uploads/San12WPK/'; EXT = '/mnt/user-data/uploads/Claude Projects/RTK12/extract/'
FN = '/home/claude/fonts/eb-garamond-600.ttf'
class Atlas:
    def __init__(s, path):
        s.raw = open(path, 'rb').read(); s.o = bytearray(lzp.decompress(s.raw)); s.a0, s.s0 = lzp.link_entries(s.o)[0]
        s.a = np.array(g1t.read_rgba(bytes(s.o[s.a0:s.a0 + s.s0]), 0)).astype(np.float32); s.src = s.a.copy(); s.E = entries(s.o); s.E0 = entries(s.o)
    def get(s, i, src=True): x, y, w, h = (s.E0 if src else s.E)[i][:4]; return (s.src if src else s.a)[y:y + h, x:x + w].copy()
    def put(s, i, img):
        x, y, w, h = s.E[i][:4]; assert img.shape[:2] == (h, w), (i, img.shape, (h, w)); s.a[y:y + h, x:x + w] = img
    def move(s, i, box): s.E[i][:4] = list(box); set_entry(s.o, i, s.E[i])
    def resize(s, w, h):
        """bigger texture: rewrite the G1T size nibbles / total size and the LINK entry size"""
        g = bytes(s.o[s.a0:s.a0 + s.s0]); e = g1t.entries(g)[0]; tab, = struct.unpack_from('<I', g, 0x0c); off, = struct.unpack_from('<I', g, tab)
        hd = bytearray(g[:e['data']]); p = tab + off; assert e['data'] + e['w'] * e['h'] * 4 == len(g)
        hd[p + 2] = int(np.log2(w)) | int(np.log2(h)) << 4; assert struct.unpack_from('<I', hd, 8)[0] == len(g)
        struct.pack_into('<I', hd, 8, len(hd) + w * h * 4)
        n = np.zeros((h, w, 4), np.float32); n[:s.a.shape[0], :s.a.shape[1]] = s.a; s.a = n
        body = bytes(hd) + bytes(w * h * 4); k = bytes(s.o[:s.a0]).find(struct.pack('<II', s.a0, s.s0)); assert k > 0
        struct.pack_into('<I', s.o, k + 4, len(body)); s.o = s.o[:s.a0] + body; s.s0 = len(body)
    def save(s, out):
        g = g1t.write_rgba(bytes(s.o[s.a0:s.a0 + s.s0]), np.clip(s.a, 0, 255).round().astype(np.uint8)); s.o[s.a0:s.a0 + s.s0] = g
        c = lzp.compress(bytes(s.o)); assert lzp.decompress(c) == bytes(s.o); open(out, 'wb').write(c); print(out, len(c))
        for i, e in enumerate(s.E): assert e[0] >= 0 and e[0] + e[2] <= s.a.shape[1] and e[1] + e[3] <= s.a.shape[0], (i, e)
lum = lambda c: c[..., :3] @ np.array([.299, .587, .114], np.float32)
_f = {}
def font(size):
    if size not in _f: _f[size] = ImageFont.truetype(FN, size)
    return _f[size]
K = 8
def tw(t, size): return font(int(size * K)).getlength(t) / K
def mask(shape, lines, size, cx=None, x=None, base=None, maxw=None, lead=None, cond=.86):
    """coverage mask of text; lines centred on cx (or left at x); base = baseline of the first line; condensed down to `cond`, then smaller"""
    h, w = shape; lead = lead or size * .95
    if isinstance(lines, str): lines = lines.split('\n')
    mw = maxw or w - 4; mws = mw if isinstance(mw, (list, tuple)) else [mw] * len(lines)
    while any(tw(l, size) * cond > m for l, m in zip(lines, mws)): size -= .25
    if base is None: base = h / 2 + size * .33 - lead * (len(lines) - 1) / 2
    out = np.zeros((h, w), np.float32)
    for k, (l, m) in enumerate(zip(lines, mws)):
        L = tw(l, size); c = min(1, m / L); W = int(L * K) + 8 * K; H = int(size * 2 * K)
        im = Image.new('L', (W, H)); ImageDraw.Draw(im).text((4 * K, int(size * 1.4 * K)), l, font=font(int(size * K)), fill=255, anchor='ls')
        X = (cx[k] if isinstance(cx, (list, tuple)) else cx) - L * c / 2 if x is None else x; Y = base + lead * k
        if x is None and cx is None: raise ValueError
        M = np.float32([[c / K, 0, X - 4 * c], [0, 1 / K, Y - size * 1.4]])
        big = np.asarray(im, np.float32) / 255; big = cv2.GaussianBlur(big, (0, 0), K * .33)
        out = np.maximum(out, cv2.warpAffine(big, M, (w, h), flags=cv2.INTER_LINEAR))
    return np.clip(out * 1.12, 0, 1)
def glow(m, r=1, s=.7, g=1.3):
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1)); return np.clip(cv2.GaussianBlur(cv2.dilate(m, k), (0, 0), s) * g, 0, 1)
def over(c, m, col, k=1.0):
    """composite colour (rgb or HxWx3) with coverage m*k over RGBA c"""
    a = (m * k)[..., None]; A = c[..., 3:4] / 255; col = np.asarray(col, np.float32); o = a + A * (1 - a)
    rgb = (col * a + c[..., :3] * A * (1 - a)) / np.maximum(o, 1e-4); c[..., :3] = np.where(o > 1e-3, rgb, c[..., :3]); c[..., 3:4] = o * 255; return c
def grad(h, w, top, bot, y0=0, y1=None):
    y1 = y1 or h; t = np.clip((np.arange(h) - y0) / max(1, y1 - y0), 0, 1)[:, None, None]; return (np.array(top) * (1 - t) + np.array(bot) * t).astype(np.float32) * np.ones((1, w, 1), np.float32)
def text(c, lines, size, col, out=(0, 0, 0), ok=.8, r=1, s=.7, **kw):
    m = mask(c.shape[:2], lines, size, **kw); over(c, glow(m, r, s), out, ok); return over(c, m, col)
def mode_face(cells, tol=22, box=None):
    """clean face from aligned cells that share it: samples far from the local face brightness (lettering, outlines) are dropped"""
    C = np.stack(cells); L = lum(C); med = np.median(C, 0); out = med.copy()
    h, w = L.shape[1:]; x0, y0, x1, y1 = box or (0, 0, w, h)
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32); f, _ = polyfit(med[y0:y1, x0:x1, :3], np.ones((y1 - y0, x1 - x0), bool), 5)
    ok = np.abs(C[:, y0:y1, x0:x1, :3] - f[None]).max(-1) < tol; n = ok.sum(0)
    r = np.where(ok[..., None], C[:, y0:y1, x0:x1], np.nan)
    with np.errstate(all='ignore'):
        import warnings; warnings.simplefilter('ignore'); m = np.nanmedian(r, 0)
    fc, _ = polyfit(np.where(n[..., None] > 0, m, 0), n > len(cells) * .3, 8); need = 3 if len(cells) > 3 else 1; m = np.where(n[..., None] >= need, m, fc)
    if len(cells) <= 3:
        hole = cv2.dilate((n < need).astype(np.uint8), np.ones((3, 3), np.uint8)); m[..., :3] = cv2.inpaint(np.clip(m[..., :3], 0, 255).astype(np.uint8), hole, 3, cv2.INPAINT_TELEA)
    sp = np.percentile(L[:, y0:y1, x0:x1], 90, 0) - np.percentile(L[:, y0:y1, x0:x1], 10, 0); sp = cv2.dilate((sp > 8).astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    out[y0:y1, x0:x1] = np.where(sp[..., None], m, out[y0:y1, x0:x1])
    return out, n[sp] if sp.any() else n
def polyfit(img, use, scale=5):
    """robust smooth surface (quartic) through the pixels `use`"""
    h, w = img.shape[:2]; yy, xx = np.mgrid[0:h, 0:w].astype(np.float32); u = xx / w * 2 - 1; v = yy / h * 2 - 1
    B = np.stack([u ** i * v ** j for i in range(5) for j in range(5 - i)], -1).reshape(-1, 15); W = use.reshape(-1).astype(np.float32); W0 = W.copy()
    for _ in range(15):
        fit = np.stack([B @ np.linalg.lstsq(B * W[:, None], img[..., c].reshape(-1) * W, rcond=None)[0] for c in range(img.shape[2])], -1)
        r = np.abs(fit - img.reshape(-1, img.shape[2])).mean(-1); W = W0 / (1 + (r / scale) ** 2)
    return fit.reshape(img.shape), W.reshape(h, w)
def disc(c, cx, cy, r, bright):
    """round button: replace the inner disc (icon / lettering) by a smooth surface fitted to its face"""
    h, w = c.shape[:2]; R = int(r) + 1; x0, y0 = int(cx) - R, int(cy) - R; reg = c[y0:y0 + 2 * R + 1, x0:x0 + 2 * R + 1]; yy, xx = np.mgrid[0:reg.shape[0], 0:reg.shape[1]]
    d = np.hypot(xx - R, yy - R); L = lum(reg); inn = d <= r; q = np.percentile(L[inn], 45 if bright else 60)
    use = inn & ((L < q + 14) if bright else (L > q - 14)); fit, _ = polyfit(reg[..., :3], use, 6)
    k = np.clip(r - d, 0, 1.5)[..., None] / 1.5; reg[..., :3] = np.clip(fit, 0, 255) * k + reg[..., :3] * (1 - k); return c
def inpaint(c, box, thr, bright, grow=1, rad=3):
    """remove lettering in box (x0,y0,x1,y1): pixels brighter (or darker) than the local face by thr"""
    x0, y0, x1, y1 = box; r = c[y0:y1, x0:x1]; L = lum(r); bg = np.percentile(L, 30 if bright else 70)
    loc = cv2.medianBlur(np.clip(L, 0, 255).astype(np.uint8), 15).astype(np.float32); loc = .5 * loc + .5 * bg
    m = (L - loc > thr) if bright else (loc - L > thr)
    M = np.zeros(c.shape[:2], np.uint8); M[y0:y1, x0:x1] = m; M = cv2.dilate(M, np.ones((2 * grow + 1,) * 2, np.uint8))
    rgb = cv2.inpaint(np.clip(c[..., :3], 0, 255).astype(np.uint8), M, rad, cv2.INPAINT_TELEA); c[..., :3] = rgb; return c
def split2(t, w1, w2, size):
    """best split of a name into one or two lines for a w1/w2 px cell"""
    if tw(t, size) <= w2: return [t]
    W = t.split(' '); best = None
    for k in range(1, len(W)):
        a, b = ' '.join(W[:k]), ' '.join(W[k:]); q = max(tw(a, size) / w1, tw(b, size) / w2)
        if best is None or q < best[0]: best = (q, [a, b])
    if best is None: return [t, '']
    return best[1]
def sheet(at, idx, fn, bg=(60, 60, 70), W=1500, k=1):
    im = Image.new('RGB', (W, 4000), bg); d = ImageDraw.Draw(im); X = Y = hh = 0
    for i in idx:
        c = Image.fromarray(np.clip(at.get(i, False), 0, 255).astype(np.uint8)); c = c.resize((c.width * k, c.height * k), Image.LANCZOS)
        if X + max(c.width, 24) + 6 > W: X = 0; Y += hh + 14; hh = 0
        im.paste(c, (X, Y + 11), c); d.text((X, Y), str(i), fill='yellow'); X += max(c.width, 24) + 6; hh = max(hh, c.height)
    im.crop((0, 0, W, Y + hh + 14)).save(fn)
