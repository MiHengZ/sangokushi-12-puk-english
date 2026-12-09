import sys,json; sys.path[:0]=['tools','work/scratch']
import dlg,todo,csv,os
have=set()
if os.path.exists('tr/dialogue.tsv'):
    have={l.split('\t')[0] for l in open('tr/dialogue.tsv',encoding='utf-8')}
for fn in ('01','02','04','03'):
    d,full=todo.done(fn); seen={}; 
    for i,k,t in dlg.walk(fn) if fn!='00' else []:
        if i in full or (i,k) in d: continue
        for tx,s in dlg.segments(t):
            if tx and dlg.JP.search(s):
                q=dlg.key(s)[0]
                if dlg.JP.search(q): seen.setdefault(q,[]).append(i)
    L=[[q,v] for q,v in seen.items()]; json.dump(L,open(f'work/wl_{fn}.json','w'),ensure_ascii=False)
    print(fn,len(L),sum(len(q) for q,_ in L),'todo',sum(q not in have for q in seen))
    open(f'work/u_{fn}.txt','w').write('\n'.join(f'{n}@{v[0]} {q}' for n,(q,v) in enumerate(L)))
    open(f'work/t_{fn}.txt','w').write('\n'.join(f'{n} {q}' for n,(q,v) in enumerate(L) if q not in have))
