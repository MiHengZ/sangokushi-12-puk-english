"""Find list-column records: static initialisers copy a header-string pointer into colrec+4; colrec+0 is the width."""
import sys,struct,re,json;sys.path.insert(0,'tools');from pe import PE
e=PE(sys.argv[1] if len(sys.argv)>1 else 'work/San12WPK_unpacked.exe')
tr={l.split('\t')[0]:l.rstrip('\n').split('\t')[2] for l in open('tr/all_exe.tsv',encoding='utf-8') if l.startswith('0x')}
def u32(va): return struct.unpack_from('<I',e.d,e.va2o(va))[0]
def s(v):
    try:
        b=e.cstr(v); return b.decode('cp932')
    except Exception: return '?'
t=e.secs[0]; lo=0x1de0000; hi=t[1]+t[4]
code=bytes(e.d[e.va2o(lo):e.va2o(hi)])
recs={}
regval={}; regld={}; ld={}
for i in e.md.disasm(code,lo):
    op=i.op_str
    m=re.match(r'(e[a-d]x), dword ptr \[(0x[0-9a-f]+)\]$',op)
    if i.mnemonic=='mov' and m:
        slot=int(m.group(2),16)
        if 0x1e72000<=slot<0x1f42000:
            v=u32(slot)
            if 0x1e4b000<=v<0x1e72000: regval[m.group(1)]=v; regld[m.group(1)]=(i.address,slot); continue
        regval.pop(m.group(1),None); continue
    m=re.match(r'dword ptr \[(0x[0-9a-f]+)\], (e[a-d]x)$',op)
    if i.mnemonic=='mov' and m and m.group(2) in regval:
        dst=int(m.group(1),16); recs[dst-4]=regval[m.group(2)]; ld[dst-4]=regld[m.group(2)]
# group by stride 40
out=[];keys=sorted(recs)
grp=[]
for k in keys:
    if grp and k-grp[-1]!=40: out.append(grp); grp=[]
    grp.append(k)
if grp: out.append(grp)
lists=[]
for g in out:
    cols=[]
    for k in g:
        o=e.va2o(k)
        if o is None or o>=len(e.d): continue
        w=struct.unpack_from('<i',e.d,o)[0]; h=recs[k]
        cols.append(dict(va=hex(k),w=w,jp=s(h),en=tr.get(hex(h),''),ld=hex(ld[k][0]),slot=hex(ld[k][1])))
    lists.append(cols)
json.dump(lists,open('work/cols.json','w'),ensure_ascii=False,indent=0)
if __name__!='__main__' or '-q' in sys.argv: sys.exit(0)
for n,c in enumerate(lists):
    print(n,len(c),' | '.join('%s/%s:%d'%(x['jp'],x['en'],x['w']) for x in c))
