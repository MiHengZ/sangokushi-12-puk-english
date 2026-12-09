"""低 / 高 beside the Bold / Duty scales -> Low / High, 24 -> 40 px wide sprites. Two copies: base menu atlas (54 High, 55 Low) and PK atlas resfiles_24_pk #53 (2, 3)."""
import sys, os, shutil; sys.path.insert(0, 'tools')
from battle_common import *
for f, ids, pos in (('menu_base', {54: 'High', 55: 'Low'}, ((1900, 1800), (1900, 1830))), ('pk53', {2: 'High', 3: 'Low'}, None)):
    bak = f'work/scratch/{f}_87.lzp'
    if not os.path.exists(bak): shutil.copy(f'out/{f}.lzp', bak)
    A = Atlas(bak)
    if pos is None:      # first free 42x26 spot
        occ = A.a[..., 3] > 0
        for x, y, w, h in (e[:4] for e in A.E): occ[y:y + h, x:x + w] = True
        I = cv2.integral(occ.astype(np.uint8)); free = lambda w, h: np.argwhere(I[h:, w:] - I[:-h, w:] - I[h:, :-w] + I[:-h, :-w] == 0)
        q = free(42, 54); y, x = map(int, q[len(q) // 2]); pos = ((x + 1, y + 1), (x + 1, y + 28))
    for (i, t), (x, y) in zip(ids.items(), pos):
        assert not (A.a[y - 1:y + 25, x - 1:x + 41, 3] > 0).any()
        A.move(i, (x, y, 40, 24)); c = np.zeros((24, 40, 4), np.float32); m = mask((24, 40), t, 18.5, cx=20, base=18, maxw=38)
        over(c, glow(m, 1, .9, 1.1), (0, 0, 0), .6); over(c, m, (196, 194, 190)); A.put(i, c)
    A.save(f'out/{f}.lzp'); r = Atlas(f'out/{f}.lzp')
    s = np.concatenate([r.get(i) for i in ids], 1); b = Image.new('RGBA', (s.shape[1], 24), (25, 25, 27, 255)); b.alpha_composite(Image.fromarray(s.clip(0, 255).astype(np.uint8))); b.resize((s.shape[1] * 6, 144), 0).save(f'/tmp/lh_{f}.png'); print(f, pos, len(r.raw))
