import struct
def crypt(buf, seed=0xe0a):
    b=bytearray(buf); s=seed; i=0; n=len(b)
    def r():
        nonlocal s; s=(s*0x6c078965+0x3039)&0xffffffff; return s>>16
    while n:
        if n>=2 and (r()&1):
            v=r(); b[i]^=v&0xff; b[i+1]^=v>>8; i+=2; n-=2
        else:
            v=r(); b[i]^=((v>>8)^v)&0xff; i+=1; n-=1
    return bytes(b)
def sections(d):
    assert d[:4]==b'ILNK'
    n=struct.unpack_from('<I',d,4)[0]
    return n
