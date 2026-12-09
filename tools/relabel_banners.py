"""Animated battle banners (resfiles_00 411-418): Conquered / Victory / Defeat / Slain / Captured / To Battle! / Draw / Retreat.
The pictures are still images which the game moves itself, so they only need new lettering. Victory is written stroke by stroke
(sprites 2-25, positions in the EXE at 0x1ea1248): here 24 upright slices of the word from left to right -> out/victory_strokes.json."""
import sys, json, hashlib; sys.path.insert(0, 'tools')
import numpy as np
from battle_common import *
from relabel_misc import styled
D = '/mnt/user-data/uploads/Claude Projects/RTK12/extract/resfiles_00/'; L = []
def fit(t, w, top=205):
    s = top
    while tw(t, s) > w: s -= 2
    return s
def word(o, t, cx=None, w=None, base=None, size=None):
    W = o.shape[1]; s = size or fit(t, (w or W) - 46); return styled(o, t, s, W / 2 if cx is None else cx, base or 148 + s * .32, W * 4 if cx is not None else W - 20)
def done(n, A, t): f = f'banner{n}.lzp'; A.save('out/' + f); raw = open(D + f'{n:05d}.lzp', 'rb').read(); L.append(f'{len(raw)} {hashlib.sha256(raw).hexdigest()} {f} -- battle banner: {t}')
A = Atlas(D + '00411.lzp'); A.put(0, word(A.get(0), 'Conquered')); v = word(A.get(1), 'Victory'); A.put(1, v)
A.a[600:896, 0:588] = v; X = [round(588 * k / 24) for k in range(25)]; T = []
for k in range(24): A.move(k + 2, [X[k], 600, X[k + 1] - X[k], 296]); T.append([229 + X[k], 140, X[k + 1] - X[k], 296])
done(411, A, 'Conquered / Victory'); json.dump(T, open('out/victory_strokes.json', 'w'))
for n, t in ((412, 'Defeat'), (414, 'Slain'), (415, 'Captured'), (416, 'To Battle!'), (417, 'Draw')):
    A = Atlas(D + f'{n:05d}.lzp'); A.put(0, word(A.get(0), t)); done(n, A, t)
A = Atlas(D + '00418.lzp'); s = fit('Retreat', 540); a, b = tw('Ret', s), tw('reat', s); o = np.concatenate([A.get(0), A.get(1)], 1); full = word(o, 'Retreat', cx=296 + (b - a) / 2, size=s)
A.put(0, full[:, :296]); A.put(1, full[:, 296:]); done(418, A, 'Retreat')
open('out/manifest_banners.txt', 'w').write('\n'.join(L) + '\n')
