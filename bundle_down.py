"""Rewrites a Rec Room Studio bundle baked with Unity 2021/6000 into the Unity 2020.3.33f1 layout (what our client can read).
Every object is read through its own type tree and written through the 2020.3 type tree of the same class."""
import os,json,struct,pickle,io,sys,collections,time,re,copy
import UnityPy
from UnityPy.streams import EndianBinaryReader,EndianBinaryWriter
from UnityPy.helpers import TypeTreeHelper
from UnityPy.helpers.TypeTreeNode import TypeTreeNode
from UnityPy.enums import ClassIDType
DATA=os.environ.get('CONVERTER_DATA') or os.path.join(os.path.dirname(os.path.abspath(__file__)),'data')
T,NM=pickle.load(open(DATA+'/templates.pkl','rb'))
BYCLASS={k[0]:v for k,v in T.items() if k[0]!=114}
BYSCRIPT={NM[k[1]]:(k[1],)+v for k,v in T.items() if k[0]==114 and isinstance(NM.get(k[1]),tuple)}
REF=pickle.load(open(DATA+'/reftypes.pkl','rb')) # the event classes of a RecRoomObject
SHADERS=pickle.load(open(DATA+'/shaders.pkl','rb')) # Unity 2020 versions of the shaders that sit inside bundles
_nodes={}
def node(blob):
    if blob not in _nodes: _nodes[blob]=TypeTreeNode.parse_blob(EndianBinaryReader(blob,'<'),22)
    return _nodes[blob]
KNOWN={'cab-37d39b4e616f1d3ae824828edcae90c9','cab-4b4c9b4e59f8afd72f102a88175d9ad1'} # shared shader bundle of the v5 and v3 bakes
SHADERCAB='archive:/CAB-024d4c49f7ea7d9a657848bfc1c1dfb0/CAB-024d4c49f7ea7d9a657848bfc1c1dfb0'
def same(a,b):
    k=(id(a),id(b))
    if k in _same: return _same[k]
    r=a.m_Type==b.m_Type and a.m_Name==b.m_Name and len(a.m_Children)==len(b.m_Children) and all(same(x,y) for x,y in zip(a.m_Children,b.m_Children))
    _same[k]=r; return r
_same={}
# values of fields that only the old layout has, taken from the real v1 bakes
FIXED={'Texture2D.m_ForcedFallbackFormat':4,'Cubemap.m_ForcedFallbackFormat':4,'LightingSettings.m_GIWorkflowMode':1,
 'Bloom.scatter.max':1.0,'Bloom.tint.showEyeDropper':1,'ColorAdjustments.colorFilter.hdr':1,'ColorAdjustments.colorFilter.showEyeDropper':1,
 'ColorAdjustments.hueShift.min':-180.0,'ColorAdjustments.hueShift.max':180.0,'Light.m_Shape':0}
for k in('ColorAdjustments.contrast','ColorAdjustments.saturation','WhiteBalance.temperature','WhiteBalance.tint'): FIXED[k+'.min']=-100.0;FIXED[k+'.max']=100.0
for a in('red','green','blue'):
    for b in('Red','Green','Blue'): FIXED['ChannelMixer.%sOut%sIn.min'%(a,b)]=-200.0;FIXED['ChannelMixer.%sOut%sIn.max'%(a,b)]=200.0
def default(n):
    t=n.m_Type
    if t=='string': return ''
    if t=='TypelessData': return b''
    if n.m_Children and n.m_Children[0].m_Type=='Array': return []
    if t=='pair': return tuple(default(c) for c in n.m_Children)
    if n.m_Children: return {c.m_Name:default(c) for c in n.m_Children}
    return False if t=='bool' else 0.0 if t in('float','double') else 0
