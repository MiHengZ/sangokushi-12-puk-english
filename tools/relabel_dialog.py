"""Army composition screen graphics in English.
 Data/UI/40_strategy/dialog/40_dialog.LZP : 援軍要請 button (4 states) -> Call Reinforcements; facility / status tags (50x18);
                                            unit-type tags and stat tags (64x16)
 Data/UI/10_info/10_info.LZP              : 一括選択 / 一括解除 (two-line 60x30 buttons) -> Select All / Clear All
Buttons: lettering replaced on a clean face (textstyle.relabel_buttons: one profile + one text centre per size/state).
Tags: face rebuilt without the lettering, English lettered with the original's look.
Outputs out/dialog40.lzp, out/info10.lzp (+ previews in /tmp)"""
import sys, struct, numpy as np, cv2
sys.path.insert(0, 'tools'); import lzp, g1t, textstyle as T
from citytags import entries
S = '/mnt/user-data/uploads/San12WPK/Data/UI/'

def load(path):
    raw = open(path, 'rb').read(); o = lzp.decompress(raw)
    a, s = lzp.link_entries(o)[0]
    return raw, o, np.array(g1t.read_rgba(o[a:a + s], 0))

def save(raw, png_arr, out):
    import pack_ui
    from PIL import Image
    Image.fromarray(png_arr).save('/tmp/_atlas.png')
    open(out, 'wb').write(pack_ui.repack_lzp_atlas(raw, '/tmp/_atlas.png'))

def tag(a, box, text, cap):
    """opaque tag: clean face (columns interpolated across the lettering), English in the original's style"""
    x, y, w, h = box
    reg = a[y:y + h, x:x + w].copy()
    L = T.lum(reg); A = reg[..., 3]
    # face per row: low (bright lettering) or high (dark lettering) percentile of the interior; 2-px frame kept
    inner = L[:, 2:w - 2]
    face = reg.copy().astype(np.float32)
    for yy in range(h):
        row = reg[yy, 2:w - 2].astype(np.float32); lr = inner[yy]
        q = np.percentile(lr, 25); sel = lr <= q + 4
        face[yy, 2:w - 2] = np.median(row[sel], 0)
    face = face.astype(np.uint8)
    diff = np.abs(reg.astype(np.float32) - face.astype(np.float32))[..., :3].sum(-1)
    txt = diff > 60; txt[:, :3] = False; txt[:, w - 3:] = False
    Lr, Lf = T.lum(reg), T.lum(face)
    bright = (Lr - Lf)[txt].mean() > 0 if txt.any() else True
    core = txt & ((Lr - Lf > 40) if bright else (Lf - Lr > 40))
    if core.sum() < 5: core = txt
    prof = T.profile_on_base(reg, face, core)
    ys, xs = np.nonzero(core); cy = (ys.min() + ys.max() + 1) / 2 if len(ys) else h / 2
    b = a.copy(); b[y:y + h, x:x + w] = face
    g = T.glyphs(text, cap, w - 6, bold=0)
    return T.composite(b, T.layer(g, prof), x + w / 2, y + cy)

def preview(a, boxes, fn, k=3):
    cells = []
    for (x, y, w, h) in boxes:
        c = a[y:y + h, x:x + w].astype(np.float32); al = c[..., 3:4] / 255
        c = (c[..., :3] * al + np.array([40, 40, 40]) * (1 - al)).astype(np.uint8)
        cells.append(cv2.resize(c, None, fx=k, fy=k, interpolation=cv2.INTER_NEAREST))
    W = max(c.shape[1] for c in cells); out = []
    for c in cells:
        p = np.full((c.shape[0] + 6, W, 3), 25, np.uint8); p[3:3 + c.shape[0], :c.shape[1]] = c; out.append(p)
    cv2.imwrite(fn, np.vstack(out)[..., ::-1])

# ---------- 40_dialog
raw, o, a = load(S + '40_strategy/dialog/40_dialog.LZP')
E = entries(o)
box = lambda i: tuple(E[i][:4])
src = a.copy()
def btn_face(reg):
    """clean face: every interior column replaced by the median of the clean columns at both ends"""
    h, w = reg.shape[:2]; out = reg.copy().astype(np.float32)
    cl = np.median(reg[:, 8:14].astype(np.float32), 1); cr = np.median(reg[:, w - 14:w - 8].astype(np.float32), 1)
    for xx in range(8, w - 8):
        t = (xx - 8) / (w - 17); out[:, xx] = cl * (1 - t) + cr * t
    return out.astype(np.uint8)
