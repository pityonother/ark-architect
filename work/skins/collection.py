"""Generate the local, static cosmetic library. Keep mod registers and game data local."""
from sources import *
from shaders import ShaderCache
from geometry import mc, np

def xyz(t,keys='X Y Z',default=0.0):
    return np.array([float((t or {}).get(k,default)) for k in keys.split()])
def rot(t):
    return mc.rot_matrix(xyz(t,'Pitch Yaw Roll'))
def clean(p):
    return re.sub('^(SM_|SMK_|StaticMesh_|StructureSkin_|Tileset_|BP_|DH_)','',p.rsplit('/',1)[-1]).replace('_',' ').strip()

def options(d):
    # 0 is the base appearance. Preview-only meshes are not actual game parts.
    if not d.get('bUseMeshForPreviewOnly'):
        yield 0,d,([d] if ref(d.get('Mesh')) else [])+(d.get('ExtraComponents')or[])
    for i,v in enumerate(d.get('Variants')or[],1):
        yield i,v,v.get('Components')or[]

def modular_record(rows):
    """Preview one change at a time against the other primary components.
    Local preview indices are not the mod's custom wire representation.
    """
    def field(d,name):
        return next((v for k,v in d.items() if k.startswith(name+'_')),None)
    layers=[]
    for d in rows:
        if field(d,'Additional'):return None
        name=field(d,'PrimaryName')or''
        choices=[]
        for option in field(d,'Primary')or[]:
            if np.any(xyz(field(option,'PrimaryLevelOffset'))):return None
            v=field(option,'VariantData')
            if not v:return None
            choices.append(v)
        if choices:layers.append((name,choices))
    if not layers:return None
    records=[]
    def sample(i,j,label):
        comps=[]
        for k,(_,ls) in enumerate(layers):
            selected=ls[j if k==i else 0]
            comps.extend({**c,'_layer':selected} for c in selected['Components'])
        records.append({'Name':label,'Components':comps})
    sample(-1,0,'基础组合')
    for i,(name,choices)in enumerate(layers):
        for j,v in enumerate(choices[1:],1):
            sample(i,j,name+' · '+(v.get('Name')or str(j)))
    return {'Tag':'WeiyiStack','Variants':records,'bUseMeshForPreviewOnly':True,'readOnly':True}