class Conv:
    def __init__(s): s.kind=collections.Counter(); s.drop=collections.Counter(); s.add=collections.Counter()
    def conv(s,v,o,n,path):
        """v read with node o -> value for node n"""
        if same(o,n): return v
        if not n.m_Children or n.m_Type in('string','TypelessData'):
            if o.m_Children and o.m_Type!=n.m_Type: return default(n)
            if n.m_Type=='float': return float(v)
            if n.m_Type=='bool': return bool(v)
            if n.m_Type!='string' and not isinstance(v,int): s.kind[path+' '+o.m_Type+'->'+n.m_Type]+=1; return int(v) if isinstance(v,float) else default(n)
            return v
        if n.m_Children[0].m_Type=='Array':
            if not(o.m_Children and o.m_Children[0].m_Type=='Array'): return default(n)
            a,b=o.m_Children[0].m_Children[1],n.m_Children[0].m_Children[1]
            if same(a,b): return v
            if b.m_Type in('UInt8','char') or a.m_Type in('UInt8','char'): return v
            return [s.conv(x,a,b,path+'[]') for x in v]
        if n.m_Type=='pair':
            return tuple(s.conv(x,a,b,path) for x,a,b in zip(v,o.m_Children,n.m_Children))
        if not isinstance(v,dict): return default(n)
        oc={c.m_Name:c for c in o.m_Children}; r={}
        for c in n.m_Children:
            q=path+'.'+c.m_Name
            if c.m_Name in oc: r[c.m_Name]=s.conv(v[c.m_Name],oc[c.m_Name],c,q)
            else: r[c.m_Name]=FIXED[q] if q in FIXED else default(c); s.add[q]+=q not in FIXED
        nn={c.m_Name for c in n.m_Children}
        for k in oc:
            if k not in nn: s.drop[path+'.'+k]+=1
        return r
def fix(cls,old,new):
    """meaning changes that a plain field copy misses"""
    if cls=='Material':
        k=list(old.get('m_ValidKeywords',[]))+list(old.get('m_InvalidKeywords',[]))
        if 'm_ShaderKeywords' in new and k: new['m_ShaderKeywords']=' '.join(sorted(k))
    elif cls=='AnimationClip':
        # Unity 6 counts switching curves (pictures, on/off) apart; Unity 2020 crashes when they are left out of the count
        a,b=(x['m_MuscleClip']['m_Clip']['data']['m_StreamedClip'] for x in(old,new))
        if a.get('discreteCurveCount') and 'discreteCurveCount' not in b: b['curveCount']=a['curveCount']+a['discreteCurveCount']
    elif cls=='MonoScript':
        if not new['m_AssemblyName'].endswith('.dll'): new['m_AssemblyName']+='.dll'
        t=BYSCRIPT.get((new['m_AssemblyName'],new['m_Namespace'],new['m_ClassName']))
        if t:
            h=t[1]
            for i in range(16): new['m_PropertiesHash']['bytes[%d]'%i]=h[i]
    elif cls=='TMP_FontAsset':
        if 'm_Material' in old and not new['material']['m_PathID']: new['material']=old['m_Material']
    elif cls=='Volume':
        if 'm_IsGlobal' in old: new['isGlobal']=old['m_IsGlobal']
    elif cls in('PreloadData','AssetBundle') and 'm_Dependencies' in new:
        new['m_Dependencies']=[SHADERCAB[-36:].lower() if d.lower() in KNOWN else d for d in new['m_Dependencies']]
    elif cls in('Texture2D','Cubemap'):
        if 'm_IgnoreMipmapLimit' in old: new['m_IgnoreMasterTextureLimit']=old['m_IgnoreMipmapLimit']
    return new
GLASS=json.load(open(DATA+'/glass.json'))   # a see-through "Rec Room Studio/Lit" material
def oldshader(x):
    """materials of the two shaders this client does not know become a see-through Lit one in the same colour"""
    k=x['shaderName']
    if k not in('Rec Room Studio/Water','Rec Room Studio/Holographic'): return x
    n=copy.deepcopy(GLASS); n['material']=x['material']; get=lambda w:{a['name']:a['value'] for a in x[w]}; tex,flo,vec,col=[get(w) for w in('texProps','floatProps','vecProps','colorProps')]
    base=col.get('_BaseColor') or col.get('_Color') or next(iter(col.values()),{'r':.5,'g':.6,'b':.7,'a':1.0}); base=dict(base)
    if 'Water' in k:
        deep=col.get('_DepthColor',base); base={c:(base[c]+deep[c])/2 for c in 'rgb'}; base['a']=.85
    else: base['a']=min(base.get('a',1),.5)
    def put(w,name,v):
        for a in n[w]:
            if a['name']==name: a['value']=v
    for c in('_BaseColor','_Color'): put('colorProps',c,base)
    if 'Holo' in k: put('colorProps','_EmissionColor',{**base,'a':1.0})
    for name in('_BaseMap','_BumpMap'):
        if tex.get(name,{}).get('m_PathID'):
            put('texProps',name,tex[name]); put('vecProps',name,vec.get(name,{'x':1.0,'y':1.0,'z':0.0,'w':0.0}))
            if name=='_BaseMap': put('texProps','_MainTex',tex[name])
    put('floatProps','_BumpScale',flo.get('_BumpScale',1.0)); put('floatProps','_Smoothness',flo.get('_Smoothness',.8)); put('floatProps','_Glossiness',flo.get('_Smoothness',.8))
    return n
