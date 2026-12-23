"""Read local DevKit tileset default meshes for the standard skin classes."""
from sources import *
from geometry import mc
TITLES={'Frontier':'边境','Steampunk':'蒸汽朋克','Wasteland':'废土','TidesOfFortune':'财富之潮'}
LABELS={'Tileset':'建筑套件','Seats':'家具','AutoDoors':'自动门','Sign':'标牌','Storages':'储物箱','Glass':'玻璃',
    'Jail':'牢门','Hammock':'吊床','Saloon':'酒馆门'}
def vec(x,rot=False):
    return dict(zip(('Pitch','Yaw','Roll') if rot else ('X','Y','Z'),x))if x else {}
def collect():
    base=KIT/'Projects/ShooterGame/Content'
    packs=[];errors={}
    for f in sorted((base/'Packs').glob('*/Structures/**/StructureSkin*.uasset')):
        group=f.relative_to(base/'Packs').parts[0]
        package='/Game/'+f.relative_to(base).with_suffix('').as_posix()
        if not re.fullmatch(r'/Game/Packs/[\w/]+',package):continue
        try:
            rows=[]
            for tag,mesh,loc,rot,scale,flip,root,rootrot in mc.read_skin(f.read_bytes()):
                if not tag or not re.fullmatch(r'/Game/[\w/]+',mesh):continue
                rows.append(dict(Tag=tag,Mesh={'AssetPathName':mesh},MeshLoc=vec(loc),MeshRot=vec(rot,True),MeshScale=vec(scale),
                                 RootLoc=vec(root),RootRot=vec(rootrot,True),FlipAxes=vec(flip)))
            if not rows:
                errors[package]='no tagged static mesh'
                continue
            desc=next((v for k,v in reversed(LABELS.items()) if k in f.stem),'门' if 'Doors' in f.stem else '')
            packs.append(dict(id=0,version='DevKit',cid=0,plugin='DevKit/'+group,pack='DevKit · '+group,
                            title=TITLES.get(group,group)+desc,skin=package+'.'+f.stem+'_C',props={'SkinData':rows}))
        except (OSError,ValueError,IndexError,AssertionError,TypeError,mc.struct.error)as e:errors[package]=type(e).__name__
    put(CACHE/'builtin.json',packs)
    put(CACHE/'builtin-missing.json',errors)
    print('DevKit local skin sets',len(packs),'tags',sum(len(p['props']['SkinData'])for p in packs),'unresolved',len(errors))
if __name__=='__main__':collect()
