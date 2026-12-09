"""Floating battle words (animations: LZP2 of {u32 frames, f32 fps, f32, u32 type, frames x 6 f32 (u,v,w,h,hotspot x,hotspot y, all relative to the texture), u32 w, u32 h, BGRA}).
The Japanese ones zoom in character by character, hold, then collapse vertically. English: the word zooms in, holds, collapses. Texture size, frame count and timing stay."""
import sys, os, struct, hashlib; sys.path.insert(0, 'tools')
import numpy as np, cv2, lzp
from battle_common import tw, mask, glow
EXT = '/mnt/user-data/uploads/Claude Projects/RTK12/extract/'
W = {'resfiles_00/00095': 'Routed', 'resfiles_00/00107': 'Rampage', 'resfiles_00/00108': 'Charge', 'resfiles_00/00109': 'Barrage', 'resfiles_00/00146': 'Ambush', 'resfiles_00/00147': 'Inner Strength',
     'resfiles_23_pk/00033': 'Evade', 'resfiles_23_pk/00037': 'Combo Attack', 'resfiles_23_pk/00038': 'Enraged', 'resfiles_23_pk/00039': 'Rush', 'resfiles_23_pk/00040': 'Poison Arrow', 'resfiles_23_pk/00041': 'Frenzied Thrust',
     'resfiles_23_pk/00042': 'Triple Shot', 'resfiles_23_pk/00049': 'Savage Strike'}
def load(raw):
    o = bytes(lzp.decompress(raw)); n, = struct.unpack_from('<I', o); F = np.frombuffer(o[16:16 + 24 * n], '<f4').reshape(n, 6); e = 16 + 24 * n; w, h = struct.unpack_from('<II', o, e)
    assert e + 8 + w * h * 4 == len(o); return o, F, w, h, np.frombuffer(o, np.uint8, w * h * 4, e + 8).reshape(h, w, 4)
def word(t, size, sy=1.0):
    """white letters, black outline, soft edge: RGBA floats, cropped to a multiple of 4; returns image and hotspot (centre)"""
    w = int(np.ceil((tw(t, size) + 14) / 4)) * 4; h = int(np.ceil(size * 1.42 / 4)) * 4
    m = mask((h, w), t, size, cx=w / 2, base=h / 2 + size * .30, maxw=w - 12, cond=.5)
    o = np.maximum(glow(m, 2, .6, 1.5), glow(m, 3, 1.2, .9) * .8)
    if sy != 1:
        h2 = max(4, int(round(h * sy / 4)) * 4); m, o = (cv2.resize(q, (w, h2), interpolation=cv2.INTER_AREA) for q in (m, o)); h = h2
    a = m + o * (1 - m); c = np.zeros((h, w, 4), np.float32); c[..., :3] = (np.where(a > 1e-3, m / np.maximum(a, 1e-3), 0) * 255)[..., None]; c[..., 3] = a * 255; return c, w / 2, h / 2
def build(raw, t):
    o, F, w, h, im = load(raw); n = len(F); size = 30; zoom = 1.42
    while tw(t, size * zoom) + 14 > min(w - 4, 250): zoom -= .02
    U = [word(t, size * (1 + (zoom - 1) * k)) for k in (1, .62, .28)] + [word(t, size)] + [word(t, size, s) for s in (.78, .5, .26)]
    pos = []; x = y = r = 0
    for c, _, _ in U:
        if x + c.shape[1] > w: x = 0; y += r; r = 0
        pos.append((x, y)); x += c.shape[1]; r = max(r, c.shape[0])
    assert y + r <= h, (t, y + r, h)
    T = np.zeros((h, w, 4), np.uint8); G = np.zeros((n, 6), np.float64); hy0 = np.median(F[4:14, 5] * h - F[4:14, 3] * h / 2)       # the original's centre sits this far from its hotspot
    seq = [0, 1, 2] + [3] * (n - 3)
    hide = [k for k in range(n) if F[k, 2] == 0]; sh = [k for k in range(8, n) if F[k, 2] > 0 and F[k, 3] * h < np.median(F[4:14, 3] * h) - 4][-3:]
    for k, s in zip(sh, (4, 5, 6)[-len(sh):]): seq[k] = s
    for k in range(n):
        c, cx, cy = U[seq[k]]; x, y = pos[seq[k]]
        G[k] = (x / w, y / h, c.shape[1] / w, c.shape[0] / h, cx / w, (cy + hy0) / h) if k not in hide else (0, 0, 0, 0, 0, 0)
    for (c, _, _), (x, y) in zip(U, pos): T[y:y + c.shape[0], x:x + c.shape[1]] = np.clip(c[..., [2, 1, 0, 3]], 0, 255).round()
    e = 16 + 24 * n; b = o[:16] + G.astype('<f4').tobytes() + o[e:e + 8] + T.tobytes(); assert len(b) == len(o)
    z = lzp.compress(b); assert bytes(lzp.decompress(z)) == b; return z, seq, hide, hy0
if __name__ == '__main__':
    os.makedirs('out/fx', exist_ok=True); L = []
    for f, t in W.items():
        raw = open(EXT + f + '.lzp', 'rb').read(); z, seq, hide, hy = build(raw, t); a, k = f.split('/'); n = f'fx{a[9:11]}_{int(k)}.lzp'; open('out/fx/' + n, 'wb').write(z)
        L.append(f'{len(raw)} {hashlib.sha256(raw).hexdigest()} {n} -- battle word: {t}'); print(n, t, len(raw), len(z), seq, hide, round(hy, 1))
    open('out/fx/manifest_part.txt', 'w').write('\n'.join(L) + '\n')