def cut(n,name):
    return TypeTreeNode(m_Children=[c for c in n.m_Children if c.m_Name!=name],**{k:getattr(n,k) for k in('m_Level','m_Type','m_Name','m_ByteSize','m_Version','m_TypeFlags','m_Index','m_MetaFlag','m_RefTypeHash')})
def text(s):
    b=s.encode(); return struct.pack('<i',len(b))+b+b'\0'*(-len(b)%4)
def recroomobject(C,o,v,a,n,sf,info,go=None):
    """Unity 2020 numbers the managed references and writes them behind the object; 2021+ has a list with 64 bit ids"""
    R={r['rid']:r for r in v['references']['RefIds']}; ev=[]
    for u in v['unityEvents']:
        r=R.get(u['rid'])
        if r and r['type']['class'] in REF: ev.append(r)
        elif r: info['events dropped'][r['type']['class']]+=1
    info['studio functions dropped']+=len(v.get('studioFunctions',{}).get('array',[]))
    w=C.conv({**v,'unityEvents':[]},cut(a,'references'),cut(n,'references'),'RecRoomObject'); k=cut(cut(n,'references'),'unityEvents')
    assert [c.m_Name for c in n.m_Children[-2:]]==['unityEvents','references']
    O=EndianBinaryWriter(endian='<'); TypeTreeHelper.write_typetree(w,k,O,sf); O.align_stream(4); b=O.bytes
    b+=struct.pack('<i',len(ev))+b''.join(struct.pack('<i',i) for i in range(len(ev)))+struct.pack('<i',1)
    for r in ev:
        c=r['type']['class']; q=REF[c]; old=next(x for x in sf.ref_types if x.m_ClassName==c); new=node(q[2])
        O=EndianBinaryWriter(endian='<'); TypeTreeHelper.write_typetree(C.conv(repoint(r['data'],old.node,go) if go else r['data'],old.node,new,c),new,O,sf); O.align_stream(4)
        b+=text(c)+text(q[3])+text(q[4])+O.bytes
    o.set_raw_data(b+text('Terminus')+text('UnityEngine.DMAT')+text('FAKE_ASM'))
def prefabs(v,sf,byname,scr,info):
    """2023 finds a spawnable Studio prefab by its RecRoomObject, later versions by the game object"""
    for p in v['prefabs']:
        g=p.get('prefabRoot')
        if not g or p['Prefab']['m_PathID']: continue
        s=sf if not g['m_FileID'] else byname.get(last(sf.externals[g['m_FileID']-1].path)); o=s and s.objects.get(g['m_PathID'])
        if not o: continue
        for c in o.read_typetree()['m_Component']:
            c=c['component'] if isinstance(c,dict) else c[1]; q=s.objects.get(c['m_PathID'])
            if q and q.type.name=='MonoBehaviour' and (scr.get(q.serialized_type.script_id) or ' ')[-1]=='RecRoomObject': p['Prefab']={'m_FileID':g['m_FileID'],'m_PathID':c['m_PathID']}; info['prefabs']+=1
def cabs(b): return [n for n,f in b.files.items() if hasattr(f,'types')]
def last(p): return p.split('/')[-1]
_pp={}
def haspp(n):
    k=id(n)
    if k not in _pp: _pp[k]=n.m_Type.startswith('PPtr<') or any(haspp(c) for c in n.m_Children or [])
    return _pp[k]
def repoint(v,n,f):
    """f((file id, path id)) -> new pair, for every reference inside v"""
    if not haspp(n): return v
    if n.m_Type.startswith('PPtr<'):
        if not v['m_PathID']: return v
        a,b=f(v['m_FileID'],v['m_PathID']); return {'m_FileID':a,'m_PathID':b}
    if n.m_Children and n.m_Children[0].m_Type=='Array':
        e=n.m_Children[0].m_Children[1]; return [repoint(x,e,f) for x in v]
    if n.m_Type=='pair': return tuple(repoint(x,c,f) for x,c in zip(v,n.m_Children))
    if isinstance(v,dict): return {**v,**{c.m_Name:repoint(v[c.m_Name],c,f) for c in n.m_Children if c.m_Name in v and haspp(c)}}
    return v
