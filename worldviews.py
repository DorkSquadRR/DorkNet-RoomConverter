"""Object world (AssetMsg v4+) -> persistence views the 2023 client reads.
 * every view that is only a link to an entity gets its place back as a normal transform
 * shape containers, single shapes and curves live only in the world: they become Maker Pen objects (views) of their own"""
import struct,uuid,collections
import numpy as np
from world import entities,load_world
def bytes_of(o):
    i=0
    def vi(i):
        s=n=0
        while 1:
            x=o[i]; i+=1; n|=(x&127)<<s; s+=7
            if x<128: return n,i
    while i<len(o):
        t,i=vi(i)
        if t&7==0: v,i=vi(i)
        else:
            n,i=vi(i)
            if n>100: return o[i:i+n]
            i+=n
MAKERPEN=uuid.UUID('7c9611ba-39df-4747-8b14-d93cfd65726d').bytes_le
SHAPE_MAX=38                      # RR_Triangle, last kind of the 2023 client (HJGAKPKEFHD)
from utags import tags
def rot(q,v):
    u=np.array(q[:3]); return v+2*np.cross(u,np.cross(u,v)+q[3]*np.array(v))
def mul(a,b):
    X,Y,Z,W=a; x,y,z,w=b; return (W*x+X*w+Y*z-Z*y,W*y-X*z+Y*w+Z*x,W*z+X*y-Y*x+Z*w,W*w-X*x-Y*y-Z*z)
def euler(q):
    """Unity's Quaternion.eulerAngles (Z, X, Y order) in 0..360 degrees"""
    q=np.array(q,float); n=np.linalg.norm(q); x,y,z,w=q/n if n>1e-9 else (0,0,0,1); s=max(-1,min(1,2*(w*x-y*z)))
    if abs(s)>.999999: Y=np.arctan2(2*(w*y-x*z),1-2*(y*y+z*z)); Z=0
    else: Y=np.arctan2(2*(x*z+w*y),1-2*(x*x+y*y)); Z=np.arctan2(2*(x*y+w*z),1-2*(x*x+z*z))
    return [float(np.degrees(a))%360 for a in(np.arcsin(s),Y,Z)]
f=lambda fmt,e,k,d=None: struct.unpack_from('<'+fmt,e[k]) if k in e else d
def newid(*parts): return uuid.uuid5(uuid.UUID(int=0x5d0a),'/'.join(map(str,parts))).bytes_le
class Conv:
    def __init__(s,E): s.E=E; s.memo={}
    def parent(s,i):
        p=f('ii',s.E[i],'AuthoredParentData'); return p[0] if p and p[0] in s.E and p[0]!=i else None
    def local(s,i):
        e=s.E[i]; p=f('7f',e,'AuthoredLocalPoseData',(0,0,0,1,0,0,0)); return p[:4],np.array(p[4:]),(f('f',e,'AuthoredLocalUniformScaleData',(1,)))[0]
    def world(s,i):
        if i in s.memo: return s.memo[i]
        q,p,k=s.local(i); u=s.parent(i); s.memo[i]=(q,p,k)          # the entry also stops a loop
        if u is not None:
            Q,P,K=s.world(u); q,p,k=mul(Q,q),P+rot(Q,p*K),k*K
        s.memo[i]=(q,p,k); return s.memo[i]
    def place(s,t,i):
        q,p,k=s.world(i); d=f('3f',s.E[i],'AuthoredLocalDeformableScaleData'); t.position.x,t.position.y,t.position.z=map(float,p); t.scale=float(k)
        n=float(np.linalg.norm(q)) or 1; t.quaternion_rotation.x,t.quaternion_rotation.y,t.quaternion_rotation.z,t.quaternion_rotation.w=[float(a)/n for a in q]
        return d
def shape(o,c,i,points,rep):
    """fills one ShapeData from entity i; False when it cannot be shown"""
    e=c.E[i]; q,p,k=c.local(i); kind=f('i',e,'PrimitiveShapeData')
    if kind is None and i not in points: return False
    col,mat,uv,ox,oy,oz=f('ii4f',e,'StandardRenderableVisualData',(0,0,0,0,0,0))
    o.shape_color=col; o.shape_material=mat; o.uv_scale=uv; o.uv_offset.x,o.uv_offset.y,o.uv_offset.z=ox,oy,oz
    o.current_local_position.x,o.current_local_position.y,o.current_local_position.z=map(float,p)
    o.current_local_rotation.x,o.current_local_rotation.y,o.current_local_rotation.z=euler(q); o.use_uncompressed_rotation=True
    o.density=f('f',e,'PhysicsMaterialData',(10,))[0]; o.config_flags=f('i',e,'ShapeConfigData',(0,))[0]&7; o.scale=float(k)
    b=newid('shape',i); 
    if hasattr(o.id,'value'): o.id.value=b
    else: o.id=b
    if kind is not None:
        t=kind[0]
        if t>SHAPE_MAX or t<1: rep['shapes of an unknown kind']+=1; return False
        o.shape_type=t; o.mesh_shape_data.aspect_ratio.x,o.mesh_shape_data.aspect_ratio.y,o.mesh_shape_data.aspect_ratio.z=f('3f',e,'AuthoredLocalDeformableScaleData',(1,1,1))
    else:
        h,n,fl=f('fii',e,'SplineShapeData',(1,6,2)); d=o.curve_shape_data; d.tube_height_scale=h; d.tube_ring_points=n; d.flat_shaded=not fl&2; d.new_end_cap_style=not fl&4
        for _,pp,r,sc in sorted(points[i],key=lambda x:x[0]):
            a=d.control_points.add(); a.position.x,a.position.y,a.position.z=pp; a.normal.x,a.normal.y,a.normal.z=map(float,rot(r,(0,0,1))); a.radius=sc[0]
        rep['curves']+=1
    return True
