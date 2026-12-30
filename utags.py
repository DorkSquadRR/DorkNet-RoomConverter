"""tags of the entities of an object world: {entity: [names]}"""
import struct
from dots import *
def tags(w,E,cname='AuthoredUserTagReferenceBuffer'):
    b=w.b; o,n=w.buf; end=o+n; names={i:e['UserTagNameData'][2:2+struct.unpack_from('<H',e['UserTagNameData'])[0]].decode('utf8','replace') for i,e in E.items() if 'UserTagNameData' in e}
    h=next((h for h,x in w.names.items() if x==N+cname),None); out={}; info=w.chunkinfo()
    if h is None or n<8: return out
    p=o; cnt,=struct.unpack_from('<i',b,p); p+=4
    if cnt!=len(info): raise ValueError('buffer section: %d chunks, %d expected'%(cnt,len(info)))
    for a,c,cap,base in info:
        k,=struct.unpack_from('<i',b,p); p+=4
        if not k: continue
        _,O=w.layout(w.arch[a][1],cap); at,sz=O.get(h,(None,16)); eo=O[w.eh][0]
        for _ in range(k):
            off,size=struct.unpack_from('<ii',b,p); d=b[p+8:p+8+size]; p+=8+size
            if at is None: continue
            i,r=divmod(off-at,16)
            if r or not 0<=i<c: continue
            ptr,ln,cp=struct.unpack_from('<qii',b,base+at+16*i); idx,=struct.unpack_from('<i',b,base+eo+8*i)
            L=[names[t] for t in struct.unpack_from('<%di'%(2*ln),d)[::2] if t in names] if 8*ln<=len(d) else []
            if L: out[idx]=L
    if p!=end: raise ValueError('buffer section: %d of %d bytes read'%(p-o,n))
    return out
