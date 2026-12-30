"""Makes archived rooms ready for the 2023.03.21 game.

  python convert.py <room folder, zip, or folder full of rooms> [-o out folder] [--history] [--search folder ...] [--index share_index.json]

A room folder has room.json and <sub-room>__<id>/saves/<save>__data.room, or (an export) RoomDetails.json and
SubRooms/<name>/Subroom.json with a .room file. The result is one zip per room, for the
admin page "Import rooms". Nothing is changed in the input. What was lost is written to <room>.txt next to the zip.
  --history   also converts the older saves (by default only the newest save of every sub-room)
  --search    other folders to look in when the Studio bundle of a save is missing (found by save number)
  --index     a file list made earlier ([[path,size],...]), so --search does not have to walk a network share"""
import argparse,collections,io,json,os,re,sys,tempfile,time,uuid,zipfile
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from downgrade import downgrade,SCENE
MAIN=re.compile(r'(\d+)__bundle_t(\d)(?:_v(\d))?\.assetbundle$'); SIDE=re.compile(r'(\d+)__(?:sub|ref|refid_)\w*_t0(_v\d)?\.assetbundle$')
def read(p):
    with open(p,'rb') as f: return f.read()
class Finder:
    """bundles by save number, for saves whose own folder has none"""
    def __init__(s,folders,index):
        s.by=collections.defaultdict(list)
        def add(p):
            m=re.match(r'(\d+)__.*_t0(_v\d)?\.assetbundle$',p.rsplit('/',1)[-1])
            if m: s.by[m[1]].append(p)
        if index:
            for p,_ in json.load(open(index,encoding='utf-8')): add(p)
        for f in folders:
            for d,_,L in os.walk(f):
                for n in L: add(d.replace('\\','/')+'/'+n)
    def folder(s,save):
        for p in s.by.get(str(save),()):
            if '.zip' not in p.lower() and MAIN.match(p.rsplit('/',1)[-1]) and os.path.exists(p): return os.path.dirname(p)
def bundle(folder,save):
    """-> (bytes, note) of a Unity 2020.3 bundle for Windows, or (None, why not)"""
    files=os.listdir(folder); own={m[3] or '5':f for f in files for m in [MAIN.match(f)] if m and m[1]==str(save) and m[2]=='0'}
    if not own: return None,'no bundle'
    if '1' in own: return read(folder+'/'+own['1']),'made for this game'
    pick=max(own); side=[f for f in files for m in [SIDE.match(f)] if m and m[1]==str(save)]
    newest=max((SIDE.match(f)[2] or '' for f in side),default=''); side=[f for f in side if (SIDE.match(f)[2] or '')==newest]
    from bundle_down import convert
    with ThreadPoolExecutor(8) as ex: extra=list(ex.map(lambda f:read(folder+'/'+f),side))
    data,info=convert(read(folder+'/'+own[pick]),extra); return data,'converted from version %s with %d side bundles'%(pick,len(side))
