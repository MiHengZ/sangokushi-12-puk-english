"""Put the English event / scenario dialogue (tr/events05.tsv: id, part, en) into S12MSG05.
Source: out/PK/Msg/S12MSG05.s12 if build_msg.py already wrote it (interface rows), else the original.
Each part keeps its structure bytes (conditional-variant headers); the text is word-wrapped no wider than
the Japanese lines of the same part (min 380 px at font size 20) and flagged if it needs more lines than
the Japanese had (min 3)."""
import sys, os, re, json, struct, csv
sys.path.insert(0, os.path.dirname(__file__))
import msgdump, evmsg, dlg
W = json.load(open('out/font_meta.json'))['widths']['20']
VARW = 85
MINW = {'01': 560, '02': 560}   # system dialogs (confirmation boxes) are wider than the event text box   # assumed width of a runtime name insert

def plain(s):
    s = re.sub(r'\{[NP]:([^{}]*)\}|\{C[0-9a-z]+:([^{}]*)\}', lambda m: m.group(1) or m.group(2), s)
    return s

W24 = json.load(open('out/font_meta.json'))['widths']['24']
def width24(s):      # message window text (24 px font)
    return width(s, W24, 12, 24, 100)

def width(s, W=W, dg=None, fw=20, VARW=VARW):
    s = re.sub(r'\{1c\}\[\{1c\}I\d{8}|\{1c\}\]', '', s)          # encyclopedia links
    s = re.sub(r'\{[0-9a-f]{2}\}', '', plain(s))
    n = len(re.findall(r'\{V\d+\}', s)) * VARW
    s = re.sub(r'\{V\d+\}', '', s)
    return n + sum((dg if dg and c.isdigit() else W[ord(c) - 32]) if 32 <= ord(c) < 127 else fw for c in s)

def jp_dims(t):
    s = evmsg.jp_template(t)
    lines = s.split('|')
    w = max(len(re.sub(r'\{[0-9a-f]{2}\}|\{[NPC][^:]*:|\}|\{V\d+\}|〔\d+〕', '', l).replace('\u3000', '')) for l in lines)
    return w * 20, len(lines)

def wrap(en, maxw, width=width):
    # protect spaces inside tags
    prot = re.sub(r'\{[^{}]*\}', lambda m: m.group(0).replace(' ', '\x00'), en)
    prot = re.sub(r'\{1c\}\[.*?\{1c\}\]', lambda m: m.group(0).replace(' ', '\x00'), prot)
    prot = re.sub(r'(^|\|)( +)', lambda m: m.group(1) + '\x00' * len(m.group(2)), prot)   # keep indents
    out = []
    for para in prot.split('|'):
        line = ''; seg = ''   # seg: visible part of the line since the last variant break ({05}{05}{05})
        for word in para.split(' '):
            c = (line + ' ' + word) if line else word
            cs = (seg + ' ' + word) if seg else word
            if not line or width(cs.split('{05}{05}{05}')[0].replace('\x00', ' ')) <= maxw: line = c; seg = cs
            else: out.append(line); line = word; seg = word
            if '{05}{05}{05}' in seg:   # restart measuring after a variant break and its condition bytes
                seg = re.sub(r'^(\{[0-9a-f]{2}\}|\{V\d+\})*', '', seg.split('{05}{05}{05}')[-1])
        out.append(line)
    return [l.replace('\x00', ' ') for l in out]

