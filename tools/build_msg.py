"""Rebuild PK/Msg/S12MSG0x.s12 with English entries from tr/msg_*.tsv.
File format: u16 count, count x u32 offsets, each entry ends with 05 05 05.
Text: '|' = forced line break; lines are word-wrapped at MAXW px (font size 20 widths)."""
import sys, os, glob, struct, json, csv
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from quotes import oq
sys.path.insert(0, os.path.dirname(__file__)); import msgdump
m = json.load(open('out/font_meta.json')); W = m['widths']['20']
MAXW = 760; MAXLINES = 4
w = lambda s: sum(W[ord(c) - 32] for c in __import__('re').sub(r'\{[0-9a-fA-F]{2}\}', '', s))

def wrap(t):
    out = []
    for para in t.split('|'):
        line = ''
        for word in para.split(' '):
            c = (line + ' ' + word) if line else word
            if w(c) <= MAXW: line = c
            else: out.append(line); line = word
        out.append(line)
    return out

def build(src='/mnt/user-data/uploads/San12WPK/PK/Msg', dst='out/PK/Msg'):
    os.makedirs(dst, exist_ok=True)
    tr = {}
    for f in sorted(glob.glob('tr/msg_*.tsv')):
        for r in csv.DictReader(open(f, encoding='utf-8'), delimiter='\t'):
            tr.setdefault(r['file'], {})[int(r['id'])] = r['en']
    ok = True
    for fn, ents in tr.items():
        ents_old = msgdump.read(f'{src}/S12MSG{fn}.s12')
        new = list(ents_old)
        for i, en in ents.items():
            lines = wrap(en)
            if len(lines) > MAXLINES: print(f'  {fn}/{i}: {len(lines)} lines  <-- TOO LONG'); ok = False
            import re
            b = re.sub(rb'\{([0-9a-fA-F]{2})\}', lambda m: bytes([int(m.group(1), 16)]), oq('\n'.join(lines)).encode('ascii'))
            assert b'\\' not in b
            new[i] = b + b'\x05\x05\x05'
        n = len(new); pos = 2 + 4 * n; offs = []
        for e in new: offs.append(pos); pos += len(e)
        data = struct.pack('<H', n) + struct.pack(f'<{n}I', *offs) + b''.join(new)
        open(f'{dst}/S12MSG{fn}.s12', 'wb').write(data)
        assert msgdump.read(f'{dst}/S12MSG{fn}.s12')[5] == ents_old[5] or 5 in ents
        print(f'S12MSG{fn}.s12: {len(ents)} entries replaced')
    print('OK' if ok else 'FIX')

if __name__ == '__main__':
    build()