from PIL import Image, ImageDraw, ImageFont
def btn_text(text, size, maxw):
    K = 4; f = ImageFont.truetype('/home/claude/fonts/eb-garamond-600.ttf', size * K)
    tw = f.getlength(text) / K; sx = min(1.0, maxw / tw)
    im = Image.new('L', (int(tw * K) + 16 * K, 30 * K)); ImageDraw.Draw(im).text((8 * K, 20 * K), text, font=f, fill=255, anchor='ls')
    im = im.resize((max(1, int(im.width * sx / K)), 30), Image.LANCZOS)
    fill = np.asarray(im, np.float32) / 255
    ol = np.clip(cv2.GaussianBlur(cv2.dilate(fill, np.ones((3, 3), np.uint8)), (0, 0), 0.7) * 1.3, 0, 1)
    return fill, ol
def over(dst, layer, col, x, y, k=1.0):
    h, w = layer.shape; reg = dst[y:y + h, x:x + w]; A = layer[..., None] * k
    da = reg[..., 3:4] / 255; oa = A + da * (1 - A)
    reg[..., :3] = (np.array(col, np.float32) * A + reg[..., :3] * da * (1 - A)) / np.maximum(oa, 1e-6); reg[..., 3:4] = oa * 255

def crisp(text, size, maxw):
    """sharp small lettering: exact spacing, vertical stems pushed to full strength, no glow; baseline = row 16"""
    K = 8; f = ImageFont.truetype('/home/claude/fonts/eb-garamond-600.ttf', size * K); tw = f.getlength(text)
    im = Image.new('L', (int(tw) + 8 * K, 24 * K)); ImageDraw.Draw(im).text((4 * K, 16 * K), text, font=f, fill=255, anchor='ls')
    b = im.getbbox(); im = im.crop((b[0], 0, b[2], 24 * K)); W = min(maxw, int(round(im.width / K)))
    m = np.asarray(im.resize((W, 24), Image.LANCZOS), np.float32) / 255
    m = m + .45 * (m - cv2.GaussianBlur(m, (0, 0), .8))
    return np.clip(m * 1.35, 0, 1)
def tag2(a, box, text, size=13, maxw=None, x0=0, keep=2, cx=None):
    """tag rebuilt without its lettering: each row filled with that row's background (RGBA median, so semi-transparent
    faces stay so) across the full width except a kept frame; lettering = light core + coloured glow"""
    x, y, w, h = box; x += x0; w -= x0
    reg = a[y:y + h, x:x + w].astype(np.float32); A = reg[..., 3]; L = T.lum(reg.astype(np.uint8))
    vis = A > 60
    lo = np.percentile(L[vis], 30); bgm = vis & (L <= lo + 8)
    bgc = np.median(reg[bgm], 0)
    hi = np.percentile(L[vis], 97); core = vis & (L >= hi - 25)
    corec = np.median(reg[core][:, :3], 0)
    mid = vis & (L > lo + 25) & (L < hi - 40)
    glowc = np.median(reg[mid][:, :3], 0) if mid.sum() > 3 else corec * 0.5
    face = reg.copy()
    for yy in range(h):
        rc = np.median(reg[yy][bgm[yy]], 0) if bgm[yy].sum() > 2 else bgc
        face[yy, keep:w - keep] = rc
        if keep == 0: face[yy, :] = rc
    fill = crisp(text, size, maxw or (w - 2 * keep - 4))[4:20]
    fh, fw = fill.shape; X = int(round((cx or w / 2) - fw / 2)); Y = int(round(h / 2 - fh / 2)) + 1
    gl = np.clip(cv2.GaussianBlur(cv2.dilate(fill, np.ones((3, 3), np.uint8)), (0, 0), 1.0) * 1.4, 0, 1)
    big = np.zeros((h + 40, w + 40, 4), np.float32); big[20:20 + h, 20:20 + w] = face
    over(big, gl, glowc, X + 20, Y + 20, 0.3); over(big, fill, corec, X + 20, Y + 20)
    out = a.copy(); out[y:y + h, x:x + w] = np.clip(big[20:20 + h, 20:20 + w], 0, 255).astype(np.uint8)
    return out