class Collection:
    def __init__(self,mode):
        self.s=Cache()
        self.mode=mode
        self.shapes=read(CACHE/(mode+'-shapes.json'))
        self.sh=ShaderCache(self.s)
        self.box={p.split('.')[-1][12:-2]:c for p,c in read(BASE/'meshes/meshes.json').items()}
        assert set(self.box)==set(BOXES)
        self.packs={v['plugin']:v for v in self.s.inst}
        self.models={}
        self.skipped=collections.Counter()
        self.problem=[]
        self.known=read(CACHE/'evidence.json') if (CACHE/'evidence.json').is_file() else []
        self.sets=[]
        self.variants=[]
        self.assigned={}
    def piece(self,c,r,d):
        path=ref(c.get('StaticMesh')) or ref(c.get('Mesh'))
        if not path:return None
        obj=self.shapes.get(path)
        if not obj:return None
        r=c.get('_layer') or r
        main=rot(r.get('RootRot'))
        offset=main@xyz(c.get('MeshLoc'))+xyz(r.get('RootLoc'))
        m=main@rot(c.get('MeshRot'))*xyz(c.get('MeshScale'),default=1.)
        if d['Tag'] in BOXES:
            shift,aim,mag=self.box[d['Tag']]['relative']
            axes=mc.rot_matrix(aim)*np.array(mag)
            offset=axes@offset+shift
            m=axes@m
        if not np.isfinite(m).all() or not np.isfinite(offset).all() or abs(np.linalg.det(m))<1e-10 or np.max(abs(offset))>250000 or np.max(abs(m))>200:return None
        slots=obj.get('mats') or []
        overrides=c.get('MaterialOverrides') or []
        mats=[]
        for i in range(1+max(g[2]for g in obj['groups'])):
            mats.append(self.sh.material(slots[i] if i<len(slots) else '',overrides[i]if i<len(overrides) else None))
        if not any(self.sh.mats[mats[g[2]]].get('alpha',1)>0 for g in obj['groups']):return False
        k=obj['key']
        if k not in self.models:
            self.models[k]={**{t:obj[t]for t in ['vertices','indices','bounds','groups']},'name':clean(path)}
        return [k,(np.column_stack((m,offset)).round(7)+0.).reshape(-1).tolist(),mats]

    def row(self,mid,d):
        tag=d['Tag']
        if (mid,tag.casefold()) in self.assigned:
            self.skipped['extra tag records']+=1
            return
        signatures={}
        for n,r,comps in options(d):
            parts=[]
            missing=0
            effects=0
            unknown=False
            for c in comps:
                effects+=len(c.get('ParticleSystems') or [])
                unknown|=any(x.get('Value')==None for params in values(c,'TextureParams') for x in params or [])
                a=self.piece(c,r,d)
                if a:
                    parts.append(a)
                    unknown|='boundsMargin' in self.shapes[ref(c.get('StaticMesh'))or ref(c.get('Mesh'))]
                elif a is None:missing+=1
            if not parts:
                self.skipped['no visible static parts']+=1
                self.problem.append([mid,tag,n])
                continue
            key=json.dumps(parts,separators=(',',':'))
            if key in signatures:
                a=signatures[key]
                a.setdefault('aliases',[]).append(n)
                if not a.get('label')and r.get('Name'):a['label']=r['Name']
                self.skipped['duplicate preview']+=1
                continue
            label=str(r.get('Name') or '').strip()
            v=dict(s=mid,tag=tag,n=n,parts=parts)
            if label and label!='None':v['label']=label
            if d.get('readOnly'):v['readOnly']=True
            if effects or missing or unknown:v['partial']=True
            if d.get('bUseMeshForPreviewOnly'):v['previewRoot']=True
            signatures[key]=v
            self.variants.append(v)
        if signatures:self.assigned[mid,tag.casefold()]=True

    def run(self):
        for m in self.s.mods:
            p=m.get('props')or{}
            item={t:m.get(t) for t in ('plugin','id','version','title','cid','skin')}
            item['title']=str(item['title']or clean(m['skin'].split('.')[0])).strip()
            item['pack']=m.get('pack')or self.packs[m['plugin']].get('title')or m['plugin']
            if not m['id']:item['builtin']=True
            if p.get('DefaultOpacity')!=None:item['opacity']=p['DefaultOpacity']
            if p.get('AllowSkinScale'):item['scale']=True
            if p.get('AllowSkinRotation'):item['spin']=True
            i=len(self.sets)
            self.sets.append(item)
            rows=p.get('SkinData') or []
            if self.mode=='all' and rows and all(modular(m,d)for d in rows):
                preview=modular_record(rows)
                if preview:self.row(i,preview)
            else:
                for d in rows:
                    if eligible(m,d,self.mode) and d.get('Tag'):self.row(i,{**d,'Tag':boxcase(d['Tag'])})
            if i%50==0:print(i,len(self.variants),len(self.models),len(self.sh.registry),flush=True)
        variants=self.variants
        materials=self.sh.mats
        stats=dict(registered=len(self.sets)-len(self.s.builtins),builtin=len(self.s.builtins),plugins=len(set(m['plugin']for m in self.sets if m['id'])),installed=len(self.s.inst),
                   active=len(set(v['s']for v in variants)),models=len(self.models),maps=len(self.sh.registry),variants=len(variants),
                   decor=sum(1 for v in variants if v['tag']in BOXES),missing=dict(self.skipped))
        data=dict(schema=2,stats=stats,sets=self.sets,looks=variants,models=self.models,materials=materials,
                  maps=sorted(self.sh.registry),known=[{k:r[k]for k in ['skin','structure','variant','skinId','skinVariant','skinData','uses']} for r in self.known])
        put(CACHE/(self.mode+'-diagnostics.json'),dict(omitted=self.problem,textureErrors=self.sh.misses,paths=self.sh.debug,textures=self.sh.registry))
        put(CACHE/(self.mode+'-catalog.json'),data)
        print(stats,collections.Counter(v['kind']for v in materials.values()),'texture errors',len(self.sh.misses),flush=True)
if __name__=='__main__':Collection(sys.argv[1] if len(sys.argv)>1 else 'all').run()