def room(folder,out,finder,history=False):
    d=json.load(open(folder+'/room.json',encoding='utf-8')); root=os.path.basename(folder.rstrip('/')); log=[]; bad=0
    os.makedirs(out,exist_ok=True); target=os.path.join(out,root+'.zip'); part=target+'.part'
    with zipfile.ZipFile(part,'w',zipfile.ZIP_DEFLATED,compresslevel=1) as Z:
        ids={}
        for sub in sorted(os.listdir(folder)):
            sv='%s/%s/saves'%(folder,sub)
            if not os.path.isdir(sv): 
                # photos, promo pictures, manifest
                for a,_,L in os.walk(folder+'/'+sub) if os.path.isdir(folder+'/'+sub) else [(folder,0,[sub] if sub!='room.json' else [])]:
                    for n in L: p=a.replace('\\','/')+'/'+n; Z.write(p,root+p[len(folder):],zipfile.ZIP_STORED)
                continue
            files=os.listdir(sv); saves=sorted({int(f.split('__')[0]) for f in files if f.endswith('__data.room')})
            if not saves: log.append('%s: no saves'%sub); continue
            for save in (saves if history else saves[-1:]):
                try: blob,rep,chips=downgrade(read('%s/%d__data.room'%(sv,save)))
                except Exception as e: bad+=1; log.append('%s save %d: COULD NOT BE CONVERTED, left out (%r)'%(sub,save,e)); continue
                Z.writestr('%s/%s/saves/%d__data.room'%(root,sub,save),blob); side='%s/%d.json'%(sv,save)
                j=json.load(open(side,encoding='utf-8')) if os.path.exists(side) else {}
                sid=int(sub.rsplit('__',1)[-1]) if sub.rsplit('__',1)[-1].isdigit() else None
                j.setdefault('SubRoomDataSaveId',save); j.setdefault('DataBlob','%d.room'%save)
                if sid is not None: j.setdefault('SubRoomId',sid)
                note='no Studio scenery'
                if save==saves[-1]:
                    where,num=sv,save
                    if j.get('UnityAssetId') and not any(MAIN.match(f) and f.startswith('%d__'%save) for f in files):
                        where=finder.folder(save); 
                        if where is None:                      # an older save may still have the scenery
                            older=[int(m[1]) for f in files for m in [MAIN.match(f)] if m and m[2]=='0' and int(m[1])<save]
                            if older: where,num=sv,max(older)
                    elif not any(MAIN.match(f) and f.startswith('%d__'%save) for f in files): where=None
                    data=None
                    if where:
                        try: data,note=bundle(where,num)
                        except Exception as e: note='STUDIO BUNDLE COULD NOT BE CONVERTED (%r)'%e; bad+=1
                        if where!=sv and data: note+=', found in '+where
                        if num!=save and data: note+=', from save %d'%num
                    elif j.get('UnityAssetId'): note='STUDIO BUNDLE IS MISSING, the scenery stays empty'
                    if data:
                        Z.writestr('%s/%s/saves/%d__bundle_t0_v1.assetbundle'%(root,sub,save),data,zipfile.ZIP_STORED)
                        # the game keeps a bundle under its asset id: a changed file needs a new one, the same every time
                        if 'made for' in note:                 # the Quest game loads its own file, and it is there when this one is
                            for f in os.listdir(where):
                                m=MAIN.match(f)
                                if m and m[1]==str(num) and m[2]!='0' and m[3]=='1': Z.write(where+'/'+f,'%s/%s/saves/%d__bundle_t%s_v1.assetbundle'%(root,sub,save,m[2]),zipfile.ZIP_STORED)
                        else: j['UnityAssetId']=str(uuid.uuid5(uuid.UUID(int=0x5d0a),'%s/%d'%(sub,save)))
                    else: j['UnityAssetId']=None
                    ids[sid]=j['UnityAssetId']
                Z.writestr('%s/%s/saves/%d.json'%(root,sub,save),json.dumps(j))
                for f in files:                                # pictures and holotars of this save
                    if f.startswith('%d__ref_'%save) and not f.endswith('.assetbundle'): Z.write(sv+'/'+f,'%s/%s/saves/%s'%(root,sub,f),zipfile.ZIP_STORED)
                log.append('%s save %d: %s; %s'%(sub,save,note,', '.join('%s %s'%(k,v) for k,v in rep.items() if v)))
                if chips: log.append('    chips this game does not have: '+', '.join('%s x%d'%x for x in chips.most_common()))
        for s in d.get('SubRooms') or []:
            i=int(s.get('SubRoomId') or 0); s['UnitySceneId']=SCENE.get(s.get('UnitySceneId'),s.get('UnitySceneId')); s['CurrentSave']=None
            if i in ids: s['UnityAssetId']=ids[i]
        Z.writestr(root+'/room.json',json.dumps(d))
    os.replace(part,target); open(os.path.join(out,root+'.txt'),'w',encoding='utf-8').write('\n'.join(log)+'\n'); return target,log,bad
