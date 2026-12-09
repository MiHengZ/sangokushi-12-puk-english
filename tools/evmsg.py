"""S12MSG05 (events / scenario dialogue) tokenizer and template format.

Byte grammar (reverse-engineered):
  02 96 .. 78        colour/ruby tag ('x' terminated): 02 96 31 78 person on, 02 96 36 78 place on,
                     02 96 32 35 78 ruby-reading on, 02 96 30 78 colour off
  02 T A             variable insert (T type, A one byte argument), e.g. 02 0b 32 = officer name
  01 43 lo hi        speech-style fragment #(hi<<8|lo) from S12MSG00 (personality-dependent wording)
  05 05 04 <cond> TEXT 05 05 05   conditional variant; <cond> = one 02-code + following ASCII bytes;
                     variants repeat, then the default text, then 05 05 05
  text               Shift-JIS, half-width kana (hiragana), 0a newline, 1b 4b / 1b 48 kana switches

English template (what tr/msg_events.tsv holds, one row per variant part):
  {N:Liu Bei}  person colour tag      {P:Chang'an} place colour tag   {C3:...} other colour class 3
  {V1} {V2}    variable inserts of this part, numbered in their original order
  |            forced line break (otherwise word-wrapped)
"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__)); from quotes import oq
import re, struct, sys, os
sys.path.insert(0, os.path.dirname(__file__))
import msgdump

NOARG = {0x82, 0x83, 0x84, 0x85, 0x86, 0x8c, 0x8d, 0x8f, 0xca, 0xcc}   # insert codes with no argument byte (unless 04 = condition)

def tokens(b):
    """-> list of ('t', bytes) text / ('c', bytes) code / ('s', bytes) structure"""
    out = []; i = 0; n = len(b)
    def text(x):
        if out and out[-1][0] == 't': out[-1] = ('t', out[-1][1] + x)
        else: out.append(('t', x))
    while i < n:
        c = b[i]
        if c == 0x02:
            if i + 1 < n and b[i + 1] == 0x96:
                j = b.index(b'x', i + 2) + 1
            elif i + 1 < n and b[i + 1] in NOARG and (i + 2 >= n or b[i + 2] != 0x04):
                j = i + 2
            else:
                j = i + 3
            out.append(('c', b[i:j])); i = j
        elif c == 0x01 and i + 1 < n and b[i + 1] == 0x43:
            out.append(('c', b[i:i + 4])); i += 4
        elif c in (0x04, 0x05):
            out.append(('s', b[i:i + 1])); i += 1
        elif c == 0x1b:
            text(b[i:i + 2]); i += 2
        elif (0x81 <= c <= 0x9f or 0xe0 <= c <= 0xfc):
            text(b[i:i + 2]); i += 2
        elif 0xa1 <= c <= 0xdf or c == 0x0a or c == 0x20:
            text(b[i:i + 1]); i += 1
        else:
            out.append(('c', b[i:i + 1])); i += 1
    return out

def parts(b):
    """split an entry into [(head, body_tokens, tail)]: head/tail are raw structure bytes kept as they are"""
    b = b.rstrip(b'\x05')
    res = []; i = 0
    if b.startswith(b'\x05\x05\x04'):
        while b.startswith(b'\x05\x05\x04', i):
            # cond: one 02-code (+ ASCII bytes)
            j = i + 3
            assert b[j] == 0x02, b[i:i + 12].hex()
            T = b[j + 1]
            if T == 0x96: j = b.index(b'x', j + 2) + 1
            elif T >= 0xce and b[j + 2] == 0x02:          # relation between two inserts: 02 T (02 X [arg])*
                j += 2
                while b[j] == 0x02:
                    j += 2
                    if 0x30 <= b[j] <= 0x3f: j += 1
            elif T in NOARG and b[j + 2] != 0x04: j += 2
            else: j += 3
            while j < len(b) and 0x30 <= b[j] <= 0x3d: j += 1
            k = b.index(b'\x05\x05\x05', j)
            res.append((b[i:j], tokens(b[j:k]), b'\x05\x05\x05'))
            i = k + 3
            while b.startswith(b'\x05\x05\x05', i) or (b.startswith(b'\x05\x05', i) and not b.startswith(b'\x05\x05\x04', i)):
                # extra padding between variants
                if b.startswith(b'\x05\x05\x04', i): break
                res[-1] = (res[-1][0], res[-1][1], res[-1][2] + b[i:i + 1]); i += 1
    res.append((b'', tokens(b[i:]), b''))
    return res

def split_prefix(toks):
    """leading inline condition ({04}=n ... ) that must stay in front of the text: -> (prefix_toks, rest)"""
    k = 0
    while k < len(toks) and toks[k][0] != 't' and toks[k][1][:2] not in (b'\x02\x96', b'\x01\x43'):
        k += 1
    head = toks[:k]
    last = max([j for j, (_, x) in enumerate(head) if x == b'\x04'], default=-1)
    if last < 0: return [], toks
    j = last + 1
    while j < len(toks) and toks[j][0] == 'c' and len(toks[j][1]) == 1 and 0x30 <= toks[j][1][0] <= 0x3d: j += 1
    return toks[:j], toks[j:]

def kana(b):
    return msgdump.jp(b)

def jp_template(toks):
    """readable Japanese with the same tags the English template uses"""
    s = ''; v = 0; ruby = False
    for k, x in toks:
        if k == 't':
            if not ruby: s += kana(x).replace('\\n', '|').replace('\n', '|')
        elif x[:2] == b'\x02\x96':
            tag = x[2:-1]
            if tag == b'0':
                if ruby: ruby = False
                else: s += '}'
            elif tag == b'1': s += '{N:'
            elif tag == b'6': s += '{P:'
            elif tag.startswith(b'2') and tag != b'20': ruby = True
            else: s += '{C' + tag.decode('latin1') + ':'
        elif x[:2] == b'\x01\x43':
            s += '〔%d〕' % (x[2] | x[3] << 8)
        elif x[0] == 0x02:
            v += 1; s += '{V%d}' % v
        else:
            s += '{%s}' % x.hex()
    return s

def codes(toks):
    return [x for k, x in toks if k == 'c' and x[0] == 0x02 and x[1] != 0x96]

def encode(en, toks):
    """English template -> bytes (no wrapping)"""
    vs = codes(toks)
    def rep(m):
        t = m.group(0)
        if t.startswith('{N:'): return '\x02\x961x' + t[3:-1] + '\x02\x960x'
        if t.startswith('{P:'): return '\x02\x966x' + t[3:-1] + '\x02\x960x'
        if t.startswith('{C'):
            k, body = t[2:-1].split(':', 1); return '\x02\x96' + k + 'x' + body + '\x02\x960x'
        if t.startswith('{V'): return vs[int(t[2:-1]) - 1].decode('latin1')
        if re.fullmatch(r'\{[0-9a-f]{2}\}', t): return chr(int(t[1:3], 16))
        raise ValueError(t)
    en = oq(en)
    s = re.sub(r'\{[NP]:[^{}]*\}|\{C[0-9a-z]+:[^{}]*\}|\{V\d+\}|\{[0-9a-f]{2}\}', rep, en)
    assert all(ord(ch) < 256 for ch in s), en
    return s.encode('latin1')

if __name__ == '__main__':
    E = msgdump.read('/mnt/user-data/uploads/San12WPK/PK/Msg/S12MSG05.s12')
    bad = 0
    for i, e in enumerate(E):
        P = parts(e)
        rebuilt = b''.join(h + b''.join(x for _, x in t) + tl for h, t, tl in P)
        if rebuilt != e.rstrip(b'\x05') and rebuilt.rstrip(b'\x05') != e.rstrip(b'\x05'):
            bad += 1
            if bad < 5: print('MISMATCH', i, e[:80].hex(' '), '\n        ', rebuilt[:80].hex(' '))
    print('entries', len(E), 'mismatch', bad)