fill, ol = btn_text('Call Reinforcements', 19, 146)
af = a.astype(np.float32)
STY = {133: ((58, 44, 34), (236, 228, 214)), 134: ((58, 44, 34), (236, 228, 214)), 135: ((40, 52, 12), (230, 245, 190)), 136: ((92, 92, 92), (150, 150, 150))}
for i, (col, olc) in STY.items():
    x, y, w, h = box(i)
    cell = btn_face(a[y:y + h, x:x + w]).astype(np.float32)
    fh, fw = fill.shape; X = int(round(w / 2 - fw / 2)); Y = int(round(h / 2 - fh / 2)) + 1
    over(cell, ol, olc, X, Y, 0.55); over(cell, fill, col, X, Y)
    af[y:y + h, x:x + w] = cell
a = np.clip(af, 0, 255).astype(np.uint8)
TAGS = {85: 'Market', 86: 'Farm', 87: 'Barracks', 88: 'Workshop', 89: 'Plot Office', 90: 'Academy', 91: 'Recruiting', 92: 'Patrol',
        79: 'Alliance', 80: 'Target', 81: 'Truce', 82: 'Coalition', 83: 'Target', 84: 'Coalition', 93: 'Gratitude', 94: 'Discontent', 95: 'Delegate'}
for i, t in TAGS.items(): a = tag2(a, box(i), t, 13, keep=0)
# stat and unit-type tags (64x16): one clean blank for all, whole original icon, sharp lettering without glow
def blank64():
    x, y, w, h = box(111); b = src[y:y + h, x:x + w].astype(np.float32).copy()
    cl = np.median(b[:, 26:58], 1); b[:, 4:26] = cl[:, None]; return b
STAT = {107: 'WAR', 108: 'LDR', 109: 'INT', 110: 'POL', 111: 'Gold'}
UNIT = {104: 'Spearmen', 105: 'Cavalry', 106: 'Archers'}
def put_text(b, m, x, base, col):
    y0 = base - 16; m2 = m[max(0, -y0):][:16 - max(0, y0)]; yy = max(0, y0); m2 = m2[:16 - yy]
    sh = cv2.GaussianBlur(cv2.dilate(m2, np.ones((3, 3), np.uint8)), (0, 0), .6)
    reg = b[yy:yy + m2.shape[0], x:x + m2.shape[1], :3]
    reg *= (1 - .45 * sh[..., None]); reg[:] = reg * (1 - m2[..., None]) + np.array(col, np.float32) * m2[..., None]
GOLD, CREAM = (222, 190, 120), (244, 238, 226)
for i, t in {**STAT, **UNIT}.items():
    x, y, w, h = box(i); b = blank64()
    if i in STAT:                                       # the value is printed from x 48 (53 for Gold)
        m = crisp(t, 15, 40); put_text(b, m, (47 if i != 111 else 45) - m.shape[1], 13, GOLD)
    else:
        o_ = src[y:y + h, x:x + w].astype(np.float32); d = np.abs(o_ - b)[..., :3].max(-1)
        k = np.clip((d - 14) / 60, 0, 1)[1:15, 8:25]; b[1:15, 2:19, :3] = b[1:15, 2:19, :3] * (1 - k[..., None]) + o_[1:15, 8:25, :3] * k[..., None]
        m = crisp(t, 13, 42); X = 19 + (43 - m.shape[1]) // 2; put_text(b, m, X, 12, CREAM)
    a[y:y + h, x:x + w] = np.clip(b, 0, 255).astype(np.uint8)
preview(a, [box(i) for i in (133, 134, 135, 136)] + [box(i) for i in list(TAGS) + list(STAT) + list(UNIT)], '/tmp/prev_dialog.png')
# city Assign map: skill tags under the building plates (32x16) -> 46x16 English tags in the free rows at the bottom of the atlas
from citytags import set_entry
SK = ['Commerce', 'Farming', 'Renown', 'Morale', 'Drill', 'Collect', 'Contacts', 'Vigilance', 'Repair', 'Eloquence', 'Champion', 'Duelist',
      'Swiftness', 'Long Shot', 'Siege', 'Siegecraft', 'Calm', 'Strategist', 'Schemer']
