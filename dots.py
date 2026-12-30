"""Reader for object_model_data (AssetMsg v3-v5): Unity Entities 0.5x world ("DOTSBIN!", file version 73).
v4+ is an LZ4 block behind a 2 byte tag. Chunk layout follows com.unity.entities 0.51 (EntityComponentStore.CreateArchetype)."""
import struct
def lz4(b,p,end):
    out=bytearray()
    while p<end:
        t=b[p];p+=1;l=t>>4
        if l==15:
            while True:
                x=b[p];p+=1;l+=x
                if x!=255:break
        out+=b[p:p+l];p+=l
        if p>=end:break
        o=b[p]|b[p+1]<<8;p+=2;m=t&15
        if m==15:
            while True:
                x=b[p];p+=1;m+=x
                if x!=255:break
        m+=4;s=len(out)-o
        if o==0 or s<0: raise ValueError('bad lz4 offset at %x'%p)
        if o>=m: out+=out[s:s+m]
        else:
            q=bytes(out[s:]); out+=(q*(m//o+1))[:m]
    return bytes(out)
N='RecRoom.DataLayer.'
# size, holds an Entity reference
SIZES={'Unity.Entities.Entity':(8,1)}
for k,v in dict(AuthoredLocalPoseData=28,AuthoredLocalUniformScaleData=4,ObjectBoardNodeData=32,ReplicatedObjectActiveStatusData=1,ReplicatorMaxObjectCountData=4,ReplicatorPreallocatedObjectCountData=4,
  ContainerCollisionLayerData=4,ContainerCollisionModeData=4,ContainerFlagsData=4,ContainerMassOverrideData=4,ContainerNameData=64,ContainerGrabbableModeData=4,NavMeshGenerationData=4,CostumePieceSlotIndexData=4,
  PhysicsModelCollisionModeData=4,PhysicsModelCollisionLayerData=4,PhysicsModelFlagsData=4,PhysicsModelMassOverrideData=4,PhysicsModelGrabbableModeData=4,
  SiblingSortOrderData=8,InteractionFilterEnabledData=1,MakerPenHeldData=1,ObjectPolicyData=40,PhysicsMaterialData=4,ShapeConfigData=4,ShapeTypeData=4,SplinePointOrderData=8,SplinePointPositionData=12,
  SplinePointRotationData=16,SplinePointScaleData=12,SplineShapeData=12,ComponentSerializedVersionData=4,SerializedDataLayerVersionData=4,OMShapeContainerData=2,ToolCleanupSettingsData=8,ToolCleanupStatusData=8,
  LocalDeformableScaleData=12,AuthoredLocalDeformableScaleData=12,LocalPoseData=28,LocalUniformScaleData=4,TransformFlagsData=8,ReferenceGroupKindData=1,UserTagNameData=32,StandardRenderableVisualData=24,PrimitiveShapeData=4,
  PersistentUserTagData=36,OverrideObjectNetworkIdData=4,ReplicatedObjectOwnedByPlayerData=4,InventionIdData=8,InventionInstanceIdData=8,AuthoredAIIdData=8,AuthoredAIIdData2=16,ContainerIsRecolorableData=1).items(): SIZES[N+k]=(v,0)
for k,v in dict(AuthoredParentData=8,ParentData=8,PreviousParentData=8,ReplicatorData=8,CostumePieceParentCostumeData=8,EntityBundlePartData=12,InteractionFilterAllTagsData=8,InteractionFilterAnyTagsData=8,InteractionFilterEntityRefData=8,
  InteractionFilterNoneTagsData=8,PlayerScopeData=8,SplinePointParentData=8,ReferenceGroupOwnerData=8).items(): SIZES[N+k]=(v,1)
for k,v in dict(PhysicsModelCollisionLayerData=1,PhysicsModelCollisionModeData=1,PhysicsModelGrabbableModeData=1,PhysicsModelFlagsData=2,AuthoredAIIdData=4,R2SandboxDeformableShapeNetworkData_Scale=12,InventionInstanceIdData=16).items(): SIZES[N+k]=(v,0)
BUF={N+'AuthoredUserTagReferenceBuffer':(16,1),N+'UserTagReferenceBuffer':(16,1),N+'ReferenceGroupReferenceBuffer':(16,1)}
SHARED={N+'RRObjectPrefabData'}
FE=1<<24;FB=1<<26;FS=1<<27;FZ=1<<30
for k,v in dict(InteractionFilterData=36,AiCodeGenIdData=64,AiCodeGenNameData=64,SerializedEmbodiedData=1,R2MeshPresenterNetworkData_MeshStorageFilename=0,R2MeshPresenterNetworkData_MeshGenerationRequest=0).items(): SIZES[N+k]=(v,0)
SIZES[N+'PersistentUserTagData']=(34,0); SIZES[N+'ContainerFlagsData']=(2,0); SIZES[N+'SerializedEmbodiedData']=(0,0); SIZES[N+'R2MeshPresenterNetworkData_MeshStorageFilename']=(32,0); SIZES[N+'R2MeshPresenterNetworkData_MeshGenerationRequest']=(24,0); SIZES['Unity.Entities.Simulate']=(0,0); SIZES['RecRoom.Components.AuthoredParentData']=(8,1); SIZES['RecRoom.Components.PersistentUserTagData']=(36,0); SIZES['RecRoom.Components.ContainerFlagsData']=(2,0)
HSIZE={0xf894817ac97f5d53:12,0x4f10a3a33d66a956:4,0x4e6e8a75ae44b2fb:32}   # same name, other game version
LATE=FE|1<<25; MOVED={N+'SiblingSortOrderData',N+'AuthoredAIIdData'}
al=lambda x:(x+63)&~63
import json,os
KNOWN={int(h,16):n for h,n in json.load(open(os.path.join(os.environ.get('CONVERTER_DATA') or os.path.join(os.path.dirname(os.path.abspath(__file__)),'data'),'typenames.json'))).items()}
class World:
    def __init__(s,b,override={}):
        s.b=b; s.over=override
        if b[:8]!=b'DOTSBIN!': raise ValueError('no DOTSBIN')
        s.ver,_=struct.unpack_from('<ii',b,8)
        off,=struct.unpack_from('<q',b,0x68 if False else 0x68)
        # node section offset = first q after FileType(64)+count: found by scanning the header
        s.nodes=[]; 
        for h in range(0x60,0x98,4):
            o,=struct.unpack_from('<q',b,h)
            if 0x98<=o<len(b) and struct.unpack_from('<Q',b,o)[0]==0x587eb6cb58e1c891: break
        else: raise ValueError('no nodes')
        p=o
        while p+72<=len(b):
            size,_,_=struct.unpack_from('<iii',b,p+24); do,ds=struct.unpack_from('<qq',b,p+56)
            if size<=0: break
            s.nodes.append((struct.unpack_from('<Q',b,p)[0],do,ds)); p+=size
        raw=[(o,n) for t,o,n in s.nodes if t==0x7ff5f067a875f185]
        tn=next((o,n) for t,o,n in s.nodes if t==0x75c12ea6da445f9f); st=next((o,n) for t,o,n in s.nodes if t==0x7b786ffc3183b8bc)
        s.names={}
        for i in range(tn[1]//12):
            h,so=struct.unpack_from('<Qi',b,tn[0]+12*i); q=st[0]+so; l,=struct.unpack_from('<i',b,q); s.names[h]=b[q+4:q+4+l].decode()
        for h,n in s.names.items():
            if n=='null': s.names[h]=KNOWN.get(h,hex(h))   # files of version 76 come without names
        A,_,SH,_,CH,BU=raw
        p=A[0]; n,=struct.unpack_from('<i',b,p); p+=4
        s.types=struct.unpack_from('<%dQ'%n,b,p); p+=8*n
        na,=struct.unpack_from('<i',b,p); p+=4; s.arch=[]
        for i in range(na):
            ec,tc=struct.unpack_from('<ii',b,p); p+=8
            s.arch.append((ec,[s.types[x&0xffffff] for x in struct.unpack_from('<%di'%tc,b,p)])); p+=4*tc
        p=SH[0]; n,=struct.unpack_from('<i',b,p); s.shidx=struct.unpack_from('<%di'%n,b,p+4); p+=4+4*n
        n,=struct.unpack_from('<i',b,p); p+=4; s.shrec=[struct.unpack_from('<Qi',b,p+16*i) for i in range(n)]; p+=16*n
        n,s.managed=struct.unpack_from('<ii',b,p); s.shdata=b[p+8:p+8+n]
        s.chunks=CH; s.buf=BU
        s.eh=next((h for h,n in s.names.items() if n=='Unity.Entities.Entity'))
    def size(s,h):
        n=s.names.get(h)
        if h in HSIZE: return (HSIZE[h],)+s.kind(n)
        if h in s.over: return s.over[h]
        if n in SHARED: return (0,0,FS)
        if n in BUF: return BUF[n]+(FB,)
        if n in SIZES: return SIZES[n]+(0,)
        return None
    def kind(s,n): return (SIZES[n][1] if n in SIZES else 0,0)
    def layout(s,ts,cap=None):
        L=[]
        for h in [s.eh]+ts:
            z=s.size(h)
            if z is None: raise KeyError(s.names.get(h,hex(h)))
            sz,ref,fl=z; fl|=(0 if ref else FE)|(FZ if sz==0 and not fl&FS else 0)
            if s.ver==76 and s.names.get(h) in MOVED: fl=LATE     # another kind of type since that version
            L.append((fl if h!=s.eh else -1,h,sz))
        L.sort(); calc=16320//sum(x[2] for x in L)
        while sum(al(x[2]*calc) for x in L)>16320: calc-=1
        if cap==128 and calc>128: calc=128      # later Entities versions never put more in a chunk
        s.fit=calc; cap=cap or calc
        o=0;O={}
        for _,h,sz in L: O[h]=(o,sz); o+=al(sz*cap)
        return cap,O
    def chunkinfo(s):
        """(archetype index, entity count, capacity, file offset of the component data)"""
        o,n=s.chunks; return [struct.unpack_from('<i',s.b,p)+struct.unpack_from('<ii',s.b,p+16)+(p+64,) for p in range(o,o+n,16384)]