def export(folder,out,finder,history=False):
    """the other archive format: RoomDetails.json, SubRooms/<name>/Subroom.json + <name>.room. It never has Studio bundles."""
    root=os.path.basename(folder.rstrip('/')); log=[]; bad=0; os.makedirs(out,exist_ok=True); target=os.path.join(out,root+'.zip'); part=target+'.part'
    with zipfile.ZipFile(part,'w',zipfile.ZIP_DEFLATED,compresslevel=1) as Z:
        for a,_,L in os.walk(folder):
            a=a.replace('\\','/'); rel=a[len(folder):].strip('/').split('/'); old='History' in rel
            if old and not history: continue
            for n in sorted(L):
                p=a+'/'+n; name='Rooms/%s%s'%(root,p[len(folder):])
                if n.endswith('.room') and rel[0]=='SubRooms':
                    try: blob,rep,chips=downgrade(read(p))
                    except Exception as e: bad+=1; log.append('%s %s: COULD NOT BE CONVERTED, left out (%r)'%(rel[1],n,e)); continue
                    Z.writestr(name,blob); log.append('%s%s: %s'%(rel[1],' '+n if old else '',', '.join('%s %s'%(k,v) for k,v in rep.items() if v) or 'nothing to change'))
                    if chips: log.append('    chips this game does not have: '+', '.join('%s x%d'%x for x in chips.most_common()))
                elif n=='Subroom.json':
                    j=json.load(open(p,encoding='utf-8-sig')); j['UnitySceneId']=SCENE.get(j.get('UnitySceneId'),j.get('UnitySceneId'))
                    if j.get('UnityAssetId') or (j.get('CurrentSave') or {}).get('UnityAssetId'): log.append('%s: STUDIO BUNDLE IS MISSING, the scenery stays empty'%rel[1])
                    Z.writestr(name,json.dumps(j))
                else: Z.write(p,name,zipfile.ZIP_STORED if n.rsplit('.',1)[-1].lower() in('jpg','png','jpeg') else None)
    os.replace(part,target); open(os.path.join(out,root+'.txt'),'w',encoding='utf-8').write('\n'.join(log)+'\n'); return target,log,bad
def find(src):
    """-> [(folder, function)] of every room in src"""
    L=[(d.replace('\\','/').rstrip('/'),room if 'room.json' in f else export) for d,_,f in os.walk(src) if 'room.json' in f or 'RoomDetails.json' in f]
    return [x for x in L if x[1] is export or any(os.path.isdir('%s/%s/saves'%(x[0],s)) for s in os.listdir(x[0]))]
def main():
    a=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument('source'); a.add_argument('-o','--out',default='converted'); a.add_argument('--history',action='store_true'); a.add_argument('--search',action='append',default=[]); a.add_argument('--index')
    o=a.parse_args(); finder=Finder(o.search,o.index); tmp=None; src=o.source.replace('\\','/').rstrip('/')
    if src.lower().endswith('.zip'):
        tmp=tempfile.TemporaryDirectory(prefix='room-'); zipfile.ZipFile(src).extractall(tmp.name); src=tmp.name.replace('\\','/')
    rooms=find(src)
    if not rooms: sys.exit('no room found in '+src)
    fail=0
    for r,how in rooms:
        t=time.time()
        try: z,log,bad=how(r,o.out,finder,o.history); fail+=bad>0; print('%s  %.1f MB, %d s%s'%(z,os.path.getsize(z)/1e6,time.time()-t,'  LOOK AT THE .txt, %d problems'%bad if bad else ''),flush=True)
        except Exception as e: fail+=1; print('%s FAILED: %r'%(r,e),flush=True)
    if tmp: tmp.cleanup()
    print('%d rooms, %d with problems'%(len(rooms),fail)); sys.exit(fail>0)
if __name__=='__main__': main()
