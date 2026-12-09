"""City trait / status tags (大都市, 農業, 商業, 学術, 通常, 分断, 医療): 44x20 in the original atlases.
English tags are TAGW wide: the frame is rebuilt at the new width (left/right ends kept, the face filled between
them), the lettering copies the look of the original kanji (textstyle profile), and each sprite-table entry
is pointed at the new image placed in unused atlas space."""
import struct, numpy as np
import textstyle as T

TAGW, TAGH = 66, 20

def blank(tag, W):
    """tag: 20x44 RGBA original -> W wide face with no lettering"""
    h, w = tag.shape[:2]
    out = np.zeros((h, W, 4), np.float32)
    out[:, :6] = tag[:, :6]; out[:, W - 6:] = tag[:, w - 6:]
    cl = tag[:, 5].astype(np.float32); cr = tag[:, w - 6].astype(np.float32)
    for x in range(6, W - 6):
        t = (x - 5) / (W - 11)
        out[:, x] = cl * (1 - t) + cr * t
    return out.astype(np.uint8)

def make(tag, text, W=TAGW, cap=8.6):
    """tag: a same-style original whose lettering leaves columns 5 and w-6 clean (a two-character one)"""
    tag = tag.copy()
    b44 = blank(tag, tag.shape[1])
    L = T.lum(tag); core = np.zeros(L.shape, bool); core[2:-2, 5:-5] = (L > 150)[2:-2, 5:-5]
    prof = T.profile_on_base(tag, b44, core)
    ys, xs = np.nonzero(core); cy = (ys.min() + ys.max() + 1) / 2
    base = blank(tag, W)
    canvas = np.zeros((TAGH + 8, W + 8, 4), np.uint8); canvas[4:-4, 4:-4] = base
    g = T.glyphs(text, cap, W - 12, bold=0)
    out = T.composite(canvas, T.layer(g, prof), 4 + W / 2, 4 + cy)
    return out[4:-4, 4:-4]

def entries(dec):
    n = struct.unpack_from('<I', dec, 0x0c)[0]
    return [list(struct.unpack_from('<6h', dec, 0x40 + 12 * i)) for i in range(n)]

def set_entry(dec, i, e):
    struct.pack_into('<6h', dec, 0x40 + 12 * i, *e)
