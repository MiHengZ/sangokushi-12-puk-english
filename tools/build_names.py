"""Write English-name codes into the scenario files and emit the code table for the EXE.
Run after build_scen.py (it edits out/PK/Scenario/*.dat in place).
Each English name part gets a spare double-byte code (F040-FCFC, not defined in the font).
Roles: F family (a following given name gets a space), G given, A courtesy."""
import sys, os, json, struct, glob
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from quotes import oq
sys.path.insert(0, os.path.dirname(__file__))
import scen, names as N
from s12font import Font

rows = json.load(open('work/names.json'))
font = Font('out/F_FONTE.s12')
free = [(l << 8) | t for l in list(range(0xF0, 0xFD)) + list(range(0xEA, 0xF0)) for t in list(range(0x40, 0x7F)) + list(range(0x80, 0xFD))
        if ((l << 8) | t) not in font.idx]

codes = {}            # (role, text) -> code
def code(role, text):
    k = (role, text)
    if k not in codes:
        codes[k] = free[len(codes)]
    return codes[k]

# record ref -> (F, G, A) English, plus the kanji we expect there
want = {}
for r in rows:
    for ref in r['refs']:
        want[ref] = (r['ef'], r['eg'], r['ea'], r)

def put(buf, off, size, role, text, orig):
    """replace a name field with a code; empty original fields stay empty"""
    if not orig:
        return
    c = code(role, text)
    buf[off:off + 3] = bytes([c >> 8, c & 0xFF, 0])

def cs(r, a, b): return r[a:b].split(b'\0')[0]

