import glob,hashlib,os,sys,struct,pickle
sys.path.insert(0,'tools'); import lzp
U='/mnt/user-data/uploads/'
M=[l.split()[:3] for l in open('/mnt/user-data/outputs/t83/manifest.txt') if l.strip() and l[0]!='#']
need={(int(m[0]),m[1]):m[2] for m in M}; sizes={k[0] for k in need}; have={}
def tryadd(b,tag):
    k=(len(b),hashlib.sha256(b).hexdigest())
    if k in need: have.setdefault(k,b)
for p in glob.glob(U+'San12WPK/**/*',recursive=True)+glob.glob(U+'Claude Projects/RTK12/extract/res*/*')+glob.glob('/home/claude/rtk12/**/*.lzp',recursive=True)+glob.glob('/home/claude/rtk12/**/*.g1t',recursive=True):
    if os.path.isfile(p) and os.path.getsize(p) in sizes: tryadd(open(p,'rb').read(),p)
for p in glob.glob(U+'San12WPK/resfiles_*.bin'):
    d=open(p,'rb').read(); n=struct.unpack_from('<I',d,4)[0]
    for k in range(n):
        o,s=struct.unpack_from('<II',d,16+8*k)
        if s in sizes: tryadd(d[o:o+s],p)
print(len(need),len(have)); miss=[need[k]+':%d'%k[0] for k in need if k not in have]; print(miss)
loc={}
for p in sorted(glob.glob('/mnt/user-data/outputs/**/*',recursive=True),key=os.path.getmtime): loc[os.path.basename(p)]=p
import collections
def head(b): return b[:4]
c=collections.Counter()
import zlib
for k,f in need.items():
    if k in have:
        e=open(loc[f],'rb').read(); c[(have[k][:4],e[:4])]+=1
print(c, len(set(need.values())), sum(os.path.getsize(loc[f]) for f in set(need.values()))); pickle.dump((need,have,loc),open('/tmp/srcs.pkl','wb'))
