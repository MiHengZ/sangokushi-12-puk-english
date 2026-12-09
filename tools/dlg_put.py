"""put.py FN FILE [old]: lines 'n english' -> tr/dialogue.tsv"""
import sys,json,re,os; sys.path.insert(0,'tools')
fn,f=sys.argv[1:3]; old=len(sys.argv)>3
wl=json.load(open(f'work/wl_{fn}{"_old" if old else ""}.json'))
D={}
if os.path.exists('tr/dialogue.tsv'):
    for l in open('tr/dialogue.tsv',encoding='utf-8'):
        k,e=l.rstrip('\n').split('\t'); D[k]=e
n0=len(D); bad=0
for l in open(f,encoding='utf-8'):
    l=l.rstrip('\n')
    if not l.strip(): continue
    n,e=l.split(' ',1); k=wl[int(n)][0]
    if old:
        k=re.sub(r'^(?:>%\d|%\d|&\{V1\}30|&?\{V1\}[=>]%\d)+','',k)
        m={}; k=re.sub(r'\{V(\d+)\}',lambda x:'{V%d}'%m.setdefault(x[1],len(m)+1),k)
    e=re.sub(r'V(\d+)',r'{V\1}',e) if '{V' not in e else e
    e=re.sub(r'(?<!\{)\bV(\d+)',r'{V\1}',e)
    e=e.translate({0x2019:"'",0x201c:'"',0x201d:'"',0x2014:'-',0x2026:'...'})
    if fn=='04':
        LB=LB if 'LB' in globals() else json.load(open('work/l04.json'))
        ids=dict((int(x),x) for x in re.findall(r'\{1c\}\[\{1c\}I(\d{8})',k)); got=set()
        def ln(m):
            i=int(m[1]); got.add(i)
            if i not in ids: print('LINK?',n,i); return m[0]
            return '{1c}[{1c}I%s%s{1c}]'%(ids[i],m[2][1:] if m[2] else LB[str(i)])
        e=re.sub(r'<(\d+)(:[^>]*)?>',ln,e)
        if set(ids)-got: print('NOLINK',n,set(ids)-got)
    kv=set(re.findall(r'\{V\d+\}',k)); ev=set(re.findall(r'\{V\d+\}',e))
    if ev-kv or len(kv-ev)>0: print('VARS',n,k,'=>',e); bad+=1
    if ev-kv: continue
    if any(ord(c)>126 for c in e): print('CHAR',n,e); continue
    D[k]=e
open('tr/dialogue.tsv','w',encoding='utf-8').write(''.join(f'{k}\t{e}\n' for k,e in D.items()))
print('added',len(D)-n0,'total',len(D),'warn',bad)
