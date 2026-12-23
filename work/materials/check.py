"""Validate the mobile-size PBR cache independently of the source decoders."""
import io,base64,collections
from PIL import Image
from read import *
def read(f):return json.loads((here.parent/f).read_bytes())
lib=read('materials/library.json')
meshes=read('mesh/meshes.json')
cl=read('snap/catalog.json')['classes']
mapped=lib['definitions']
paths={p for m in meshes.values() for p in m['materialPaths']}
assert paths-set(mapped)=={'/Engine/EngineMaterials/WorldGridMaterial'}
assert set(mapped)-paths=={TEK+'Glass'}
for name,d in mapped.items():
    for k in ['map','orm','norm','emit','ao','mask']:
        if k in d:assert d[k] in lib['maps']
    if d['kind']=='glass':
        if d['master']=='MM_StructureKit_Glass':
            assert d['OpacityMin']<=d['OpacityMax'] and 0<=d['Roughness']<=1
    else: assert d.get('map') or d.get('emit')
for img in lib['maps'].values():
    x=Image.open(io.BytesIO(base64.b64decode(img.split(',')[1],validate=True)))
    x.load()
    assert max(x.size)<=1024
for name,sky in lib['skies'].items():
    assert len(base64.b64decode(sky['pixels']))==sky['size']**2*3
for i in ['FloorSquare','CeilingSquare','WallSquare','Pillar']:
    rec=mapped[TEK+i]
    assert rec['kind']=='tek' and rec['emit'] and rec['norm']
    assert rec['Color4']==chain(TEK+i)[1]['Color4']
    light=Image.open(io.BytesIO(base64.b64decode(lib['maps'][rec['emit']].split(',')[1]))).convert('L')
    lo,hi=light.getextrema()
    assert lo<20 and hi>180
g=mapped['/Game/PrimalEarth/Structures/Greenhouse_Modular/MI_Greenhouse_Glass']
assert g['OpacityMax']==.5 and g['Roughness']==.05
assert mapped[TEK+'Glass']['OpacityMax']==.7
assert mapped[TEK+'DoorWall_Hex']['day']!=mapped[TEK+'DoorWall_Hex']['night']
print(len(paths),'mesh material paths,',len(paths & set(mapped)),'resolved,',len(lib['maps']),'preview maps,',lib['nSources'],'source images')
print('Master kinds:',collections.Counter(mapped[p]['kind'] for p in paths & set(mapped)))
for p in sorted(here.parent.glob('template-*.json'))+[here.parent/'snap'/(k+'.json') for k in ['showcase','starter']]:
    t=json.loads(p.read_bytes())
    n=0
    for e in t['entries']:
        s=e['structure']
        key=e['skin']+'|'+cl[s]['tag']
        m=meshes.get(key,meshes[s]) if e.get('skinVariant')==0 else meshes[s]
        assert m['uvOffset']>=0 and m['normalOffset']>=0
        if all(m['materialPaths'][group[2]] in mapped for group in m['groups']):n+=1
    print(p.name,n,len(t['entries']))
    assert n==len(t['entries'])
