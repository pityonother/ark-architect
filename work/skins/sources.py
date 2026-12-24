"""Prepare local metadata jobs from registered mod CDOs. Never run downloaded code."""
from pathlib import Path
import re, json, os, sys, hashlib, subprocess, collections, math
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'output/skins'
CACHE=Path(os.environ.get('ASA_STUDIO_CACHE',BASE/'index'))
KIT=Path(os.environ.get('ASA_DEVKIT','C:/ADK101'))
BOXES=('DecorBox_Small','DecorBox_Medium','DecorBox_Large')
# Fetch authored surface maps by their material pin, not by guessing siblings
# of an albedo. In particular Elven uses "Metalic" and "Ambient O".
SURFACE_PINS=frozenset(('normal normals normalmap normaltexture uv0normal n '
    'ao aomap aotexture ambientocclusion ambientocclusionmap ambiento occlusion '
    'roughness roughnessmap roughnesstexture r metallic metallictexture metallicmap metalic '
    'metalnessmap orm ormmap occlusionroughnessmetallic roughnessmetalic metallicroughness '
    '法线 法线贴图 粗糙度 金属度').split())
def read(p):
    return json.loads(Path(p).read_bytes())
def put(p,data):
    p=Path(p)
    p.parent.mkdir(parents=True,exist_ok=True)
    q=p.with_name(p.name+'.part')
    q.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':'),allow_nan=False),encoding='utf8')
    q.replace(p)
def ref(t):
    if isinstance(t,dict):t=t.get('AssetPathName') or t.get('ObjectPath')
    return t.split('.')[0] if isinstance(t,str) and t.startswith('/') else ''
def values(obj,k):
    if isinstance(obj,dict):
        for key,x in obj.items():
            if key==k:yield x
            elif key not in ('CollisionMeshes','DestroyedMeshes'):yield from values(x,k)
    elif isinstance(obj,list):
        for x in obj:yield from values(x,k)
def iterable(t):return t if isinstance(t,list) else []
def boxcase(tag):
    return next((x for x in BOXES if x.casefold()==(tag or '').casefold()),tag)
def skin_rows(m):
    """Some skins store one variant list on the registered actor itself."""
    p=m.get('props') or {}
    if p.get('SkinData'):return p['SkinData']
    variants=p.get('SkinVariants')
    if m.get('plugin')!='Trees' or not variants:return []
    tags={tag for tag in BOXES if any(
        path and path.split('.')[-1]=='StructureBP_'+tag+'_C' for path in m.get('targets',[]))}
    if len(tags)!=1:return []
    row=dict(Tag=tags.pop(),Variants=variants)
    default=m.get('defaultComponent') or {}
    if ref(default.get('StaticMesh')):
        row.update(Mesh=default['StaticMesh'],MeshLoc=default.get('RelativeLocation'),
                   MeshRot=default.get('RelativeRotation'),MeshScale=default.get('RelativeScale3D'),
                   MaterialOverrides=[{'MaterialOverride':v} for v in default.get('OverrideMaterials') or []])
    else:row['bUseMeshForPreviewOnly']=True
    return [row]
def modular(m,d):
    return m['plugin']=='WeiyiModularHouse' and 'Tag' not in d and any(k.startswith('Primary_')for k in d)
def eligible(m,d,mode):
    if mode=='all' and modular(m,d):return True
    tag=boxcase(d.get('Tag'))
    if tag in BOXES:return True
    if mode=='decor':return False
    if not tag or tag=='None' or 'decorbox' in tag.casefold() or 'greenhouse' in tag.casefold():return False
    if mode=='focus':return tag in {'Wall','Ceiling_Square','Floor_Square','Pillar','Roof','Door','Railing','Doorframe','Ramp','Wall_Half'}
    if mode=='all':return True
    return False

