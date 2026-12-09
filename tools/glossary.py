"""Glossary (用語辞典): entry texts re-flowed to the real panel width, index re-sorted A-Z in English.
 texts(E, exe): S12MSG04 entries -> hard breaks only where they mean something, then wrapped at PW px
 resort(...): record table (root > letter > entry) and link table rebuilt from the English names in the patched exe"""
import re, struct, json, os
REC, NREC, LINKS, NLINK = 0x1eff310, 0x225, 0x1e81eb8, 0x1df      # {parent, name, message id | -1, own index}; link number -> record
PW = 514                                                          # text surface is 524 px wide
LINK = re.compile(rb'\x1c\[\x1cI\d{8}|\x1c\]')
vis = lambda l: LINK.sub(b'', l).decode('ascii')
ind = lambda s: len(s) - len(s.lstrip(' '))     # (\x1c counts as white space for a bare strip)
BUL = re.compile(r'(?:[*\-]|\d+\.) ')
def reflow(b):
    ls = [l.rstrip(b' ') for l in b.split(b'\n')]; out = [ls[0]]; first = ls[0]
    for a, c in zip(ls, ls[1:]):
        va, vc, vf = vis(a), vis(c), vis(first); t = vc.lstrip(); new = True
        if va.strip() and t and not (re.match(r'[*\[\-+>]|\d+[+.:]+ ', t) or re.match(r"[A-Z][\w /'-]{0,24}: ", t)) and not va.rstrip().endswith(':'):
            bul = BUL.match(vf.lstrip()); end = va.rstrip()[-1]
            same = ind(vc) == ind(va)
            if bul: join = (ind(vc) > ind(vf)) and (len(vis(out[-1])) > 30 or vf.lstrip()[0] != '*' or end == ',') and (end not in '.!?' or not vf.lstrip().startswith('*'))
            elif same: join = t[0].islower() or end in ',;(' or (len(va.strip()) > 24 and (len(va) + 1 + len(t.split(' ')[0]) > 47 or (end not in '.!?)]"\'' and not ind(va))))
            else: join = False
            new = not join
        if new: out.append(c); first = c
        else: out[-1] += b' ' + c.lstrip(b' ')
    return b'\n'.join(out)
_W = None
def width(b):
    global _W
    _W = _W or json.load(open('out/font_meta.json'))['widths']['20']
    return sum(10 if c.isdigit() else _W[ord(c) - 32] for c in vis(b))
def wrap(line, pw=PW):
    v = vis(line); m = BUL.match(v.lstrip()); pad = b' ' * (ind(v) + (len(m[0]) if m else 0)); n = ind(line.decode('ascii')); out = []; cur = None
    for w in line[n:].split(b' '):
        c = b' ' * n + w if cur is None else cur + b' ' + w
        if cur is None or width(c) <= pw: cur = c
        else: out.append(cur); cur = pad + w
    return out + [cur]
def leaves(e):
    R = [struct.unpack_from('<iIii', e.d, e.va2o(REC + 16 * i)) for i in range(NREC)]
    return R, [r[2] - 20000 for r in R if r[2] != -1]
def texts(E, exe='work/San12WPK_unpacked.exe'):
    from pe import PE
    n = 0
    for i in leaves(PE(exe))[1]:
        body = E[i].rstrip(b'\x05'); tail = E[i][len(body):]
        if any(c > 126 for c in body): print('glossary: not English', i); continue
        E[i] = b'\n'.join(x for l in reflow(body).split(b'\n') for x in wrap(l)) + tail; n += 1
    return n

# names that are single kanji in the exe (shared strings, left alone there) or double
NAME = {217: 'Man', 218: 'Camp', 259: 'Pass', 318: 'Earth', 338: 'Qiang', 347: 'Heaven', 499: 'Forest', 334: 'Calm (Tactic)', 534: 'Calm (Skill)',
        355: 'Subjugation (Command)', 356: 'Subjugation (Battle)', 459: 'Defense (City)', 463: 'Defense (Unit)'}
SYM = 'Numbers & Symbols'
def resort(e, newstr, xlat):
    """newstr(text) -> VA; xlat = VA for the old -> new index table (NREC words) used when a help button opens the glossary"""
    R, _ = leaves(e); links = struct.unpack_from(f'<{NLINK}i', e.d, e.va2o(LINKS)); L = []
    for i, r in enumerate(R):
        assert r[3] == i
        if r[2] == -1: continue
        if i in NAME: va = newstr(NAME[i]); s = NAME[i]
        else:
            va = r[1]; o = e.va2o(va); s = bytes(e.d[o:e.d.index(0, o)]).decode('ascii')
        L.append(((0, s.lower()) if not s[0].isalpha() else (1, s.lower()), s, va, r[2], i))
    L.sort(); names = [x[1] for x in L]; assert len(set(names)) == len(names)
    key = lambda s: s[0].upper() if s[0].isalpha() else SYM
    cats = list(dict.fromkeys(key(s) for s in names)); new = [(-1, R[0][1], -1)] + [(0, newstr(c), -1) for c in cats]; m = {0: 0}
    for _, s, va, msg, i in L: m[i] = len(new); new.append((1 + cats.index(key(s)), va, msg))
    assert len(new) <= NREC
    new += [(-2, R[0][1], -1)] * (NREC - len(new))
    for k, (p, va, msg) in enumerate(new): struct.pack_into('<iIii', e.d, e.va2o(REC + 16 * k), p, va, msg, k)
    struct.pack_into(f'<{NLINK}i', e.d, e.va2o(LINKS), *(m[x] for x in links))
    struct.pack_into(f'<{NREC}H', e.d, e.va2o(xlat), *(m.get(i, 0) for i in range(NREC)))
    return len(L), cats
