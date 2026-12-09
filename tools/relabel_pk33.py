"""resfiles_24_pk.bin entry 33 (PK common atlas): gambit panel labels Type / Duration / Cost (Officer Info),
City Technology buttons, disaster tags, 'Building' -> out/pk33.lzp"""
import sys, struct, re, numpy as np, cv2
sys.path.insert(0, 'tools'); import lzp, g1t, textstyle as T
from citytags import entries
from PIL import Image
SRC = '/mnt/user-data/uploads/Claude Projects/RTK12/extract/resfiles_24_pk/00033.lzp'
try: raw = open(SRC, 'rb').read()
except OSError: raw = open('work/scratch/pk33.lzp', 'rb').read()
o = bytearray(lzp.decompress(raw)); go, gs = lzp.link_entries(o)[0]
g = bytes(o[go:go + gs]); im = g1t.read_rgba(g, 0); a = np.array(im); src = a.copy(); E = entries(o)
# tag2 from relabel_dialog (that module runs its own job on import)
code = open('tools/relabel_dialog.py', encoding='utf-8').read()
from PIL import ImageDraw, ImageFont
ns = dict(np=np, cv2=cv2, T=T, Image=Image, ImageDraw=ImageDraw, ImageFont=ImageFont)
for fn in ('btn_text', 'over'): exec(re.search(r'def %s\(.*?(?=\n(?:def |from |\n))' % fn, code, re.S).group(), ns)
exec(re.search(r'def tag2\(.*?(?=\n(?:def |# -|[a-zA-Z]))', code, re.S).group(), ns); tag2 = ns['tag2']

# --- gambit panel: remove the kanji (each row refilled from the clean pixels beside them), letter in the same gold
for i in (60, 61):
    x, y, w, h = E[i][:4]
    for (x0, x1), t, tx in (((158, 208), 'Type', 172), ((306, 356), 'Duration', 311), ((452, 502), 'Cost', 459)):
        reg = src[y + 7:y + 31, x + x0:x + x1].copy(); L = T.lum(reg)
        left, right = src[y + 7:y + 31, x + x0 - 1].astype(np.float32), src[y + 7:y + 31, x + x1].astype(np.float32)
        k = np.linspace(0, 1, x1 - x0)[None, :, None]; base = (left[:, None] * (1 - k) + right[:, None] * k).astype(np.uint8)
        core = L - T.lum(base) > 60; ys, xs = np.nonzero(core); cy = y + 7 + (ys.min() + ys.max() + 1) / 2
        prof = T.profile_on_base(reg, base, core)
        a[y + 7:y + 31, x + x0:x + x1] = base
        G = T.glyphs(t, 11.5, 80, bold=0); lay = T.layer(G, prof)
        gw = np.nonzero(G.max(0) > .2)[0]; W = (gw[-1] - gw[0] + 1) / T.S
        a = T.composite(a, lay, x + tx + W / 2, cy); print(i, t, 'w', W, 'cy', cy - y)
# --- City Technology buttons (4 states)
for i in (53, 54, 55, 56):
    x, y, w, h = E[i][:4]; reg = src[y:y + h, x:x + w]; base = reg.astype(np.float32).copy()
    cl = np.median(base[:, 6:9], 1); cr = np.median(base[:, w - 8:w - 5], 1)
    for xx in range(8, w - 7): t = (xx - 8) / (w - 16); base[:, xx] = cl * (1 - t) + cr * t
    base = base.astype(np.uint8); d = T.lum(base) - T.lum(reg); d[:3] = d[-4:] = 0; core = d > 0.5 * d.max()
    prof = T.profile_on_base(reg, base, core); a[y:y + h, x:x + w] = base
    A = reg[..., 3] > 240; fy = np.nonzero(A.any(1))[0]
    G = [T.glyphs(t, 8.6, w - 10, bold=0) for t in ('City', 'Tech')]; hh, ww = G[0].shape[0] + 12 * T.S, max(q.shape[1] for q in G) + 2
    C = np.zeros((hh, ww), np.float32)
    for q, dy in zip(G, (0, 12 * T.S)): X = (ww - q.shape[1]) // 2; C[dy:dy + q.shape[0], X:X + q.shape[1]] = np.maximum(C[dy:dy + q.shape[0], X:X + q.shape[1]], q)
    a = T.composite(a, T.layer(C, prof), x + w / 2, y + (fy[0] + fy[-1] + 1) / 2 - 0.5)
for i, t in ((24, 'Plague'), (25, 'Harvest'), (26, 'Locusts'), (27, 'Flood')): a = tag2(a, tuple(E[i][:4]), t, 12, keep=1)
a = T.text_sprite(a, tuple(E[62][:4]), 'Building')
Image.fromarray(a).save('work/scratch/pk33_en.png')
g2 = g1t.write_rgba(g, Image.fromarray(a) if hasattr(im, 'size') and hasattr(im, 'crop') else a, 0); o[go:go + gs] = g2
c = lzp.compress(bytes(o)); assert lzp.decompress(c) == bytes(o); open('out/pk33.lzp', 'wb').write(c)
bg = Image.new('RGBA', (1024, 300), (40, 40, 60, 255)); bg.alpha_composite(Image.fromarray(a[:300])); b = bg.convert('RGB')
p = Image.new('RGB', (1240, 700)); p.paste(b.crop((300, 0, 900, 128)).resize((1200, 256)), (0, 0)); p.paste(b.crop((895, 0, 1024, 175)).resize((516, 700)), (724, 260)); p.paste(b.crop((155, 148, 225, 176)).resize((420, 168)), (0, 280)); p.save('/tmp/a.png')
