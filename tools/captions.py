"""Redraw the screen-title caption atlases (256x40 cells) in English.
Usage: python3 tools/captions.py   -> work/ui/capEN_<atlas>.png + previews"""
import csv, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter
FONT = '/home/claude/fonts/eb-garamond-600.ttf'
CW, CH = 232, 40          # cells are 232 px wide (centres at 116+232*col), 40 px tall
SRC = {'20': 'work/ui/cap_20_shoki_0.png', '00': 'work/ui/cap00_big.png',
       'p27': 'work/ui/pk24_00027.png', 'p32': 'work/ui/pk24_00032.png'}
TOP, BOT = np.array([246, 241, 231], np.float32), np.array([212, 206, 193], np.float32)
OUTL = np.array([40, 50, 40], np.float32)
S = 4                     # supersampling
SIZE = 30                 # nominal font px (cap height ~19 px)
MAXW = 222                # usable cell width

def render(text):
    """-> (fill alpha, outline alpha) float arrays CHxCW, text centred"""
    size = SIZE; sx = 1.0
    f = ImageFont.truetype(FONT, size * S)
    l, t, r, b = f.getbbox(text, anchor='ls')
    w = (r - l) / S
    if w > MAXW:                       # condense horizontally first (down to 78%), then shrink
        sx = max(MAXW / w, 0.78)
        if w * sx > MAXW:
            size = size * MAXW / (w * sx)
            f = ImageFont.truetype(FONT, int(size * S))
            l, t, r, b = f.getbbox(text, anchor='ls')
    capH = -f.getbbox('H', anchor='ls')[1]
    W = int(r - l + 20 * S); H = CH * S
    im = Image.new('L', (W, H)); d = ImageDraw.Draw(im)
    base = H // 2 + capH // 2 + S          # optical centre (descenders are rare)
    d.text((10 * S - l, base), text, font=f, fill=255, anchor='ls')
    im = im.resize((max(1, int(W * sx)), H), Image.LANCZOS) if sx != 1 else im
    im = im.resize((im.width // S, CH), Image.LANCZOS)
    a = np.array(im, np.float32) / 255
    cell = np.zeros((CH, CW), np.float32)
    x0 = (CW - a.shape[1]) // 2
    if x0 >= 0: cell[:, x0:x0 + a.shape[1]] = a
    else: cell[:] = a[:, -x0:-x0 + CW]
    ol = cv2.GaussianBlur(cv2.dilate(cell, np.ones((3, 3), np.uint8), iterations=1), (0, 0), 1.2)
    ol = np.clip(ol * 1.8, 0, 1)
    return cell, ol

def compose(fill, ol):
    ys = np.linspace(0, 1, CH)[:, None, None]
    grad = TOP + (BOT - TOP) * np.clip((ys - 0.45) / 0.45, 0, 1)   # light top half, darker bottom
    A = fill[..., None]; O = ol[..., None]
    oa = A + O * (1 - A)
    rgb = (grad * A + OUTL * O * (1 - A)) / np.maximum(oa, 1e-6)
    out = np.zeros((CH, CW, 4), np.float32); out[..., :3] = rgb; out[..., 3:] = oa * 255
    return np.clip(out, 0, 255).astype(np.uint8)

def build():
    rows = list(csv.DictReader(open('tr/captions.tsv', encoding='utf-8'), delimiter='\t'))
    res = {}
    for k, p in SRC.items():
        a = cv2.imread(p, cv2.IMREAD_UNCHANGED)[..., [2, 1, 0, 3]].copy()   # RGBA
        for r in rows:
            if r['atlas'] != k: continue
            y, x = int(r['row']) * CH, int(r['col']) * CW
            a[y:y + CH, x:x + CW] = compose(*render(r['en']))
        res[k] = a
        cv2.imwrite(f'work/ui/capEN_{k}.png', a[..., [2, 1, 0, 3]])
        bg = np.full(a.shape[:2] + (3,), 60, np.float32); al = a[..., 3:] / 255
        cv2.imwrite(f'work/ui/capEN_{k}_prev.png', (a[..., 2::-1] * al + bg * (1 - al)).astype(np.uint8))
    return res

if __name__ == '__main__':
    build()
