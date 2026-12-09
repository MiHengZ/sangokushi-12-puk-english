"""Dialogue translation by text segment (S12MSG01-04, and 00 fragments on request).
A part (evmsg.parts) is split at its inline variant structure; each text run is a segment. Segments are keyed by their readable
Japanese ('key': verb-ending fragments >= 100 shown as ~, variables renumbered from 1 inside the segment), so equal lines are
translated once: tr/dialogue.tsv = key <TAB> english. English may use {V1}.. (the segment's own variables), {F11} speech
fragments of S12MSG00 (own copy, any number), {N:..} {P:..} colour tags, '|' forced line break."""
import sys, re, os; sys.path.insert(0, os.path.dirname(__file__))
import msgdump, evmsg
SRC = '/mnt/user-data/uploads/San12WPK/PK/Msg/S12MSG%s.s12'
OP = r'(?:\{3[cde]\}|\{21\}(?:\{3d\})?)'
PCT = r'\{25\}(?:\{3[0-9]\})+'
ATOM = r'(?:\{V\d+\}(?:\{3[0-9]\})*(?:%s?%s)?|%s?%s)' % (OP, PCT, OP, PCT)
AND = r'(?:\{06\}\{(?:26|7c)\})'
COND = re.compile(r'(?:\{05\})*\{04\}(?:\{V\d+\}\{V\d+\}(?:\{3[0-9a-d]\})*|%s?%s)(?:%s%s)*|(?:\{05\})+|\{0[1678e]\}\{4a\}(?:\{[0-9a-f]+\}|.)(?:\{[0-9a-f]+\})?|\{1[3-9]\}' % (AND, ATOM, AND, ATOM))
LEAD = re.compile(r'^(?:(?:\{V\d+\}%s%s|%s?%s|%s%s)(?:%s%s)*)?(?:\{01\}\{53\}(?:\{V\d+\})?(?:\{3[0-9]\})*)?' % (OP, PCT, OP, PCT, AND, ATOM, AND, ATOM))
def asc(s): return re.sub(r'\{(2[1-9a-f]|3[0-9a-f]|[4-6][0-9a-f]|7[0-9ae])\}', lambda m: chr(int(m.group(1), 16)), s)
def segments(t):
    """template -> list of (is_text, string)"""
    out = []; p = 0; m = LEAD.match(t)
    if m.group(0): out.append((0, m.group(0))); p = m.end()
    for m in COND.finditer(t, p):
        if m.start() > p: out.append((1, t[p:m.start()]))
        out.append((0, m.group(0))); p = m.end()
    if p < len(t): out.append((1, t[p:]))
    return out
def key(seg):
    """-> key, list of the part's variable numbers used, in order"""
    vs = []
    def r(m): vs.append(int(m.group(1))); return '{V%d}' % len(vs)
    s = re.sub(r'\{V(\d+)\}', r, seg)
    s = re.sub(r'〔(\d+)〕', lambda m: '〔%s〕' % m.group(1) if int(m.group(1)) < 100 else '~', s)
    return asc(s).strip('|'), vs
JP = re.compile('[\u3041-\u3096\u30a1-\u30fa\u4e00-\u9fff]')
def walk(fn):
    for i, b in enumerate(msgdump.read(SRC % fn)):
        for k, (h, t, tl) in enumerate(evmsg.parts(b)): yield i, k, evmsg.jp_template(evmsg.split_prefix(t)[1])
TAGBR = re.compile(r'\{[NPC][0-9a-z]*:[^{}]*\}')
LIST = re.compile(r'^(?: |\*|- |\[|\{1c\}|"[^"]*"$|(?:\{[NPC][0-9a-z]*:)?[A-Z][\w /\'-]{0,24}\}?: |[+\u203b])')
def join(pg):
    """'|' inside running prose -> space (the text box wraps by itself); breaks stay around blank lines, lists, indents and 'Label: value' lines"""
    pg = TAGBR.sub(lambda m: m.group(0).replace('|', ' '), pg)
    ls = pg.split('|'); out = [ls[0]]
    for a, b in zip(ls, ls[1:]):
        if not a.strip() or not b.strip() or LIST.match(b) or a.rstrip().endswith(':') or (a.rstrip().endswith('"') and b.startswith('"')) or (LIST.match(a) and not a.startswith(' ')) or a.startswith('  '): out.append(b)
        else: out[-1] += ' ' + b
    return '|'.join(out)
