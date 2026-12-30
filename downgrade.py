"""Room blob downgrade: any later rec_room.PersistedRoomData -> what the 2023.03.21 client reads.
downgrade(bytes, bundles=None) -> (bytes, report)"""
import json,uuid,collections,sys,struct,contextlib,io
from rr import *
import os
DATA=os.environ.get('CONVERTER_DATA') or os.path.join(os.path.dirname(os.path.abspath(__file__)),'data')
_c=json.load(open(DATA+'/chips.json')); CHIPS,CHIPINFO=set(_c['client']),_c['chips']
SWAP=json.load(open(DATA+'/swap.json'))
NP,OP=NEW(),OLD()
NR,OR=msg(NP,'rec_room.PersistedRoomData'),msg(OP,'rec_room.PersistedRoomData')
# tools that were made again later under a new id -> the one this client has
PREFAB={uuid.UUID(a).bytes_le:uuid.UUID(b).bytes_le for a,b in {
 'd2f91ce9-7acf-4724-9bb8-c73b2436518e':'a8f2e656-d58e-4f27-a693-cf13ff088891',   # interaction volume
 '39933e01-c270-4adc-9643-d4c195fa4eef':'30b880e6-6c83-4f34-9136-a02551d8d293',   # animation gizmo
 '3741972b-7d8c-47c5-a61e-5b1276b4a047':'b69202af-60bb-4ec3-aa5b-9fd05d830329',   # text
 '8d62e36e-37b1-4bf5-bf1e-f81d9434f395':'42e1e29a-5984-4f08-ac95-94508987833d',   # leaderboard
 '165bcc32-0421-4b1f-b2ad-84651ad3c9a0':'a04e0a5a-6e56-464f-9fdc-24a6a09a9f00'}.items()}   # swing handle -> trigger handle
# base scenes this client does not have -> the empty Maker Room every Studio room stands in
MAKER_ROOM='a75f7547-79eb-47c6-8986-6767abcb4f92'
SCENE={k:MAKER_ROOM for k in('5d4e40d8-f289-4295-a6e1-4f907835007d','2a5bd0b7-9f3a-4c5b-8d7d-37f75a33ce53','6653a649-bb18-42dc-9742-c66a9399f1a5','1c92f780-baf1-4bd8-aa15-27cca0aa7396','41dcd3f4-4435-4eff-8b4d-c7603ef17c59')}
ROOM_MAX,CIRCUIT_MAX,DEP_MAX=16,26,38   # the client names 19 but was seen refusing it
key=lambda b:str(uuid.UUID(bytes_le=b)); val=lambda s:uuid.UUID(s).bytes_le
NAME={v['ReadonlyPaletteName']:k for k,v in CHIPINFO.items()}
MOCK,BOARD,PLAYER=[k for k,v in CHIPINFO.items() if v['ReadonlyPaletteName']=='Mock Control Panel'],[k for k,v in CHIPINFO.items() if v['ReadonlyPaletteName']=='Circuit Board'],[k for k,v in CHIPINFO.items() if v['ReadonlyPaletteName'].startswith('Player Definition Board')]
KIND={**{k:2 for k in MOCK},**{k:1 for k in BOARD},**{k:4 for k in PLAYER}}
EQ_NEW=[k for k,v in CHIPINFO.items() if v['ReadonlyPaletteName']=='Equals' and k not in CHIPS]
EQ_OLD=next(k for k,v in CHIPINFO.items() if v['ReadonlyPaletteName'].startswith('Equals') and k in CHIPS)
PORTS={}                       # chip -> ([input types],[output types]) of chips with one group of ports
for _k,_v in CHIPINFO.items():
    if len(_v['NodeDescs'])==1: PORTS[_k]=tuple([x['ReadonlyType'] for x in _v['NodeDescs'][0][w]] for w in('Inputs','Outputs'))
