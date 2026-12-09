import sys,struct,json,os;sys.path.insert(0,os.path.dirname(__file__));import scen
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from quotes import oq
m=json.load(open('out/font_meta.json'));W=m['widths']['20'];C=m['cwidths']['20']
w=lambda s,T=W: sum(T[ord(c)-32] for c in s)
def wrap(t,maxw=430):
    out=[];line=''
    for word in t.split(' '):
        c=(line+' '+word) if line else word
        if w(c)<=maxw: line=c
        else: out.append(line); line=word
    out.append(line); return '\n'.join(out)
rows=[l.rstrip('\n').split('\t') for l in open('tr/scenarios.tsv',encoding='utf-8') if l.strip()]
os.makedirs('out/PK/Scenario',exist_ok=True); ok=True
for num,title,desc in rows:
    d=bytearray(open(f'work/scen/Scenario{num}.dat','rb').read())
    o=struct.unpack_from('<2I',d,12); s=bytearray(scen.crypt(d[o[0]:o[1]]))
    tb=oq(title).encode('ascii'); db=oq(wrap(desc)).encode('ascii')
    tw=w(title,C)-len(title)
    lines=db.count(b'\n')+1
    flag='' if len(tb)<=20 and len(db)<=448 and lines<=10 and tw<=104 else '  <-- PROBLEM'
    if flag: ok=False
    print(f'{num:>2} {title:20s} t={len(tb)} tw={tw} d={len(db)} lines={lines}{flag}')
    s[4:0x19]=tb.ljust(0x15,b'\0'); s[0x19:0x1dc]=db.ljust(0x1dc-0x19,b'\0')
    d[o[0]:o[1]]=scen.crypt(bytes(s))
    open(f'out/PK/Scenario/Scenario{num}.dat','wb').write(d)
print('OK' if ok else 'FIX')