FIRST=['PreloadData','AssetBundle','Material','Texture2D','Texture3D','Texture2DArray','CustomRenderTexture','RenderTexture','Shader','ComputeShader','ShaderVariantCollection','Mesh','AnimationClip','AudioClip','Cubemap','Font','PhysicMaterial','MonoScript']
class Flat:
    """All side files go into the main asset file, the way the 2020 bakes look: one file, scripts numbered before everything that uses them"""
    def __init__(s,b,main,scr):
        s.b=b; F=s.F={k:f for k,f in b.files.items() if hasattr(f,'types')}; s.shared=next((k for k in F if k.endswith('.sharedAssets')),None) or main; s.scene=[k for k in F if k.startswith(main) and k!=s.shared]
        s.gone=[k for k in F if k!=s.shared and k not in s.scene]; s.map={}; L=[]; scripts={}
        for k in [s.shared]+s.gone:
            for o in F[k].objects.values():
                c=o.type.name
                if c in('PreloadData','AssetBundle') and k!=s.shared: continue
                if c=='MonoBehaviour' and o.serialized_type.script_type_index<0: continue # a shell without a script: Unity 2020 crashes on it
                if c=='MonoScript':
                    m=o.read_typetree(); q=(m['m_AssemblyName'].replace('.dll',''),m['m_Namespace'],m['m_ClassName'])
                    if q in scripts: s.map[(k,o.path_id)]=scripts[q]; continue
                    scripts[q]=(k,o.path_id)
                L.append((FIRST.index(c) if c in FIRST else 50 if c not in('MonoBehaviour',) else 60 if k!=s.shared else 70,0 if k==s.shared else 1,c,k,o.path_id,o))
        L.sort(key=lambda x:x[:5]); s.list=L; new={(k,i):n for n,(_,_,_,k,i,_) in enumerate(L,1)}
        s.map={**new,**{a:new[z] for a,z in s.map.items()}}
        s.ext={}; keep=[]; 
        for k in [s.shared]+s.gone:
            for x in F[k].externals:
                if last(x.path) not in F and x.path not in [y.path for y in keep]: keep.append(x)
        s.keep=keep; at={x.path:i+1 for i,x in enumerate(keep)}; s.own={}
        for k in F:
            if k in s.scene:
                e=[x for x in F[k].externals if last(x.path)==s.shared or last(x.path) not in F]
                if not any(last(x.path)==s.shared for x in e): y=copy.copy(F[k].externals[0]); y.path='archive:/%s/%s'%(main,s.shared); e.append(y)
                s.own[k]=e; i={x.path:n+1 for n,x in enumerate(e)}; home=next(n+1 for n,x in enumerate(e) if last(x.path)==s.shared)
            else: i,home=at,0
            s.ext[k]=[(last(x.path),i.get(x.path),home) for x in F[k].externals]
    def f(s,k):
        """translator for the references of file k"""
        E=s.ext[k]; M=s.map; inner=k not in s.scene
        def g(a,b):
            if a==0:
                if not inner: return 0,b
                n=M.get((k,b)); return (0,n) if n else (0,0)
            name,i,home=E[a-1]
            if name in s.F:
                if name in s.scene: return 0,b
                n=M.get((name,b)); return (home,n) if n else (0,0)
            return i,b
        return g
    def finish(s,deps):
        T=s.F[s.shared]; types=[]; ix={}; st=[]; sx={}
        for k in [s.shared]+s.gone:
            f=s.F[k]; g=s.f(k)
            for t in f.types:
                if t.class_id==114 and t.script_type_index<0: continue
                q=(t.class_id,t.script_id,t.old_type_hash)
                if q not in ix:
                    if t.script_type_index is not None and t.script_type_index>=0:
                        z=f.script_types[t.script_type_index]; r=g(z.local_serialized_file_index,z.local_identifier_in_file)
                        if r not in sx: y=copy.copy(z); y.local_serialized_file_index,y.local_identifier_in_file=r; sx[r]=len(st); st.append(y)
                        t.script_type_index=sx[r]
                    ix[q]=len(types); types.append(t)
                else: deps[id(types[ix[q]])]=deps.get(id(types[ix[q]]),set())|deps.get(id(t),set())
        for k in s.scene:
            f=s.F[k]; g=s.f(k)
            for z in f.script_types: z.local_serialized_file_index,z.local_identifier_in_file=g(z.local_serialized_file_index,z.local_identifier_in_file)
            f.externals=s.own[k]
        rt={x.m_ClassName:x for k in [s.shared]+s.gone for x in s.F[k].ref_types or []}
        for i,x in enumerate(rt.values()): x.script_type_index=-1 if False else x.script_type_index
        O={}
        for n,(_,_,_,k,_,o) in enumerate(s.list,1):
            if o.data is None: o.data=bytes(o.get_raw_data())
            t=o.serialized_type; o.path_id=n; o.type_id=ix[(t.class_id,t.script_id,t.old_type_hash)]; o.assets_file=T; O[n]=o
        T.objects=O; T.types=types; T.script_types=st; T.externals=s.keep; T.ref_types=list(rt.values())
        for k in s.gone: del s.b.files[k]