BOXW = 566      # text width of the message window at its 24 px font (tools/build_exe.py widens it from 508 to 572)
def flow(en, wrap, width):
    """prose for the message window -> lines. One page: no hard breaks (the engine wraps at the real box width). More pages: wrapped here, padded to 3 lines each"""
    pgs = [join(p) for p in en.split('^')]
    W = lambda t: wrap(t, BOXW, width)
    if len(pgs) == 1 and (len(W(pgs[0])) <= 3 or '|' in pgs[0]): return pgs[0].split('|')
    if len(pgs) == 1: pgs = split(pgs[0], W)
    ws = [x for p in pgs for x in ([W(p)] if len(W(p)) <= 3 or '|' in p else [W(q) for q in split(p, W)])]
    k = 0
    while k + 1 < len(ws):                    # join short neighbouring pages
        a, b = ws[k], ws[k + 1]
        if not any(LIST.match(l) or not l for l in a + b):
            m = W(' '.join(a) + ' ' + ' '.join(b))
            if len(m) <= 3: ws[k:k + 2] = [m]; continue
        k += 1
    out = []
    for w in ws:
        while len(out) % 3: out.append('')
        out += w
    return out
def split(p, W):
    """prose too long for one page -> pages of whole sentences where possible"""
    ss = re.split(r'(?<=[.!?\x01])\s+(?=[^a-z])', p); out = []; cur = ''
    for x in ss:
        c = (cur + ' ' + x).strip()
        if cur and len(W(c)) > 3: out.append(cur); cur = x
        else: cur = c
    out.append(cur); return out
_D = None
def table():
    global _D
    if _D is None:
        _D = {}
        for l in open('tr/dialogue.tsv', encoding='utf-8'):
            k, e = l.rstrip('\n').split('\t'); _D[k] = e
    return _D
def render(toks, width, wrap, issues=None, where='', maxw=500):
    """tokens of a part -> bytes with every translated segment replaced; None if nothing changes. '^' in English = next page (3 lines each)"""
    pre, rest = evmsg.split_prefix(toks); D = table()
    off = 0; P = []
    prev = ''
    for n in range(len(rest)):                       # template text of each token by growing the prefix
        cur = evmsg.jp_template(rest[:n + 1]); P.append((len(prev), rest[n])); prev = cur
    out = b''.join(x for _, x in pre); pos = 0; hit = False
    for tx, s in segments(prev):
        seg = [t for o, t in P if pos <= o < pos + len(s) or (o == pos + len(s) == len(prev))]; pos += len(s)
        raw = b''.join(x for _, x in seg)
        k = key(s)[0] if tx else None
        if k not in D or not k: out += raw; continue
        en = D[k]; vs = evmsg.codes(seg); hit = True
        jl = s.strip('|').split('|'); lead = s[:len(s) - len(s.lstrip('|'))].count('|')
        if len(vs) < max([int(v) for v in re.findall(r'\{V(\d+)\}', en)] or [0]): raise ValueError((where, k, en))
        ic = re.findall(rb'\x02\x962[67]x.*?\x02\x960x', raw, re.S)      # biographies: 'who|novel|history' with an icon before the last two
        if ic:
            ps = en.split('|'); assert len(ps) == len(ic) + 1, (where, len(ps), len(ic))
            out += b'\n'.join([evmsg.encode(ps[0], seg)] + [i.replace(b'\xf0\xaf', b'Novel:').replace(b'\xf0\xae', b'History:') + b' ' + evmsg.encode(x, seg) for i, x in zip(ic, ps[1:])]); continue
        lines = []; en = TAGBR.sub(lambda m: m.group(0).replace('|', ' '), en); jw = max(len(re.sub(r'\{[^{}]*\}|〔\d+〕', '', l)) for l in jl)
        if where[:2] in ('01', '02') and jw <= 29:
            lines = flow(en, wrap, width)
            if lead: lead = 0 if out[-1:] in b'\x05' or LIST.match(en) else lead
            out += b'\n' * lead + b'\n'.join(evmsg.encode(l, seg) for l in lines); continue
        if where[:2] == '04' and maxw == 400: en = '^'.join(join(p) for p in en.split('^'))
        for pg in en.split('^'):
            while len(lines) % 3: lines.append('')
            w = wrap(pg, max(maxw, max(len(re.sub(r'\{[^{}]*\}|〔\d+〕', '', l)) for l in jl) * 20)); lines += w
            if len(w) > 3 and issues is not None: issues.append((where, len(w), en))
        out += b'\n' * lead + b'\n'.join(evmsg.encode(l, seg) for l in lines)
    return out if hit else None