class Cache:
    def __init__(self):
        self.inst=read(CACHE/'inventory.json')['installed']
        self.mods=read(CACHE/'registrations.json')
        # Explicitly archived registrations only use previously decoded files.
        # A new physical installation takes precedence over a retained version.
        self.retained=[]
        archived=CACHE/'retained.json'
        if archived.is_file():
            old=read(archived)
            for pack in old['packs']:
                if any(t['plugin']==pack['plugin'] or t['id']==pack['id'] for t in self.inst):continue
                self.retained.append(pack)
                self.mods.extend(m for m in old['records'] if m['plugin']==pack['plugin'] and
                                 m['id']==pack['id'] and m['version']==pack['version'])
        self.ver={t['plugin']:str(t['version']) for t in self.inst+self.retained}
        self.builtins=read(CACHE/'builtin.json') if (CACHE/'builtin.json').is_file() else []
        self.mods.extend(self.builtins)
    def path(self,kind,p):
        ver=self.ver.get(p.split('/')[1],'0')
        if p.startswith('/Game/') and re.fullmatch(r'/Game/[\w/]+',p):
            file=KIT/'Projects/ShooterGame/Content'/(p[6:]+'.uasset')
            if file.exists():ver=str(file.stat().st_mtime_ns)
        name=hashlib.sha256((p+'@'+ver).encode()).hexdigest()[:26]
        return CACHE/kind/(name+'.json')
    def get(self,kind,p):
        if not p:return {}
        fp=self.path(kind,p)
        if not fp.is_file():return {}
        v=read(fp)
        if v.get('path')!=p:raise ValueError('Cache mismatch')
        return v
    def request(self,name,kind,paths):
        selected=sorted(p for p in set(paths) if p.startswith('/') and p.split('/')[1] in self.ver)
        print(name,len(selected),flush=True)
        put(CACHE/(name+'.request.json'),{kind:selected})
        subprocess.run(['dotnet','run','--no-build','--project','skins/indexer','--','collect',name],cwd=ROOT,check=True)
    def gather(self,mode):
        rows=[d for m in self.mods for d in skin_rows(m) if eligible(m,d,mode)]
        meshes=set(ref(p)for k in ['StaticMesh','Mesh'] for p in values(rows,k))
        mats=set(ref(p) for p in values(rows,'MaterialOverride'))
        tex=set()
        for t in values(rows,'TextureParams'):
            for item in t or []:
                for key in ['ObjectPath','AssetPathName']:
                    tex.update(ref(q) for q in values(item,key))
        self.request(mode+'-meshes','mesh',meshes)
        for p in sorted(meshes):
            for slot in self.get('mesh',p).get('materials') or []:
                mats.add(ref(slot.get('MaterialInterface')))
        todo=mats.copy()
        for j in range(5):
            if not todo:break
            self.request(mode+'-material-'+str(j),'material',todo)
            parents=set()
            for p in todo:
                t=self.get('material',p)
                if not t:continue
                parents.add(ref(t.get('parent')))
                for x in t.get('textures')or[]:
                    k=x.get('ParameterInfo',{}).get('Name','')
                    if (re.sub(r'[\W_]','',k.casefold()) in SURFACE_PINS or
                            not re.search('normal|(_n|_orm|_rma)$|ao( |$)|rough|height|colori[zs]|occlusion|metallic|specular|bump|mask|_m$',k,re.I)):
                        tex.add(ref(x.get('ParameterValue')))
                for k in ('referenced','fallback'):
                    for q in t.get(k)or[]:
                        if ref(q) and 'Texture2D' in str(q) and not re.search(r'(_N|_M|_ORM|_RMA|_NM|_Mask|_Normal|_CM)$',ref(q),re.I):tex.add(ref(q))
            todo=parents-mats
            mats.update(todo)
        self.request(mode+'-texture','texture',tex)
        put(CACHE/(mode+'-inputs.json'),{k:sorted(t-{''})for k,t in [('mesh',meshes),('material',mats),('texture',tex)]})
if __name__=='__main__':
    Cache().gather(sys.argv[1] if len(sys.argv)>1 else 'decor')
