"""Koei LS11 container: 'LS11'+12 pad, 256-byte dictionary, entries (BE: csize, usize, offset) until 0."""
import struct

class Bits:
    def __init__(s, d, p): s.d = d; s.p = p * 8
    def bit(s):
        b = (s.d[s.p >> 3] >> (7 - (s.p & 7))) & 1; s.p += 1; return b
    def bits(s, n):
        v = 0
        for _ in range(n): v = (v << 1) | s.bit()
        return v
    def code(s):
        n = 0
        while s.bit(): n += 1
        n += 1
        return (1 << n) - 2 + s.bits(n)

def entries(d):
    assert d[:4] == b'LS11'
    out = []; p = 0x110
    while True:
        cs, us, off = struct.unpack_from('>III', d, p); p += 12
        if cs == 0: break
        out.append((cs, us, off))
    return out

def decode_entry(d, cs, us, off):
    dic = d[0x10:0x110]
    if cs == us: return bytes(d[off:off + us])
    b = Bits(d, off); o = bytearray()
    while len(o) < us:
        c = b.code()
        if c < 256: o.append(dic[c])
        else:
            back = c - 256; ln = b.code() + 3
            for _ in range(ln): o.append(o[-back])
    return bytes(o[:us])

def unpack(d):
    return [decode_entry(d, *e) for e in entries(d)]
