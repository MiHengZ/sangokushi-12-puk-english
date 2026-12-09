"""Remove the kana 'Reading' columns from every list tab.
Each tab record (40 bytes) holds a pointer to a -1-terminated list of column indices into its entity's
property catalogue (the multi-column group just before it, see tools/cols.py). We drop the indices
whose property is a reading (読み/姓読み/名読み/字読み) by shifting the rest of the list left;
the old terminator slot stays -1. Output: list of (va, new dword) patches in out/tab_patches.json."""
import sys,struct,json;sys.path.insert(0,'tools');from pe import PE
e=PE(sys.argv[1] if len(sys.argv)>1 else 'work/San12WPK_unpacked.exe')
L=json.load(open('work/cols.json'))
READ={'読み','姓読み','名読み','字読み'}
cat=None; done=set(); patches={}; prev_tab=True
for c in L:
    if not c: continue
    if len(c)>1 or c[0]['w']<0x1e00000:
        if prev_tab: cat=[]; base=int(c[0]['va'],16)
        for x in c: cat.append(((int(x['va'],16)-base)//40, x))
        prev_tab=False; continue
    prev_tab=True
    p=c[0]['w']
    if cat is None or not (0x1e72000<=p<0x1f42000) or p in done: continue
    done.add(p)
    drop={i for i,x in cat if x['jp'] in READ}
    if not drop: continue
    o=e.va2o(p); lst=[]
    while True:
        v=struct.unpack_from('<i',e.d,o+4*len(lst))[0]
        if v==-1 or len(lst)>64: break
        lst.append(v)
    new=[v for v in lst if v not in drop]
    if new==lst: continue
    new+= [-1]*(len(lst)-len(new))
    for k,v in enumerate(new): patches[p+4*k]=(lst[k],v)
    print(hex(p),c[0]['en'],cat[0][1]['en'],lst,'->',new[:len(new)])
json.dump({hex(k):v for k,v in patches.items()},open('out/tab_patches.json','w'))
print(len(patches),'dwords')

# ---- merge "Skill 1" + "Skill 2" into one "Skills" tab (room for all 20 skill columns at 1920 px)
S1,S2=0x1e86484,0x1e864b4
def rd(va):
    return patches[va][1] if va in patches else struct.unpack_from('<i',e.d,e.va2o(va))[0]
def wr(va,v):
    old=struct.unpack_from('<i',e.d,e.va2o(va))[0]
    patches[va]=(old,v) if va not in patches else (patches[va][0],v)
s1=[rd(S1+4*k) for k in range(12)]; s2=[rd(S2+4*k) for k in range(12)]
assert s1[:1]==[0] and s2[:1]==[0] and s1[11]==-1 and s2[11]==-1, (s1,s2)
merged=s1[:11]+s2[1:11]+[-1]
for k,v in enumerate(merged): wr(S1+4*k,v)
tabrec={int(c[0]['va'],16):c[0] for c in L if c and len(c)==1 and c[0]['w']>0x1e00000}
skills_ld=[]; n=0
for va,t in sorted(tabrec.items()):
    if t['w']!=S2: continue
    if (va-12) not in tabrec or tabrec[va-12]['w']!=S1: print('no Skill 1 before',hex(va)); continue
    t1=tabrec[va-12]; skills_ld.append(t1['ld'])
    chain=[va]
    while rd(chain[-1])!=0: chain.append(chain[-1]+12)
    for j in range(len(chain)-1):
        a,b=chain[j],chain[j+1]
        wr(a,rd(b)); wr(a+8,rd(b+8))
        if b in tabrec:
            la=int(tabrec[a]['ld'],16); lb=int(tabrec[b]['ld'],16)
            oa=2 if e.d[e.va2o(la)]==0x8b else 1; ob=2 if e.d[e.va2o(lb)]==0x8b else 1
            wr(la+oa, struct.unpack_from('<i',e.d,e.va2o(lb+ob))[0])
    n+=1
print('merged skill tabs in',n,'tab sets')
# officer Basic tab gains Title (moved from Status); Status gains Age
def setlist(p,new,room):
    assert len(new)<=room
    for k in range(room): wr(p+4*k,(new+[-1]*room)[k])
assert [rd(0x1e86418+4*k) for k in range(11)]==[0,69,97,29,15,16,17,18,56,98,-1]
setlist(0x1e86418,[0,69,97,29,28,15,16,17,18,56,98,-1],12)
assert [rd(0x1e86448+4*k) for k in range(10)]==[0,28,67,23,168,24,151,99,101,-1]
setlist(0x1e86448,[0,67,23,168,24,151,99,101,65,-1],10)
json.dump({'dw':{hex(k):v for k,v in patches.items()},'skills_ld':skills_ld},open('out/tab_patches.json','w'))
