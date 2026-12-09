"""Battle unit pop-up atlas (BattleInfoWindow_PK) and camp / HQ pop-up atlas (resfiles_23_pk #77): every sprite redrawn in English
in a wider size; build_exe.py ('battle pop-ups') holds the matching window layout."""
from battle_common import *
L = [l.rstrip('\n').split('\t') for l in open('tr/data_master.tsv', encoding='utf-8')]
TAC = [r[2] for r in L if r[0] == 'tactic'][:81]
_t = [r for r in L if r[0] == 'tactic']; _d = [k for k, r in enumerate(_t) if r[1] == '自身の攻撃が上昇'][0]; DES = [r[2] for r in _t[_d:_d + 80]]
DESC = DES[:73] + [DES[178 - 124]] + DES[73:80]; assert len(DESC) == 81 and DESC[-1] == 'Raises own WAR and demolition', DESC[-1]
UNIT = [r[2] for r in L if r[0] == 'unit'][:18]
GD = {r[1]: r[2] for r in L if r[0] == 'stratagem'}
GDES = [GD[k] for k in ('一定時間、敵が秘策と戦法を使えなくなる', '一定時間、戦場全体に視界が広がる', '一定時間、全ての味方部隊が伏兵になる', '一定時間、味方の本陣と城門を強化し、陣を維持',
    '出陣中の味方主軍部隊に予備兵から兵力を配分', '全ての味方部隊を本陣に戻す', '一定時間、本陣内の敵部隊が出撃できなくなる', '一定時間、全ての味方部隊の戦闘力が上昇する', '一定時間、全ての敵部隊の機動力が低下する',
    '一定時間、全ての敵部隊が本陣に入れなくなる', '出陣中の敵主軍部隊の一部兵力を本陣に戻す', '一定時間、全ての味方部隊の破壊力が上昇する', '采配ポイントが、味方は増加し、敵は減少する', '全ての味方部隊と味方本陣の一部傷兵を回復する', '一定時間、機動力上昇、潰走部隊を攻撃で捕縛')]
SKILL = ['Champion', 'Duelist', 'Swiftness', 'Naval', 'Long Shot', 'Siege', 'Siegecraft', 'Calm', 'Strategist', 'Schemer']
GOLD, WHITE = (222, 190, 130), (245, 240, 232)
def wrap(t, w, size):
    out = ['']
    for q in t.split(' '):
        if tw((out[-1] + ' ' + q).strip(), size) > w: out.append(q)
        else: out[-1] = (out[-1] + ' ' + q).strip()
    return out
def tag_face(c, w):
    """h x w tag: frame columns kept, face = row colour without the lettering"""
    h, w0 = c.shape[:2]; out = np.zeros((h, w, 4), np.float32); mid = np.zeros((h, 4), np.float32)
    for y in range(h):
        r = c[y, 3:w0 - 3]; l = lum(r); mid[y] = np.median(r[l <= np.percentile(l, 30) + 2], 0) if 2 <= y < h - 2 else np.median(r, 0)
    out[:] = mid[:, None]; out[:, :3] = c[:, :3]; out[:, w - 3:] = c[:, w0 - 3:]
    out[2:-2, 2] = mid[2:-2] * .5 + c[2:-2, 2] * .5; return out