def convert(data,subs=()):
    """data = the main bundle, subs = the side bundles (sub/ref) of the same save; all needed ones end up inside the main file"""
    E=[UnityPy.load(io.BytesIO(data))]; b=E[0].file; C=Conv(); info=dict(kept=set(),**{'events dropped':collections.Counter(),'studio functions dropped':0,'prefabs':0},failed=[],merged=0,shaders=collections.Counter())
    main=next(iter(b.files)).split('.')[0]; pool={}
    for s in subs:
        E.append(UnityPy.load(io.BytesIO(s))); q=E[-1].file
        for n in cabs(q): pool.setdefault(n,q)
    todo=[last(x.path) for n in cabs(b) for x in b.files[n].externals]
    while todo:
        n=todo.pop()
        if n in pool and n not in b.files:
            q=pool[n]; info['merged']+=1
            for k,f in q.files.items():
                if k not in b.files: b.files[k]=f
            todo+=[last(x.path) for m in cabs(q) for x in q.files[m].externals]
    inside=set(b.files); low={k.lower() for k in inside}
    def home(p): return 'archive:/%s/%s'%(main,last(p)) if p.startswith('archive:/') and last(p) in inside else p
    byname={k:f for k,f in b.files.items() if hasattr(f,'types')}; scr={}
    for sf in byname.values():
        for o in sf.objects.values():
            if o.type.name=='MonoBehaviour' and o.serialized_type.script_id not in scr:
                r=o.read_typetree()['m_Script']; g=sf if not r['m_FileID'] else byname.get(last(sf.externals[r['m_FileID']-1].path)); m=g and g.objects.get(r['m_PathID'])
                if m is None or m.type.name!='MonoScript': scr[o.serialized_type.script_id]=None; continue
                m=m.read_typetree(); x=m['m_AssemblyName']; scr[o.serialized_type.script_id]=(x if x.endswith('.dll') else x+'.dll',m['m_Namespace'],m['m_ClassName'])
    flat=Flat(b,main,scr) if info['merged'] else None; maps=[]; mainmap=None; deps={}
    for name,sf in byname.items():
        new=[]; go=flat.f(name) if flat else None
        for t in sf.types:
            if t.class_id==114:
                q=BYSCRIPT.get(scr.get(t.script_id)); tpl=q and (q[1],q[2],q[0])
            else:
                q=BYCLASS.get(t.class_id); tpl=q and (q[0],q[1],None)
            new.append(tpl)
        for i,t in enumerate(sf.types):
            if new[i] is None: info['kept'].add(str(scr.get(t.script_id)) if t.class_id==114 else ClassIDType(t.class_id).name)
        idx={id(t):i for i,t in enumerate(sf.types)}; done={}
        for o in sf.objects.values():
            ti=idx[id(o.serialized_type)]; tpl=new[ti]; c=o.type.name; a=o.serialized_type.node
            sc=scr.get(o.serialized_type.script_id) if c=='MonoBehaviour' else None; cls=sc[2] if sc else c
            n=node(tpl[1]) if tpl else a; move=go is not None and haspp(a)
            big=c in('Texture2D','Cubemap','Mesh','AudioClip','Texture3D','Texture2DArray','VideoClip')
            if not move and (tpl is None or same(a,n)) and not big and cls!='MaterialMapAsset' and c not in('Material','MonoScript','PreloadData','AssetBundle','Shader'): continue
            v=o.read_typetree()
            if c=='Shader':
                s=v['m_ParsedForm']['m_Name']; q=SHADERS.get(s) or SHADERS['Legacy Shaders/Particles/Additive (Soft)' if 'article' in s else 'Unlit/Texture']; info['shaders'][s if s in SHADERS else s+' (stand-in)']+=1; o.set_raw_data(q[0]); continue
            if big and flat:
                for k,j in(('m_StreamData','path'),('m_Resource','m_Source'),('m_ExternalResources','m_Source')):
                    if isinstance(v.get(k),dict) and v[k].get(j): v[k][j]=home(v[k][j])
            if 'm_Dependencies' in v: v['m_Dependencies']=[d for d in v['m_Dependencies'] if last(d).lower() not in low]
            if cls=='RecRoomObjectPrefabRegistryAsset': prefabs(v,sf,byname,scr,info)
            if move: v=repoint(v,a,go)
            if move and c=='GameObject': v['m_Component']=[x for x in v['m_Component'] if (x['component'] if isinstance(x,dict) else x[1])['m_PathID']]
            if move and c=='PreloadData': v['m_Assets']=[p for p in v['m_Assets'] if p['m_FileID']]
            if isinstance(v.get('entries'),list) and v['entries'] and 'shaderName' in v['entries'][0]:
                info['water']=info.get('water',0)+sum(e['shaderName'].endswith(('/Water','/Holographic')) for e in v['entries']); v['entries']=[oldshader(e) for e in v['entries']]
            raw=o.get_raw_data()
            try:
                if cls=='RecRoomObject' and tpl: recroomobject(C,o,v,a,n,sf,info,go); done.setdefault(ti,[]).append((o,raw)); continue
                if not tpl: o.save_typetree(v,a); continue
                w=fix(cls,v,C.conv(v,a,n,cls))
                if cls=='MaterialMapAsset' and flat:
                    if name==flat.shared: mainmap=(o,w,n)
                    else: maps.append(w)
                o.save_typetree(w,n)
            except Exception as x:
                new[ti]=None; info['failed'].append((c,sc,repr(x)[:90]))
                for z,r0 in done.pop(ti,[]): z.set_raw_data(r0)
                continue
            done.setdefault(ti,[]).append((o,raw))
        for t,tpl in zip(sf.types,new):
            if tpl: t.node=node(tpl[1]); t.old_type_hash=tpl[0]; t.script_id=tpl[2] if t.class_id==114 else t.script_id
        for u in sf.types: deps[id(u)]={sf.ref_types[i].m_ClassName for i in u.type_dependencies or () if sf.ref_types[i].m_ClassName in REF}
        if sf.ref_types:
            sf.ref_types=[x for x in sf.ref_types if x.m_ClassName in REF]
            for x in sf.ref_types:
                q=REF[x.m_ClassName]; x.old_type_hash,x.script_id,x.node=q[0],q[1],node(q[2])
        sf.unity_version='2020.3.33f1'; sf.mark_changed()
    if mainmap and maps:
        o,w,n=mainmap; seen={(e['material']['m_FileID'],e['material']['m_PathID']) for e in w['entries']}
        for m in maps:
            for e in m['entries']:
                k=(e['material']['m_FileID'],e['material']['m_PathID'])
                if k[1] and k not in seen: seen.add(k); w['entries'].append(e); info['extra materials']=info.get('extra materials',0)+1
        o.save_typetree(w,n)
    if flat: flat.finish(deps)
    for sf in b.files.values():
        if not hasattr(sf,'types'): continue
        at={x.m_ClassName:i for i,x in enumerate(sf.ref_types or [])}
        for u in sf.types: u.type_dependencies=tuple(sorted(at[c] for c in deps.get(id(u),()) if c in at))
    for sf in b.files.values():
        for x in getattr(sf,'externals',[]):
            if re.match(r'archive:/CAB-[0-9a-f]{32}/CAB-[0-9a-f]{32}$',x.path) and last(x.path) not in b.files:
                info.setdefault('ext',set()).add(last(x.path))
                if last(x.path).lower() in KNOWN: x.path=SHADERCAB
    b.version=7; b.version_engine='2020.3.33f1'
    out=b.save(packer=(67,65))
    info['kind']=C.kind; info['drop']=C.drop; info['add']=C.add
    return out,info