assert a[464:, :, 3].max() == 0
def skilltag(i, text):
    """i: original sprite; its frame and row colours stretched to 46 px, lettering in the original's text colour"""
    x, y, w, h = box(i); r = src[y:y + h, x:x + w].astype(np.float32); TW = 46
    f = np.zeros((h, TW, 4), np.float32); f[:, :2] = r[:, :2]; f[:, -2:] = r[:, -2:]
    grp = range(41, 60) if 41 <= i <= 59 else range(60, 79)          # one clean face per state, from all 19 tags
    al = np.concatenate([src[box(j)[1]:box(j)[1] + h, box(j)[0] + 2:box(j)[0] + 30] for j in grp], 1).astype(np.float32)
    for yy in range(h):
        L = T.lum(al[yy].astype(np.uint8)); f[yy, 2:-2] = np.median(al[yy][L <= np.percentile(L, 25)], 0)
    if text == '--': f[:, 2:-2] = f[:, 2:3]; f[7:9, 18:28] = r[7, 9]; return f
    L = T.lum(r.astype(np.uint8)); col = np.median(r[L >= np.percentile(L, 97)][:, :3], 0)
    K = 8; size = 13.0
    while True:
        ft = ImageFont.truetype('/home/claude/fonts/eb-garamond-600.ttf', int(size * K)); tw = ft.getlength(text) / K
        if tw <= 42 or size <= 11.5: break
        size -= 0.25
    im = Image.new('L', (int(tw * K) + 4 * K, h * K)); ImageDraw.Draw(im).text((2 * K, int(12.0 * K)), text, font=ft, fill=255, anchor='ls')
    nw = int(round(min(tw, 42))) + 4; g = np.asarray(im.resize((nw, h), Image.LANCZOS), np.float32) / 255
    g = np.clip(g * 1.25, 0, 1)
    big = np.zeros((h, TW + 40, 4), np.float32); big[:, 20:20 + TW] = f; X = 20 + int(round((TW - nw) / 2))
    over(big, g, col, X, 0); return big[:, 20:20 + TW]
