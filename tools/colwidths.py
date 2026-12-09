"""Column widths for the game's list screens (tables found by tools/cols.py -> work/cols.json).
Each entity has one property catalogue; every list tab shows a subset, so one width per property.
New width = max(original, English header width + 4) -- the list already adds ~20 px between columns, with content-driven overrides.
Writes tr/col_widths.tsv (va, catalogue, jp, en, old, new); build_exe.py applies the 'new' column."""
import json
m=json.load(open('out/font_meta.json')); W=m['widths']['20']
tw=lambda s: sum(W[ord(c)-32] if 32<=ord(c)<127 else 20 for c in s)
lists=json.load(open('work/cols.json'))
SKILLGRID=set('商才 耕作 名士 兵心 練兵 収集 人脈 監視 補修 弁舌 豪傑 一騎 神速 水練 遠射 攻城 兵器 冷静 軍師 鬼謀 求賢 離間 収奪 用衆 縮地 占糧 絶道 折衝 封印 求財 無策 遠望 伏兵 空城 援兵 帰陣 禁出 鼓舞 連環 禁帰 毒泉 名工 烏合 忘技 封都 偽報 穴攻 治癒 捕縛'.split())
# content-driven minimums (English values are longer than the headers)
CONTENT={'武将':130,'官爵':300,'兵科':120,'戦法':180,'勢力':110,'君主':110,'軍団':120,'所在':100,'所属':100,'都市':100,'太守':110,
 '命令':120,'目標':110,'名品':210,'種類':120,'効果':100,'修得特技':120,'所有武将':110,'所有勢力':110,'所在都市':100,'状態':100,
 '施設':100,'特徴':150,'施設種類':130,'秘策':140,'技法':150,'都市技術':170,'技術':170,'異民族':100,'系統':80,'待遇':90,'身分':80}
TEXT40={(156,'系統'),(156,'兵科'),(156,'所属'),(156,'待遇'),(156,'身分'),(123,'種類'),(156,'勢力')}
SKILLS=set('商才 耕作 名士 兵心 練兵 収集 人脈 監視 補修 弁舌 豪傑 一騎 神速 水練 遠射 攻城 兵器 冷静 軍師 鬼謀'.split())
# grid tabs (skills, stratagems): one column per header, laid out so the gaps between the header words are even.
# The game counts widths in 10 px units and puts 10 px between columns; headers and marks are centred in their column.
import sys,struct; sys.path.insert(0,'tools'); import pe
_e=pe.PE('work/San12WPK_unpacked.exe')
OFF=0x1ee0900; X0,R=330,1870
def tablist(va):
    o=_e.va2o(va); l=[]
    while (v:=struct.unpack_from('<i',_e.d,o)[0])!=-1: l.append(v); o+=4
    return l[1:]
GRIDTABS=[list(range(116,136)), tablist(0x1e86544), tablist(0x1e86574), tablist(0x1e865a4)]
bycat={int(x['va'],16):x for x in lists[156]} if False else None
GRIDW={}
def layout(idx):
    ens=[next(x for c in lists for x in c if int(x['va'],16)==OFF+40*i)['en'] for i in idx]
    tws=[tw(t) for t in ens]
    sep=min(30,(R-X0-sum(tws))/len(tws))          # even space between header words (capped for short tabs)
    t=X0+min(sep/2,1 if sep<20 else sep/2); b=X0
    for i,(en,w0) in zip(idx,zip(ens,tws)):
        c=t+w0/2; w=max(10,round((c-b)*2/10)*10)
        GRIDW[OFF+40*i]=w; b+=w+10; t+=w0+sep
for g in GRIDTABS: layout(g)
OVERRIDE={0x1ed9b08:120,0x1ed9cc0:120,0x1ed9978:190,0x1ed9c48:190,0x1eddb78:120,0x1ee0250:120,0x1ee5640:120,0x1ed7a90:150,0x1ed8170:90,0x1ed8658:100,0x1ed8058:100,0x1ede150:170,0x1ed8a40:130,0x1ededb0:130,0x1edee00:120,0x1edee50:120}   # Item Info: 'Famous Horse', 'Sure Retreat'
rows=[]
for n,c in enumerate(lists):
    for x in c:
        old=x['w']
        if old>2000 or n>=330 or not x['en'] or x['jp'] in ('VALID','番号','USER'): continue
        if int(x['va'],16) in GRIDW: new=GRIDW[int(x['va'],16)]
        elif x['jp'] in SKILLGRID: new=tw(x['en'])+6
        elif x['jp'] in ('読み','姓読み','名読み','字読み'): new=0
        else:
            cm=CONTENT.get(x['jp'],0) if (old>=60 or (n,x['jp']) in TEXT40) else 0
            new=max(old, tw(x['en'])+16, cm-10)
            new=(new+9)//10*10
        new=OVERRIDE.get(int(x['va'],16),new)
        rows.append((x['va'],n,x['jp'],x['en'],old,new))
with open('tr/col_widths.tsv','w',encoding='utf-8') as f:
    f.write('va\tcat\tjp\ten\told\tnew\n')
    for r in rows: f.write('\t'.join(map(str,r))+'\n')
print(len(rows),'columns,',sum(1 for r in rows if r[4]!=r[5]),'changed')
