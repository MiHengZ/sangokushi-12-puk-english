"""Shared dialog buttons (Data/UI/00_common/00_common.LZP, 76x56 cells): one clean face per colour/state, built from all the
original buttons of that colour (they share the same face and position, so the lettering drops out of a per-pixel statistic);
every label uses the same font size, centre and 1-px shift when pressed. Starts from the current translated atlas
(RTK12_dev/files/common.lzp) so the other labels (List / Map ...) are kept. -> out/common.lzp"""
import sys, numpy as np, cv2
sys.path.insert(0, 'tools'); import lzp, g1t
from citytags import entries
from PIL import Image, ImageFont, ImageDraw
U = '/mnt/user-data/uploads/San12WPK/'
def load(p):
    raw = open(p, 'rb').read(); o = lzp.decompress(raw); a, s = lzp.link_entries(o)[0]
    return raw, o, np.array(g1t.read_rgba(o[a:a + s], 0))
_, o0, A0 = load(U + 'Data/UI/00_common/00_common.LZP'); raw, o, a = load(U + 'RTK12_dev/files/common.lzp')
E = entries(o0); assert [e[:4] for e in E] == [e[:4] for e in entries(o)]
GREEN = {12: 'OK', 92: 'Yes', 97: 'Confirm', 109: 'Execute', 113: 'Dismiss', 117: 'Next', 121: 'Deploy', 125: 'Employ', 129: 'Release', 133: 'Engage', 154: 'Offer', 166: 'Accept'}
RED = {27: 'Back', 89: 'No', 101: 'Decline', 105: 'Cancel', 137: 'Close', 149: 'Back', 158: 'End', 162: 'Execute', 170: 'Reject\nTerms', 174: 'Not\nEnough'}
lum = lambda c: c[..., :3] @ np.array([.299, .587, .114])
def cell(A, i): x, y, w, h = E[i][:4]; assert (w, h) == (76, 56); return A[y:y + h, x:x + w].astype(np.float32)
def states(b): return 3 if b in (89, 92) else 4
Y0, Y1, X0, X1 = 12, 45, 11, 65
def face(group, st):
    ids = [b + st for b in group if st < states(b) and b not in (12, 170, 174)]
    C = np.stack([cell(A0, i) for i in ids]); out = np.median(C, 0)
    inner = C[:, Y0:Y1, X0:X1]; L = lum(inner); bright = st < 2
    order = np.argsort(L, 0); n = len(ids); k = order[max(1, int(n * .25))] if bright else order[min(n - 2, int(n * .88))]
    pick = np.take_along_axis(inner, k[None, ..., None], 0)[0]
    # smooth surface fitted to the interior (quadratic in x, y), robust against leftovers of the lettering
    yy, xx = np.mgrid[Y0:Y1, X0:X1].astype(np.float32); u = (xx - 38) / 25; v = (yy - 28) / 16
    B = np.stack([np.ones_like(u), u, v, u * u, v * v, u * v, u ** 4, v ** 4, u * u * v * v], -1).reshape(-1, 9)
    res = pick.copy(); wgt = np.ones(B.shape[0])
    for _ in range(12):
        fit = np.zeros_like(pick)
        for c in range(4):
            q = np.linalg.lstsq(B * wgt[:, None], pick[..., c].reshape(-1) * wgt, rcond=None)[0]; fit[..., c] = (B @ q).reshape(pick.shape[:2])
        r = np.abs(lum(pick) - lum(fit)).reshape(-1); wgt = 1 / (1 + (r / 4) ** 2)
    m = np.zeros(pick.shape[:2], np.float32); m[4:-4, 4:-4] = 1; m = cv2.GaussianBlur(m, (0, 0), 1.6)[..., None]
    out[Y0:Y1, X0:X1] = fit * m + out[Y0:Y1, X0:X1] * (1 - m)
    return np.clip(out, 0, 255)
FN = '/home/claude/fonts/eb-garamond-600.ttf'
def text(t, size):
    K = 8; f = ImageFont.truetype(FN, size * K); im = Image.new('L', (76 * K, 56 * K)); d = ImageDraw.Draw(im)
    ls = t.split('\n'); ys = [33] if len(ls) == 1 else [26, 39]
    for l, y in zip(ls, ys): assert f.getlength(l) / K <= 57, l; d.text((38 * K, y * K), l, font=f, fill=255, anchor='ms')
    fill = np.asarray(im.resize((76, 56), Image.LANCZOS), np.float32) / 255
    return fill, np.clip(cv2.GaussianBlur(cv2.dilate(fill, np.ones((3, 3), np.uint8)), (0, 0), .8) * 1.2, 0, 1)
STY = {0: ((222, 222, 205), (15, 15, 10), .65), 1: ((255, 255, 250), (25, 25, 20), .6), 2: ((40, 30, 20), (255, 255, 240), .45), 3: ((38, 38, 38), (150, 150, 150), .35)}
def put(c, L, col, k):
    c[..., :3] += (np.array(col, np.float32) - c[..., :3]) * (L * k)[..., None]
prev = []
for grp in (GREEN, RED):
    F = [face(grp, s) for s in range(4)]; prev.append(np.hstack(F))
    for s in range(4):
        row = []
        for b, t in grp.items():
            if s >= states(b): row.append(np.zeros((56, 76, 4))); continue
            c = F[s].copy(); fill, ol = text(t, 13 if '\n' in t else 15)
            if s == 2: fill, ol = (np.roll(np.roll(q, 1, 0), 1, 1) for q in (fill, ol))
            put(c, ol, STY[s][1], STY[s][2]); put(c, fill, STY[s][0], 1)
            x, y = E[b + s][:2]; a[y:y + 56, x:x + 76] = np.clip(c, 0, 255).round().astype(np.uint8); row.append(c)
        prev.append(np.hstack(row))
Wd = max(p.shape[1] for p in prev); P = np.vstack([np.pad(p, ((0, 0), (0, Wd - p.shape[1]), (0, 0))) for p in prev])
al = P[..., 3:] / 255; Image.fromarray((P[..., :3] * al + np.array([60, 45, 45]) * (1 - al)).clip(0, 255).astype(np.uint8)).resize((Wd * 2, P.shape[0] * 2)).save('/tmp/prev_common.png')
import pack_ui
Image.fromarray(a).save('/tmp/_atlas.png'); open('out/common.lzp', 'wb').write(pack_ui.repack_lzp_atlas(raw, '/tmp/_atlas.png'))
