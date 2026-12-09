"""Options screen round buttons (20_shoki atlas): 実績 -> Achievements, 環境設定 -> Settings.
Each labelled button is rebuilt from the game's own blank button of the same state (sprites 33-36,
the ones the engine writes labels on, e.g. the Edit screen) plus text styled like the engine's labels:
EB Garamond size 20, dark outline, normal = (201,217,223), hover/pressed = white, pressed shifted 1 px
right/down, disabled = grey. Same text position for every state.
Input work/ui/20_shoki_en_base.png -> work/ui/20_shoki_en.png"""
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont
FONT = '/home/claude/fonts/eb-garamond-500.ttf'
W, H = 164, 116
BLANK = {'normal': (1792, 1276), 'hover': (1792, 1160), 'pressed': (1796, 116), 'disabled': (1128, 784)}
BTN = {'Achievements': {'normal': (492, 1560), 'hover': (656, 1560), 'pressed': (820, 1560), 'disabled': (984, 1560)},
       'Settings':     {'normal': (1148, 1444), 'hover': (1312, 1444), 'pressed': (1476, 1444), 'disabled': (1640, 1508)}}
STYLE = {'normal': ((201, 217, 223), 0), 'hover': ((255, 255, 255), 0), 'pressed': ((255, 255, 255), 1), 'disabled': ((138, 138, 138), 0)}
CX, CY, MAXW = 75, 54, 98     # label centre in the cell (where the original labels sit), usable width

def text_layers(text):
    S = 4; f = ImageFont.truetype(FONT, 19 * S)
    w = f.getlength(text) / S; sx = min(1.0, MAXW / w)          # condense if too wide, like the engine
    im = Image.new('L', (int(w * S) + 16 * S, 28 * S)); d = ImageDraw.Draw(im)
    d.text((8 * S, 15 * S + 4 * S), text, font=f, fill=255, anchor='ls')
    im = im.resize((max(1, int(im.width * sx / S)), 28), Image.LANCZOS)
    fill = np.asarray(im, np.float32) / 255
    ol = cv2.dilate(fill, np.ones((3, 3), np.uint8)); ol = np.clip(cv2.GaussianBlur(ol, (0, 0), 0.6) * 1.5, 0, 1)
    return fill, ol

def over(dst, layer, col, x, y):
    h, w = layer.shape; reg = dst[y:y + h, x:x + w]; A = layer[..., None]
    da = reg[..., 3:4] / 255; oa = A + da * (1 - A)
    reg[..., :3] = (np.array(col, np.float32) * A + reg[..., :3] * da * (1 - A)) / np.maximum(oa, 1e-6); reg[..., 3:4] = oa * 255

a = cv2.imread('work/ui/20_shoki_en_base.png', cv2.IMREAD_UNCHANGED)[..., [2, 1, 0, 3]].astype(np.float32)
src = a.copy()
for text, states in BTN.items():
    fill, ol = text_layers(text); h, w = fill.shape
    for st, (x, y) in states.items():
        bx, by = BLANK[st]
        cell = src[by:by + H, bx:bx + W].copy()
        col, d = STYLE[st]
        X = int(round(CX - w / 2)) + d; Y = int(round(CY - h / 2 - 1)) + d
        over(cell, ol, (16, 14, 12), X, Y); over(cell, fill, col, X, Y)
        a[y:y + H, x:x + W] = cell
out = np.clip(a, 0, 255).astype(np.uint8)
cv2.imwrite('work/ui/20_shoki_en.png', out[..., [2, 1, 0, 3]])
cells = [out[y:y + H, x:x + W] for t in BTN for (x, y) in BTN[t].values()]
c = np.vstack([np.hstack(cells[:4]), np.hstack(cells[4:])]).astype(np.float32); al = c[..., 3:4] / 255
cv2.imwrite('/tmp/opts.png', cv2.resize((c[..., [2, 1, 0]] * al + np.array([60, 60, 80]) * (1 - al)).astype(np.uint8), None, fx=2, fy=2, interpolation=cv2.INTER_NEAREST))