if __name__ == '__main__':
    A = Atlas(U + 'PK/Data/UI/50_battle/BattleInfoWindow_PK.LZP'); A.a[:] = 0; y = 0
    DW, PW, SW, TW = 248, 128, 52, 98
    order = [(124 + k, DESC[k]) for k in range(81)] + [(8 + k, GDES[k]) for k in range(15)]
    for n, (i, t) in enumerate(order):
        A.move(i, (n % 4 * DW, n // 4 * 32, DW, 32)); size = 13.5; ls = wrap(t, DW - 6, size)
        while len(ls) > 2: size -= .25; ls = wrap(t, DW - 6, size)
        assert size > 11.5, (t, size)
        c = np.zeros((32, DW, 4), np.float32); A.put(i, text(c, ls, size, WHITE, x=2, base=11.5 if len(ls) == 2 else 20, lead=15, maxw=DW - 4, ok=.75))
    y = 24 * 32; pf = tag_face(np.median(np.stack([A.get(43 + k) for k in range(81)]), 0), PW)
    for k in range(81):
        i = 43 + k; A.move(i, (k % 8 * PW, y + k // 8 * 16, PW, 16)); A.put(i, text(pf.copy(), TAC[k], 13, WHITE, cx=PW / 2, base=12, maxw=PW - 8, ok=.6))
    y += 11 * 16
    for k in range(20):
        i = 23 + k; A_ = A.get(i); f = tag_face(np.median(np.stack([A.get(23 + j) for j in range(k % 2, 20, 2)]), 0), SW)
        A.move(i, (k % 19 * SW, y + k // 19 * 16, SW, 16)); A.put(i, text(f, SKILL[k // 2], 11.5, WHITE if k % 2 == 0 else (110, 110, 110), cx=SW / 2, base=11.8, maxw=SW - 5, ok=.6))
    y += 32; names = UNIT + ['Spearmen', 'Cavalry', 'Archers']
    for k, t in enumerate(names):
        i = 205 + k; w = TW if k < 18 else 66; X, Yy = (k % 10 * TW, y + k // 10 * 16) if k < 18 else (8 * TW + (k - 18) * 66, y + 16)
        A.move(i, (X, Yy, w, 16)); A.put(i, text(np.zeros((16, w, 4), np.float32), t, 13, WHITE, x=1, base=12, maxw=w - 2))
    y += 32; X = 0; LAB = [('LDR', 28), ('WAR', 28), ('INT', 28), ('Attack', 42), ('Defense', 48), ('Demolition', 58), ('Command Cost', 84), ('Target', 42)]
    for i, (t, w) in enumerate(LAB):
        A.move(i, (X, y, w, 16)); X += w; A.put(i, text(np.zeros((16, w, 4), np.float32), t, 13, GOLD, x=1, base=12, maxw=w - 1))
    assert y + 16 <= 1024, y; A.save('out/binfo.lzp'); sheet(A, range(226), '/tmp/p_info.png')

    # camps / HQ
    C = Atlas(EXT + 'resfiles_23_pk/00077.lzp'); C.a[:] = 0; C.resize(512, 512); s = C.get
    def panel(c, w):
        h, w0 = c.shape[:2]; out = np.zeros((h, w, 4), np.float32); mid = np.zeros((h, 4), np.float32)
        for yy in range(h):
            r = c[yy, 12:w0 - 12]; l = lum(r); mid[yy] = np.median(r[np.abs(l - np.percentile(l, 40, method='nearest')) < 3], 0)
        q = np.median(mid[(28 if h > 70 else 29):h - 8], 0) if h < 70 else mid[h - 12]; mid[31 if h > 70 else 30:h - 7] = q
        out[:] = mid[:, None]; e = 7; out[:, :e] = c[:, :e]; out[:, w - e:] = c[:, w0 - e:]; return out
    HW = 352
    for k, t in enumerate(("Attackers' Headquarters", "Defenders' Headquarters")):
        o_ = s(15 + k); p = panel(o_, HW); box = np.median(o_[36:40, 70:98].reshape(-1, 4), 0)
        row = np.median(o_[31:45, 109:119], 1)
        for x0, lab in ((8, 'Troops'), (184, 'Wounded')):
            p[31:45, x0:x0 + 160] = box; text(p, lab, 14, GOLD, x=x0 + 3, base=43)
        text(p, t, 15.5, WHITE, x=36, base=22); C.move(15 + k, (0, 76 * k, HW, 76)); C.put(15 + k, p)
    for k, t in enumerate(('Spearman', 'Cavalry', 'Archer')):
        p = panel(s(17 + k), 240); text(p, 'Support Camp', 15.5, WHITE, x=36, base=22); text(p, t + ' Special Attack Up', 14, WHITE, x=9, base=45, maxw=224)
        C.move(17 + k, (240 * (k % 2), 152 + 60 * (k // 2), 240, 60)); C.put(17 + k, p)
    TAG = ['Attack/Defense Up', 'Mobility Up', 'Vision Up', 'Wounded Recovery', 'Poison Mist Damage', 'Sturdy Gate', 'Break Through Enemy', 'Spearman Camp', 'Cavalry Camp', 'Archer Camp', 'Train Physicians', 'Medical Facility', 'Drum Tower']
    pos = [(352, 16 * k) for k in range(9)] + [(240 + 112 * (k % 2), 212 + 16 * (k // 2)) for k in range(6)] + [(112 * (k % 4), 272 + 16 * (k // 4)) for k in range(11)]
    for k in range(26):
        f = tag_face(np.median(np.stack([s(20 + j) for j in range(k % 2, 26, 2)]), 0), 112)
        C.move(20 + k, pos[k] + (112, 16)); C.put(20 + k, text(f, TAG[k // 2], 12.5, WHITE if k % 2 == 0 else (110, 110, 110), cx=56, base=12, maxw=104, ok=.6))
    y = 330
    for i in (0, 1):
        c = np.zeros((24, 128, 4), np.float32); c[:, :24] = s(i)[:, :24]; C.move(i, (128 * i, y, 128, 24)); C.put(i, text(c, 'Tactics Camp', 15, WHITE, x=28, base=17))
    X = 256
    for i, t, w, col in ((2, 'Line', 28, GOLD), (3, 'Wounded', 54, GOLD), (5, 'Unit Type', 58, GOLD), (6, 'Troops', 44, GOLD)):
        C.move(i, (X, y, w, 16)); X += w; C.put(i, text(np.zeros((16, w, 4), np.float32), t, 13, col, x=1, base=12, maxw=w - 1))
    C.move(4, (256, y + 16, 124, 16)); C.put(4, text(np.zeros((16, 124, 4), np.float32), 'See Through Camps', 13.5, (240, 84, 60), cx=62, base=12, maxw=122))
    for k in range(7, 15): C.move(k, (24 * (k - 7), y + 32, 24, 24)); C.put(k, s(k))
    C.save('out/camp77.lzp'); sheet(C, range(46), '/tmp/p_camp.png', k=2)
