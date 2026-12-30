"""Entities of an object-model world as dicts: ents[index] = {component: raw bytes}."""
import struct
from dots import *
def load_world(assetmsg_world):
    b=assetmsg_world
    i=b.find(b'DOTSBIN!',0,16)
    if i>=0 and b[i+8+3]==0 and i==0: return World(b)
    i=0
    while b[i]>127: i+=1
    return World(lz4(b,i+1,len(b)))
def entities(w):
    E={}; b=w.b
    lay={}
    for a,c,cap,p in w.chunkinfo():
        if a not in lay: lay[a]=w.layout(w.arch[a][1],cap); w.misfit=getattr(w,'misfit',0)+(w.fit!=cap)
        k,O=lay[a]
        eo=O[w.eh][0]
        for i in range(c):
            idx,ver=struct.unpack_from('<ii',b,p+eo+8*i)
            E[idx]={w.names[h].replace(N,''):b[p+o+sz*i:p+o+sz*i+sz] for h,(o,sz) in O.items() if h!=w.eh}
            E[idx]['_a']=a
    return E