stats = {'written': 0, 'mismatch': []}
def patch_table584(sec, ref_prefix='T'):
    s = bytearray(sec)
    for i in range(len(s) // 292):
        b = i * 292; rec = s[b:b + 292]
        G, F, A = cs(rec, 4, 9), cs(rec, 9, 14), cs(rec, 39, 44)
        if not (F or G): continue
        w = want.get(f'{ref_prefix}{i}')
        exp = (N.real(F.decode('cp932', 'replace')), N.real(G.decode('cp932', 'replace')))
        if not w or ((w[3]['fam'], w[3]['giv']) != exp and w[3]['kanji'] != '媯覽'):
            stats['mismatch'].append((ref_prefix, i, exp)); continue
        ef, eg, ea, _ = w
        put(s, b + 9, 5, 'F', ef, F); put(s, b + 4, 5, 'G', eg, G); put(s, b + 39, 5, 'A', ea, A)
        stats['written'] += 1
    return bytes(s)

def patch_master(sec):
    s = bytearray(sec)
    for i in range(len(s) // 144):
        b = i * 144; rec = s[b:b + 144]
        F, G, A = cs(rec, 8, 13), cs(rec, 13, 18), cs(rec, 18, 23)
        if not (F or G): continue
        w = want.get(f'M{i}')
        if not w: stats['mismatch'].append(('M', i)); continue
        ef, eg, ea, _ = w
        put(s, b + 8, 5, 'F', ef, F); put(s, b + 13, 5, 'G', eg, G); put(s, b + 18, 5, 'A', ea, A)
        stats['written'] += 1
    return bytes(s)

# ---- generic data tables (cities, city traits, skills ...): whole field -> one code (role X)
import csv as _csv
TABLES = {  # name: (section size, record stride, {field: (offset, original max bytes)})
    'city':  (9920, 248, {'name': (4, 7)}),
    'trait': (768, 128, {'name': (4, 9), 'desc': (48, 80)}),
    'skill': (2720, 136, {'name': (4, 5), 'desc': (16, 84)}),
}
DT = {}
for r in _csv.DictReader(open('tr/data_tables.tsv', encoding='utf-8'), delimiter='\t'):
    DT.setdefault(r['table'], {})[(int(r['rec']), r['field'])] = (r['jp'], r['en'])
BYSIZE = {v[0]: k for k, v in TABLES.items()}
def patch_table(name, sec, scn=None):
    size, stride, fields = TABLES[name]; s = bytearray(sec)
    tr = dict(DT.get(name, {})); tr.update(DT.get(f'{name}@{scn}', {}))   # per-scenario overrides, e.g. city@11
    for (rec, f), (jp, en) in tr.items():
        off = rec * stride + fields[f][0]
        orig = s[off:off + fields[f][1]].split(b'\0')[0]
        try: o = orig.decode('cp932'); ok = len(o) == len(jp) and all(a == b or '\ue000' <= a <= '\uf8ff' for a, b in zip(o, jp))
        except UnicodeDecodeError: ok = True          # gaiji (PUA) characters match anything
        if not ok: stats['mismatch'].append((name, rec, f, orig)); continue
        if '%' in en:                                   # format strings must stay literal: write ASCII in place
            assert len(en) <= len(orig), (name, rec, en); s[off:off + len(en) + 1] = oq(en).encode('ascii') + b'\0'
        else:
            c = code('X', en); b = bytes([c >> 8, c & 0xFF])
            if name.startswith('city'):                 # pad with 2 empty codes: widgets that size by string length get ~3 chars of room
                b += b'\x7f' * (7 - len(b))          # 0x7f filler (dropped by the EXE): fills the 7-byte field, kana field (+11) gets the terminator
            s[off:off + len(b) + 1] = b + b'\0'   # for cities this writes the nul at +11 (kana reading becomes empty)
        stats['written'] += 1
    return bytes(s)

# ---- master data tables in Scenario0, translated by Japanese text (tr/data_master.tsv)
MASTER = {  # section size: (table, stride, string field offsets)
    8288: ('tech', 224, (4, 76)), 3680: ('facility', 92, (4, 40)), 2880: ('unit', 160, (4, 52)),
    8528: ('title', 104, (4, 36)), 42840: ('tactic', 168, (4, 30)), 8400: ('stratagem', 140, (4, 36)),
    5368: ('technique', 244, (4, 24, 85, 106, 127, 148, 169)),
    22800: ('item', 76, (4,)), 2800: ('training', 56, (4,)), 4300: ('state', 100, (4, 19)),
}
DM = {}
for r in _csv.DictReader(open('tr/data_master.tsv', encoding='utf-8'), delimiter='\t'):
    DM[(r['table'], r['jp'])] = r['en']
def patch_master_table(size, sec):
    name, stride, offs = MASTER[size]; s = bytearray(sec)
    for rec in range(len(s) // stride):
        for fo in offs:
            off = rec * stride + fo
            e = s.index(b'\0', off); orig = bytes(s[off:e])
            try: jp = orig.decode('cp932')
            except UnicodeDecodeError: continue
            en = DM.get((name, jp))
            if en is None:
                if any(ord(c) > 0x3000 for c in jp): stats['mismatch'].append((name, rec, jp))
                continue
            if '%' in en:
                assert len(en) <= len(orig), (name, en); s[off:off + len(en) + 1] = oq(en).encode('ascii') + b'\0'
            else:
                c = code('X', en); s[off:off + 3] = bytes([c >> 8, c & 0xFF, 0])
            stats['written'] += 1
    return bytes(s)

for path in sorted(glob.glob('out/PK/Scenario/Scenario*.dat')):
    d = bytearray(open(path, 'rb').read())
    n = struct.unpack_from('<I', d, 4)[0]
    o = list(struct.unpack_from('<%dI' % n, d, 12)) + [len(d)]
    for k in range(n):
        a, b = o[k], o[k + 1]
        if b - a == 438000:
            d[a:b] = scen.crypt(patch_table584(scen.crypt(d[a:b])))
        elif b - a in MASTER and (path.endswith('Scenario0.dat') or b - a == 22800):
            d[a:b] = scen.crypt(patch_master_table(b - a, scen.crypt(d[a:b])))
        elif b - a in BYSIZE:
            d[a:b] = scen.crypt(patch_table(BYSIZE[b - a], scen.crypt(d[a:b]), os.path.basename(path)[8:-4]))
        elif b - a == 85536 and path.endswith('Scenario0.dat'):
            d[a:b] = scen.crypt(patch_master(scen.crypt(d[a:b])))
    open(path, 'wb').write(d)

# ---- random names for created / promoted officers (Scenario0, 400 single characters; generator 0x5f78b0 in the EXE)
# name field +4 (5 bytes) = surname code, old reading field +9 = given-name code, +11 = 0 (empty reading). New codes come last,
# so the codes already stored in saves keep their meaning; EB/EC/EF are the typed-name tokens and must not be used.
_path = 'out/PK/Scenario/Scenario0.dat'
d = bytearray(open(_path, 'rb').read()); n = struct.unpack_from('<I', d, 4)[0]
o = list(struct.unpack_from('<%dI' % n, d, 12)) + [len(d)]
k = [i for i in range(n) if o[i + 1] - o[i] == 17600]; assert len(k) == 1
a, b = o[k[0]], o[k[0] + 1]; s = bytearray(scen.crypt(bytes(d[a:b])))
for r in _csv.DictReader(open('tr/name_parts.tsv', encoding='utf-8'), delimiter='\t'):
    q = int(r['rec']) * 44; assert cs(s, q + 4, q + 9).decode('cp932') == r['jp'], r
    s[q + 4:q + 21] = bytes(17)
    for off, role, en in ((4, 'F', r['surname']), (9, 'G', r['given'])):
        if en: c = code(role, en); assert (c >> 8) not in (0xEB, 0xEC, 0xEF), hex(c); s[q + off:q + off + 2] = bytes([c >> 8, c & 0xFF])
d[a:b] = scen.crypt(bytes(s)); open(_path, 'wb').write(d)

table = [[c, role, text] for (role, text), c in sorted(codes.items(), key=lambda kv: kv[1])]
json.dump(table, open('out/name_codes.json', 'w'), ensure_ascii=False)
print('records written', stats['written'], 'codes', len(codes), 'of', len(free), 'free')
print('mismatches', len(stats['mismatch']), stats['mismatch'][:10])
