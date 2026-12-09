"""Dump Shift-JIS UI strings from .rdata/.data of the DRM-free San12WPK EXE -> TSV (va, text)."""
import re,sys,pefile
JP=re.compile('[\u3040-\u30ff\u4e00-\u9fff\uff61-\uff9f\uff01-\uff5e\u3000-\u303f①-⑳]')
OK=re.compile(r'^[\u3040-\u30ff\u4e00-\u9fff\uff61-\uff9f\uff01-\uff5e\u3000-\u303f①-⑳\x20-\x7e\x1b\n・…―‐～※○●◎△▲▽▼□■◇◆☆★→←↑↓＋－×÷＝≠＜＞≦≧∞∴♂♀°′″℃￥＄％＃＆＊＠§〒〓∈∋⊆⊇⊂⊃∪∩∧∨¬⇒⇔∀∃∠⊥⌒∂∇≡≒≪≫√∽∝∵∫∬Å‰♯♭♪†‡¶◯ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩ]+$')
def dump(path):
    d=open(path,'rb').read(); p=pefile.PE(data=d,fast_load=True); ib=p.OPTIONAL_HEADER.ImageBase
    out=[]
    for s in p.sections:
        if s.Name.rstrip(b'\0') not in (b'.rdata',b'.data'): continue
        b=s.get_data()
        for m in re.finditer(rb'(?<=\x00)[^\x00]{2,400}(?=\x00)',b):
            try: u=m.group().decode('cp932')
            except UnicodeDecodeError: continue
            if not OK.match(u) or not JP.search(u): continue
            jpn=len(JP.findall(u))
            if jpn<2 and len(u)<3: continue
            if re.search('[\uff61-\uff9f]',u) and (re.search('[A-Za-z]',u) or len(u)<4): continue
            out.append((ib+s.VirtualAddress+m.start(),u))
    return out
if __name__=='__main__':
    o=dump(sys.argv[1])
    with open(sys.argv[2],'w',encoding='utf-8-sig') as f:
        f.write('va\tjapanese\n')
        for va,u in o: f.write('%#x\t%s\n'%(va,u.replace('\x1b','\\e').replace('\n','\\n')))
    print(len(o))