ADD='0ccb153c-dd08-4f22-80fd-9d8c5940928c'
IF,NOT,VALID,HASTAG,ISLOCAL='7adc6ab1-fcab-4746-aec6-006352e29cdc','ff551243-beb4-470e-ab48-9d616818d5e4','24a1be50-ef1b-4e54-836b-4a2a95780b4e','bc3011d2-c085-490e-a450-195ff3a27009','c7643011-f320-4155-89b8-d693730c1935'
_valid=([(VALID,[1]),(IF,[0,None])],[(0,0,1,1)],{0:(1,0),1:(1,1)})
# later chip -> (old chips with the later chip's input for each of theirs, wires between them, its outputs -> (chip, port))
BUILD={'98a46410-ddd1-46b8-a99e-0642f75a0861':([(EQ_OLD,[0,1]),(NOT,[None])],[(0,0,1,0)],{0:(1,0)}),   # Not Equals
 '6db8f573-5300-4aa0-bbfa-b5f01533069a':([(EQ_OLD,[0,1]),(NOT,[None])],[(0,0,1,0)],{0:(1,0)}),         # Xor
 'f64272d9-4aca-4170-8dee-bb711d97921c':([(HASTAG,[1,2]),(IF,[0,None])],[(0,0,1,1)],{0:(1,0),1:(1,1)}), # If Has Tag
 'ff6fe183-040d-4203-808e-5c23b39f304b':_valid,'ec2ceb32-db91-4f65-8b0a-b66d7f2a7f2d':_valid,          # If (Player) Is Valid
 'c1049bfc-902d-4a1a-8b28-1a80b6f26588':([(VALID,[1]),(IF,[0,None]),(ISLOCAL,[None,1])],[(0,0,1,1),(1,0,2,0)],{0:(2,0),1:(1,1),2:(2,1)})} # If Player Is Valid And Local
BUILD['64924217-da3a-4a6f-b84d-e499634d763b']=([(next(k for k in CHIPS if k.startswith('02c4048a')),[2,0]),(ADD,[None,1])],[(0,0,1,0)],{0:(1,0)})   # Vector3 Transform: turn, then move
# later chips an old one can stand in for, port for port
SWAP['2f3571aa-53bf-4f52-b8fe-d1c42eda6081']='a8c52ef2-17bf-47e6-9084-3e5623584b48'   # Player Head Position -> Get Position of the player
SWAP['6b68c3d8-8e26-43d2-bd6d-37944ae80963']=next(k for k in CHIPS if k.startswith('70c830bb'))   # Local Player Gaze Direction -> camera forward
def signals(m):
    for f,x in m.ListFields():
        if f.type==11:
            if f.message_type.GetOptions().map_entry: x=[q for q in x.values() if hasattr(q,'DESCRIPTOR')]
            elif not f.is_repeated: x=(x,)
            for y in x:
                if y.DESCRIPTOR.name=='CircuitSignalData': yield y
                yield from signals(y)