NEW = {}
for k, i in enumerate(range(40, 79)):
    t = '--' if i == 40 else SK[(i - 41) % 19]
    c = skilltag(i, t); X, Y = 2 + 51 * (k % 20), 465 + 17 * (k // 20)
    a[Y:Y + 16, X:X + 46] = np.clip(c, 0, 255).astype(np.uint8); NEW[i] = (X, Y, 46, 16)
preview(a, [NEW[i] for i in NEW], '/tmp/w/prev_skill.png', 4)
o2 = bytearray(o); g_, s_ = lzp.link_entries(o2)[0]
for i, b in NEW.items(): e_ = list(E[i]); e_[:4] = b; set_entry(o2, i, e_)
o2[g_:g_ + s_] = g1t.write_rgba(bytes(o2[g_:g_ + s_]), a)
c_ = lzp.compress(bytes(o2)); assert lzp.decompress(c_) == bytes(o2); open('out/dialog40.lzp', 'wb').write(c_)

# ---------- 10_info: 一括選択 / 一括解除
raw, o, a = load(S + '10_info/10_info.LZP')
E = entries(o)
sel = [i for i, e in enumerate(E) if e[2] == 60 and e[3] in (30, 32)]
print('info 60-wide sprites', [(i, E[i][:4]) for i in sel])
# Select All: 10 light, 9 mid, 11 green, 12 grey; Clear All: 14 light, 13 mid, 15 green, 16 grey; blanks 18 light, 17 mid, 19 green
BL = {'light': 18, 'mid': 17, 'green': 19}
ITEMS = {'Select\nAll': {'light': 10, 'mid': 9, 'green': 11, 'grey': 12}, 'Clear\nAll': {'light': 14, 'mid': 13, 'green': 15, 'grey': 16}}
COL = {'light': ((70, 28, 28), (245, 240, 230)), 'mid': ((70, 28, 28), (235, 230, 220)), 'green': ((50, 40, 10), (230, 245, 190)), 'grey': ((60, 60, 60), (150, 150, 150))}
def two_lines(text, size):
    K = 4; f = ImageFont.truetype('/home/claude/fonts/eb-garamond-600.ttf', size * K)
    l1, l2 = text.split('\n'); W = int(max(f.getlength(l1), f.getlength(l2))) + 8 * K; H = 34 * K
    im = Image.new('L', (W, H)); d = ImageDraw.Draw(im)
    d.text((W // 2, 15 * K), l1, font=f, fill=255, anchor='ms'); d.text((W // 2, 28 * K), l2, font=f, fill=255, anchor='ms')
    im = im.resize((W // K, 34), Image.LANCZOS); fill = np.asarray(im, np.float32) / 255
    ol = np.clip(cv2.GaussianBlur(cv2.dilate(fill, np.ones((3, 3), np.uint8)), (0, 0), 0.7) * 1.3, 0, 1)
    return fill, ol
af = a.astype(np.float32); boxes = []
for text, states in ITEMS.items():
    fill, ol = two_lines(text, 13)
    for st, i in states.items():
        x, y, w, h = E[i][:4]
        if st in BL:
            bx, by = E[BL[st]][:2]; cell = a[by:by + h, bx:bx + w].astype(np.float32)
        else:
            reg = a[y:y + h, x:x + w]; cell = reg.copy().astype(np.float32)
            cl = np.median(reg[:, 3:6].astype(np.float32), 1); cr = np.median(reg[:, w - 6:w - 3].astype(np.float32), 1)
            for xx in range(4, w - 4):
                t = (xx - 4) / (w - 9); cell[:, xx] = cl * (1 - t) + cr * t
        col, olc = COL[st]
        fh, fw = fill.shape; X = int(round(w / 2 - fw / 2)); Y = int(round(h / 2 - fh / 2))
        over(cell, ol, olc, X, Y, 0.5); over(cell, fill, col, X, Y)
        af[y:y + h, x:x + w] = cell; boxes.append((x, y, w, h))
a = np.clip(af, 0, 255).astype(np.uint8)
preview(a, boxes, '/tmp/prev_info.png', 4)
save(raw, a, 'out/info10.lzp')

# ---------- resfiles_24_pk #53 (PK diplomacy panel atlas): 要請不可 tag -> Unavailable
P53 = '/mnt/user-data/uploads/Claude Projects/RTK12/extract/resfiles_24_pk/00053.lzp'
raw, o, a = load(P53)
E = entries(o)
a = tag2(a, tuple(E[28][:4]), 'Unavailable', 13, keep=1)
def words(a, box, text, size, col, glow=(0, 0, 0), k=.5):
    """transparent sprite area: cleared, then lettered (centred)"""
    x, y, w, h = box; c = np.zeros((h, w, 4), np.float32); m = crisp(text, size, w - 1)[2:22]
    X = (w - m.shape[1]) // 2; Y = int(round((h - 20) / 2)) - 1
    big = np.zeros((h + 40, w + 40, 4), np.float32)
    gl = np.clip(cv2.GaussianBlur(cv2.dilate(np.pad(m, 3), np.ones((3, 3), np.uint8)), (0, 0), 1.0) * 1.2, 0, 1)
    over(big, gl, glow, X + 17, Y + 17, k); over(big, m, col, X + 20, Y + 20)
    a[y:y + h, x:x + w] = np.clip(big[20:20 + h, 20:20 + w], 0, 255).astype(np.uint8)
for i, t in ((2, 'High'), (3, 'Low')): words(a, tuple(E[i][:4]), t, 13, (190, 190, 188))
preview(a, [tuple(E[i][:4]) for i in (28, 2, 3)], '/tmp/prev_pk53.png', 5)
save(raw, a, 'out/pk53.lzp')

# ---------- resfiles_24_pk #55 (promoted officer info / training results): radar chart labels, Success
raw, o, a = load(P53.replace('00053', '00055'))
E = entries(o); GOLD = (222, 190, 120)
for bx, t in (((95, 0, 50, 19), 'LDR'), ((0, 88, 41, 22), 'POL'), ((200, 88, 40, 22), 'WAR'), ((95, 179, 50, 21), 'INT')): words(a, bx, t, 15, GOLD)
words(a, tuple(E[4][:4]), 'Success', 14, (225, 250, 255), (20, 120, 200), .9)
preview(a, [(0, 0, 456, 200)], '/tmp/prev_pk55.png', 3)
save(raw, a, 'out/pk55.lzp')
