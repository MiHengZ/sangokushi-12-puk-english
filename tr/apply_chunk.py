"""Append translations for worklist indices to tr/exe_strings.tsv. Input: python file defining T = {index: english}."""
import json,sys,os
wl=json.load(open('work/worklist.json',encoding='utf-8'))
ns={}; exec(open(sys.argv[1],encoding='utf-8').read(),ns); T=ns['T']
p='tr/exe_strings.tsv'
have={}
if os.path.exists(p):
    for l in open(p,encoding='utf-8-sig').read().split('\n')[1:]:
        if l: c=l.split('\t'); have[c[0]]=c
for i,en in T.items():
    va,jp=wl[i]; have[va]=[va,jp,en]
rows=sorted(have.values(),key=lambda c:int(c[0],16))
open(p,'w',encoding='utf-8-sig').write('va\tjapanese\tenglish\n'+'\n'.join('\t'.join(c) for c in rows)+'\n')
print(len(rows),'rows')
