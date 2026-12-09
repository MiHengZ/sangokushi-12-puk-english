import sys,json,collections;sys.path.insert(0,'tools');import names as N
R=json.load(open('work/roster0.json')); P=json.load(open('work/people292.json'))
persons={}
def add(src,i,F,G,A,k):
    if not (F or G): return
    key=(N.real(F),N.real(G),k)
    p=persons.setdefault(key,{'F':F,'G':G,'A':A,'kana':k,'refs':[]})
    if A and not p['A']: p['A']=A
    p['refs'].append(f'{src}{i}')
for r in R: add('M',r[0],r[2],r[3],r[4],r[5])
for p in P: add('T',p[0],p[1],p[2],p[4],p[3])
old={(r['fam'],r['giv']):r for r in json.load(open('work/names_reviewed.json'))}
S8={}
for q in json.load(open('work/rtk8r_names.json')):
    S8.setdefault((''.join({'\ue04d':'媯'}.get(c,N.GAIJI.get(c,c)) for c in q['jf']),''.join(N.GAIJI.get(c,c) for c in q['jg'])),q)
rows=[]
for (f,g,k),p in persons.items():
    ef,eg,note,grp=N.english(p['F'],p['G'])
    ea=N.cap(p['A']) if p['A'] else ''
    o=old.get((f,g)) or (old.get(('媯',g)) if f=='\ue0d4'.replace('\ue0d4','□') else None)
    if o:
        ef,eg,note,grp=o['ef'],o['eg'],o['note'],o['grp']; ea=o['ea'] or ea
    elif grp=='officer' and (f,g) in S8:
        q=S8[(f,g)]; ef,eg=q['ef'],q['eg']; note='RTK8R (new)'
    elif grp in ('sengoku','generic','special'):
        note=(note+'; ' if note else '')+'my romanization (new)'
    else:
        note=('Not in RTK8R; my romanization (new)'+('. '+note if note else ''))
    rows.append(dict(grp=grp,kanji=('媯' if f=='□' else f)+g,fam=f,giv=g,kana=k,az=N.real(p['A']),ef=ef,eg=eg,ea=ea,show=(ef+' '+eg).strip(),note=note,refs=p['refs']))
order={'special':0,'officer':1,'sengoku':2,'generic':3,'placeholder':4}
rows.sort(key=lambda r:(order[r['grp']],r['kana']))
json.dump(rows,open('work/names.json','w'),ensure_ascii=False,indent=0)
print(len(rows),collections.Counter(r['grp'] for r in rows))