def physics(e):
    """old physics_mode: 0 Environment (solid), 1 Decoration (no collision), 4 Physical (falls, can be picked up)"""
    fl=e.get('PhysicsModelFlagsData',b'\0')[0]; mode=e.get('PhysicsModelCollisionModeData',b'\1')[0]   # mode: 0 off, 1 the shapes, 2 hull
    return 4 if fl&1 else 0 if mode else 1
def settags(v,names):
    t=v.tagged_tool_data.tag_data.tags; t.extend(n for n in names if n not in t)
def apply(r,rep):
    W=load_world(bytes_of(bytes(r.object_model_data))); E=entities(W); T=tags(W,E); c=Conv(E); have={v.encoded_entity_idx for v in r.persistence_views}
    for v in r.persistence_views:
        if v.encoded_entity_idx in E and 'AuthoredLocalPoseData' in E[v.encoded_entity_idx] and not v.HasField('transform'):
            d=c.place(v.transform,v.encoded_entity_idx); rep['tools placed']+=1
            if v.encoded_entity_idx in T: settags(v,T[v.encoded_entity_idx]); rep['tools with their tags']+=1
            if d and any(abs(x-1)>1e-4 for x in d): v.sandbox_deformation_data.deformation.x,v.sandbox_deformation_data.deformation.y,v.sandbox_deformation_data.deformation.z=d
    points=collections.defaultdict(list); kids=collections.defaultdict(list)
    for i,e in E.items():
        if 'SplinePointParentData' in e and 'SplinePointPositionData' in e:
            points[f('ii',e,'SplinePointParentData')[0]].append((f('i',e,'SplinePointOrderData')[0],f('3f',e,'SplinePointPositionData'),f('4f',e,'SplinePointRotationData'),f('3f',e,'SplinePointScaleData',(1,1,1))))
    isshape=lambda i:'PrimitiveShapeData' in E[i] or 'SplineShapeData' in E[i]
    for i in E:
        if isshape(i): kids[c.parent(i)].append(i)
    graphs=set()
    def walk(g):
        graphs.add(g.graph_id.value)
        for h in g.child_graphs: walk(h)
    walk(r.circuit_v2_data.root); root=r.circuit_v2_data.root.graph_id.value
    def view(i):
        v=r.persistence_views.add(); b=newid('container',i); 
        if hasattr(v.id,'value'): v.id.value=b
        else: v.id=b
        v.tool_entity_data.SetInParent(); c.place(v.transform,i); t=v.spawnable_tool_data
        if hasattr(t.prefab_id,'value'): t.prefab_id.value=MAKERPEN
        else: t.prefab_id=MAKERPEN
        v.creation_object_data.team_override=-1; v.creation_object_data.is_frozen=True; v.creation_object_data.interaction_filter_data.SetInParent()
        v.sticky_data.SetInParent(); v.tool_cleanup_data.SetInParent(); settags(v,T.get(i) or ['makerpenobject'])
        board=E[i].get('ObjectBoardNodeData')
        if board and board[16:] in graphs:
            p=v.control_panel_data
            for x,y in((p.control_panel_graph_id,board[16:]),(p.control_panel_parent_graph_id,root)):
                if hasattr(x,'value'): x.value=y
            if isinstance(p.control_panel_graph_id,bytes): p.control_panel_graph_id=board[16:]; p.control_panel_parent_graph_id=root
        d=v.shape_container_data; d.physics_mode=physics(E[i]); o=E[i].get('OMShapeContainerData')
        if o: d.can_modify_with_circuits=bool(o[0]); d.optimize_colliders=bool(o[1])
        return v,d
    for i,e in list(E.items()):
        if 'OMShapeContainerData' in e:
            v,d=view(i); n=0
            # shapes hang below the container, sometimes with another entity in between
            for j in kids.get(i,[]):
                o=d.shape_collection.shapes.add()
                if shape(o,c,j,points,rep): n+=1
                else: del d.shape_collection.shapes[-1]
            rep['shape containers']+=1; rep['shapes']+=n
            if not n: del r.persistence_views[-1]; rep['empty containers left out']+=1
    for u,L in kids.items():
        if u is not None and 'OMShapeContainerData' in E[u]: continue
        for j in L:                 # a shape that stands alone, or hangs on another kind of object
            v,d=view(j); o=d.shape_collection.shapes.add()
            if not shape(o,c,j,points,rep): del r.persistence_views[-1]; continue
            # the object takes over place and size, the shape sits in its middle
            o.current_local_position.x=o.current_local_position.y=o.current_local_position.z=0; o.current_local_rotation.x=o.current_local_rotation.y=o.current_local_rotation.z=0; o.scale=1; rep['shapes that stood alone']+=1