def name(k): return CHIPINFO.get(k,{}).get('ReadonlyPaletteName',k)
class D:
    def __init__(s): s.r=collections.Counter(); s.chips=collections.Counter()
    def build(s,g):
        """a chip that does the work of two or three old ones becomes those"""
        todo={n.node_id.value:n for n in g.node_datas if len(n.node_type.value)==16 and key(n.node_type.value) in BUILD and len(n.node_groups)==1}
        done=set()
        for at,n in todo.items():
            parts,inner,outs=BUILD[key(n.node_type.value)]; inp=n.node_groups[0].inputs
            if len(inp)!=len(PORTS[key(n.node_type.value)][0]) and len(inp)!=2: continue
            done.add(at); ids=[uuid.uuid5(uuid.UUID(bytes_le=at),str(j)).bytes_le for j in range(len(parts))]; into={}
            for j,(kind,ports) in enumerate(parts):
                m=g.node_datas.add(); m.node_id.value=ids[j]; m.node_type.value=val(kind); m.color_data=-1; m.transform_data.CopyFrom(n.transform_data); m.transform_data.local_position.y+=.12*j; q=m.node_groups.add()
                for x,frm in enumerate(ports):
                    a=q.inputs.add(); a.default_signal_value.SetInParent()
                    if kind!=ADD or x==0: q.first_input_indices.append(x)   # "Add" has one input that can be there many times
                    if frm is not None: a.CopyFrom(inp[frm]); into.setdefault(frm,[]).append((ids[j],x))
            new=[]
            for e in g.edges:
                if e.src_node_id.value==at:
                    if e.src_port_id not in outs: continue
                    j,x=outs[e.src_port_id]; e.src_node_id.value=ids[j]; e.src_port_id=x
                if e.dst_node_id.value==at:
                    t=into.get(e.dst_port_id,[])
                    for d,x in t[1:]: c=type(e).FromString(e.SerializeToString()); c.dst_node_id.value=d; c.dst_port_id=x; new.append(c)
                    if t: e.dst_node_id.value,e.dst_port_id=t[0]
            for a,x,b,y in inner: c=g.edges.add(); c.src_node_id.value=ids[a]; c.src_port_id=x; c.dst_node_id.value=ids[b]; c.dst_port_id=y
            g.edges.extend(new); s.r['chips rebuilt from old ones']+=1
        if done:
            keep=[type(n).FromString(n.SerializeToString()) for n in g.node_datas if n.node_id.value not in done]; del g.node_datas[:]; g.node_datas.extend(keep)
    def bridge(s,g,gone):
        """a missing chip in the middle of a chain: what came after it still runs"""
        for at,k in gone.items():
            i,o=PORTS.get(k,((),())); a=[x for x,t in enumerate(i) if t=='exec']; b=[x for x,t in enumerate(o) if t=='exec']
            if len(a)!=1 or len(b)!=1: continue
            before=[e for e in g.edges if e.dst_node_id.value==at and e.dst_port_id==a[0]]; after=[e for e in g.edges if e.src_node_id.value==at and e.src_port_id==b[0]]
            if before and after:
                d=after[0]; to=d.dst_node_id.value,d.dst_port_group_id,d.dst_port_id
                for e in before: e.dst_node_id.value,e.dst_port_group_id,e.dst_port_id=to
                s.r['chains kept running past a missing chip']+=1
    def graph(s,g,kind):
        """removes what the client does not know; g is a modern CircuitGraphData"""
        s.build(g); keep=[];gone={};sub={}
        for n in g.node_datas:
            t=n.node_type.value
            if len(t)==16:
                k=key(t)
                if k not in CHIPS:
                    j=SWAP.get(k)
                    if j is None and k in EQ_NEW and len(n.node_groups)==1 and len(n.node_groups[0].inputs)==2: j=EQ_OLD; n.node_groups[0].first_input_indices[:]=[0,1]
                    if j is None:
                        gone[n.node_id.value]=k; s.chips[name(k)]+=1; continue
                    n.node_type.value=val(j); s.r['chips given their old id']+=1; k=j
                if n.HasField('graph_node_data'): sub[n.graph_node_data.inner_graph_id.value]=KIND.get(k,1)
            keep.append(n)
        s.r['chips kept']+=len(keep); s.r['chips dropped']+=len(gone)
        if gone:
            s.bridge(g,gone)
            keep=[type(n).FromString(n.SerializeToString()) for n in keep]; del g.node_datas[:]; g.node_datas.extend(keep)
            e=[type(x).FromString(x.SerializeToString()) for x in g.edges if x.src_node_id.value not in gone and x.dst_node_id.value not in gone]
            s.r['wires dropped']+=len(g.edges)-len(e); del g.edges[:]; g.edges.extend(e)
        if g.DEPRECATED_kind==0 and kind: g.DEPRECATED_kind=kind
        ch=[]
        for h in g.child_graphs:
            if g.node_datas and h.graph_id.value not in sub and s.cv>=12: s.r['inner graphs dropped']+=1; continue
            s.graph(h,sub.get(h.graph_id.value,1)); ch.append(h)
        if len(ch)!=len(g.child_graphs):
            ch=[type(x).FromString(x.SerializeToString()) for x in ch]; del g.child_graphs[:]; g.child_graphs.extend(ch)
    def run(s,b):
        r=NR(); r.ParseFromString(b); s.room=r.version; c=r.circuit_v2_data; s.cv=c.version
        s.r['room version']=r.version; s.r['circuits version']=c.version; s.r['object model version']=(r.object_model_data[1] if r.object_model_data[:1]==b'\x08' else 0)
        if c.version>CIRCUIT_MAX:
            for x in signals(c):
                if x.backing_bytes: x.DEPRECATED_int32_backing_bytes=struct.unpack('<i',(x.backing_bytes+b'\0\0\0\0')[:4])[0]; x.ClearField('backing_bytes')
            s.graph(c.root,0); c.version=CIRCUIT_MAX
            for f in list(c.DESCRIPTOR.fields):
                if f.number>2: c.ClearField(f.name)
        for v in r.persistence_views: s.view(v)
        if s.r['object model version']>2:
            if any(v.encoded_entity_idx for v in r.persistence_views) and not any(v.HasField('transform') for v in r.persistence_views):
                from worldviews import apply
                try: apply(r,s.r)
                except KeyError as e: s.r['object world with unknown parts, tools and shapes missing']=1; s.lost=str(e)
            r.ClearField('object_model_data')
            for v in r.persistence_views: v.encoded_entity_idx=0
        if r.activity_id in SCENE: r.activity_id=SCENE[r.activity_id]; s.r['base scene replaced']=1
        r.version=min(r.version,ROOM_MAX); r.DEPRECATED_version=min(r.DEPRECATED_version,DEP_MAX)
        o=OR(); o.ParseFromString(r.SerializeToString()); n=o.ByteSize(); o.DiscardUnknownFields(); s.r['bytes of unknown fields dropped']=n-o.ByteSize()
        out=o.SerializeToString(); return out,dict(s.r),s.chips
    def view(s,v):
        if v.HasField('tagged_tool_data') and not v.tagged_tool_data.HasField('tag_data'): v.tagged_tool_data.tag_data.SetInParent()   # the old reader needs the empty list
        t=v.spawnable_tool_data; b=t.prefab_id.value if hasattr(t.prefab_id,'value') else t.prefab_id
        if b in PREFAB:
            s.r['tools given their old id']+=1
            if hasattr(t.prefab_id,'value'): t.prefab_id.value=PREFAB[b]
            else: t.prefab_id=PREFAB[b]
        if v.HasField('creation_object_data'):
            d=v.creation_object_data
            if d.HasField('interaction_filter_data'):
                f=d.interaction_filter_data
                if s.room>=40 and f.enabled and f.game_role_guids: d.DEPRECATED_interaction_filter_enabled=True
        if v.DESCRIPTOR.fields_by_name.get('ranged_weapon_data') and (v.HasField('ranged_weapon_data') or v.HasField('shared_ranged_weapon_data')): s.r['ranged weapon settings reset']+=1
def downgrade(b): return D().run(b)
if __name__=='__main__':
    import glob,time,os
    os.makedirs('out',exist_ok=True); t=time.time()
    for p in [q for a in sys.argv[1:] for q in glob.glob(a)]:
        try: o,r,c=downgrade(open(p,'rb').read())
        except Exception as e: print(p[-50:],'FAILED',repr(e)[:200]); continue
        open('out/'+os.path.basename(p),'wb').write(o); print(os.path.basename(p)[:40],os.path.getsize(p),'->',len(o),{k:v for k,v in r.items() if 'version' not in k})
    print(round(time.time()-t),'s')