def build(rows, src, dst, report=True, fn='05'):
    E = msgdump.read(src)
    J = msgdump.read(f'/mnt/user-data/uploads/San12WPK/PK/Msg/S12MSG{fn}.s12')
    tr = {}
    for r in rows: tr.setdefault(int(r['id']), {})[int(r['part'])] = r['en']
    issues = []
    for i, ps in tr.items():
        P = evmsg.parts(J[i]); out = b''
        for k, (h, t, tl) in enumerate(P):
            if k in ps:
                jw, jl = jp_dims(t)
                maxw = max(MINW.get(fn, 380), jw); maxl = max(3, jl)
                # result summaries ('- ...'): the results box wraps on its own (at word breaks), so no line breaks here
                if ps[k].startswith('- '):
                    # result summaries: one line; only a much too long one is broken (indented continuation)
                    lines = [ps[k]] if width(ps[k]) <= 525 else [l if j == 0 else '   ' + l for j, l in enumerate(wrap(ps[k], 430))]
                elif (fn, i) in HARD: lines = ps[k].split('|')      # lists of effects: one per line
                elif fn in ('01', '02') and jw <= 580 and '{1c}' not in ps[k]:
                    lines = dlg.flow(ps[k], wrap, width24)
                elif fn == '05' and jw <= 580:               # event dialogue: the message window wraps it; blank lines = next page
                    lines = dlg.flow(re.sub(r'\|{2,}', '^', ps[k]), wrap, width24)
                else:
                    lines = wrap(ps[k], maxw)
                if len(lines) > maxl: issues.append((i, k, len(lines), maxl, ps[k]))
                pre, _ = evmsg.split_prefix(t)
                body = b''.join(x for _, x in pre) + b'\n'.join(evmsg.encode(l, t) for l in lines)
            else:
                body = (dlg.render(t, width24, wrap, None, fn + ':%d.%d' % (i, k)) if fn != '05' else None) or b''.join(x for _, x in t)
            out += h + body + tl
        E[i] = out + b'\x05\x05\x05'
    if fn != '05' and os.path.exists('tr/dialogue.tsv'):      # dialogue by segment (tools/dlg.py) for everything not translated by id
        iss2 = []
        for i, e in enumerate(J):
            if E[i] != e and i not in tr: continue
            P = evmsg.parts(e); out = b''; hit = False
            for k, (h, t, tl) in enumerate(P):
                r = None if k in tr.get(i, {}) else dlg.render(t, width24, wrap, iss2, fn + ':%d.%d' % (i, k), maxw={'03': 2000, '04': 400 if i < 205 else 500}.get(fn, 500))
                hit |= r is not None
                out += h + (r if r is not None else b''.join(x for _, x in t)) + tl
            if hit and i not in tr: E[i] = out + b'\x05\x05\x05'
            elif hit: MIX.append((fn, i))
        for w, k, en in ([] if fn == '03' else [x for x in iss2 if fn != '04' or int(x[0][3:].split('.')[0]) < 205]): issues.append((*w[3:].split('.'), k, 3, en))
    if fn == '04': import glossary; print('glossary texts', glossary.texts(E))
    n = len(E); pos = 2 + 4 * n; offs = []
    for e in E: offs.append(pos); pos += len(e)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    open(dst, 'wb').write(struct.pack('<H', n) + struct.pack(f'<{n}I', *offs) + b''.join(E))
    if report:
        for x in issues: print(fn, 'TOO LONG %s.%s: %d lines (max %d): %s' % x)
    return issues

MIX = []
HARD = {('01', i) for i in range(1247, 1253)} | {('02', 660)}
FILES = {'05': 'tr/events05.tsv', '01': 'tr/system01.tsv', '02': 'tr/messages02.tsv', '03': 'tr/messages03.tsv', '04': 'tr/messages04.tsv'}

if __name__ == '__main__':
    import build_msg; build_msg.build()          # interface rows first, from the originals
    tot = 0; iss = []
    for fn, tsv in FILES.items():
        rows = list(csv.DictReader(open(tsv, encoding='utf-8'), delimiter='\t', quoting=csv.QUOTE_NONE)) if os.path.exists(tsv) else []
        out = f'out/PK/Msg/S12MSG{fn}.s12'
        src = out if os.path.exists(out) and fn not in ('03', '04') else f'/mnt/user-data/uploads/San12WPK/PK/Msg/S12MSG{fn}.s12'
        tmp = out + '.tmp'
        iss += build(rows, src, tmp, fn=fn)
        os.replace(tmp, out); tot += len(rows)
    print(tot, 'rows;', len(iss), 'too long', 'mixed', MIX)
