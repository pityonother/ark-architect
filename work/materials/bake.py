"""Bake offline structure previews from the locally installed, uncooked ASA data.
The original shaders are NOT run. The effective surface response, channel mixing
and world lighting are a compact PBR approximation. No template data is changed.
"""
from read import *
sys.path.insert(0,str(here.parent))
from paint.verify_masks import material_flags
from texture.decode import decode,resize_channels,_values,_tag
from PIL import Image
import numpy as np
import io,base64,hashlib
stats=collections.Counter()
maps,meta,errors,refs={},{},{},set()
catalog=json.loads((here.parent/'mesh'/'meshes.json').read_text('utf8'))
paths=sorted({p for a in catalog.values() for p in a.get('materialPaths',[]) if p} | {TEK+'Glass'})
def pack(img,quality=86,lossless=False):
    f=io.BytesIO()
    img.save(f,format='WEBP',quality=quality,method=3,lossless=lossless)
    out=f.getvalue()
    i=hashlib.sha256(out).hexdigest()[:16]
    maps[i]='data:image/webp;base64,'+base64.b64encode(out).decode()
    return i

@functools.lru_cache(maxsize=8)
def tile(p,limit):
    a=asset(p);xy=[1+max(_values(a,k) or [0]) for k in ('BlockX','BlockY')]
    img=decode(p,ROOT.parents[2])
    if max(img.size)>limit:img=resize_channels(img,tuple(max(1,round(k*limit/max(img.size))) for k in img.size))
    refs.add(p)
    return img,xy

def ar(img):return np.asarray(img,dtype='f')/255
def im(x):return Image.fromarray(np.rint(np.clip(x,0,1)*255).astype('uint8'))
def srgb(p):
    return _tag(asset(p).data[:50000],'SRGB').lower()!='false'

def active(d,*keys):
    for k in keys:
        x=d.get(k)
        if isinstance(x,str) and x.startswith('/Game/') and 'DefaultTexture' not in x and not x.endswith('Flat_Normal_VT'):return x

@functools.cache
def surface(p,n,mode):
    tex,xy=tile(p,n)
    if mode=='orm':
        r,g,b,a=tex.split()
        img=Image.merge('RGB',(b,g,r))
    else:img=tex.convert('RGB')
    return pack(img,91 if mode in ('map','n') else 78),xy

def bake(path):
    if path.endswith(('/MI_Tek_DoorWall_Hex','/Tek_Door_Hex_MIC','/ForceField_MIC')):
        # Two links use UE4 package summaries. Read their explicit package references.
        base='/Game/PrimalEarth/TekTier/BaseMaterials/TekDoor_BASEMIC'
        mic='/Game/PrimalEarth/CoreMaterials/MasterMaterials/MIC/MM_TekDoor_MIC'
        mat='/Game/PrimalEarth/CoreMaterials/MasterMaterials/MM_TekDoor'
        mask='/Game/PrimalEarth/TekTier/Textures/T_HexPack_mask'
        for p,q in [(path,base),(base,mic),(mic,mat),(mat,mask)]:
            assert q.encode()+b'\0' in path_to_asset(ROOT,p).read_bytes()
        detail={**old_mic(base),**(chain(path)[1] if path.endswith('DoorWall_Hex') else old_mic(path))}
        t,_=tile(mask,512);r,g,b,_=ar(t).transpose(2,0,1)
        lit=im(np.clip(.53*r+.40*g+.28*b,0,1)**1.25)
        return {'kind':'hex','master':'MM_TekDoor','parent':[base,mic,mat],'sources':[mask],
                'emit':pack(lit,94),'HexTilingMult':detail['HexTilingMult'][:2],
                'day':detail['EmissveColorAndIntensity'],'night':detail['NightEmissveColorAndIntensity'],
                'BaseColor':detail['BaseColor'],'DetailHexTiling':detail['DetailHexTiling'],
                'Metallic':detail.get('Metallic',.33)}
    if path.endswith('/MIC_EggIncubator_Screens'):
        # UE4 instance in a UE5 kit. Require explicit package references before use.
        parent,stem=path.rsplit('/',1)[0],'/Textures/T_EggIncubator_Screens_'
        blob=path_to_asset(ROOT,path).read_bytes()
        chainpaths=[path,parent+'/M_IncubatorScreen']
        d={k:parent+stem+suffix for k,suffix in [('Diffuse','BC'),('Layered','Layered'),('Normal','N')]}
        assert i32(blob,4)==-3 and all(v.encode()+b'\0' in blob for v in [*chainpaths,*d.values()])
    else:chainpaths,d=chain(path)
    master=chainpaths[-1].split('/')[-1]
    glass=master in ('MM_StructureKit_Glass','MM_ASA_Structure_Glass_ThinTranslucent','GPS_Glass_MAT') or path.endswith('_Glass')
    tek=master in ('MM_StructureKit_Tek','MM_Tek')
    metal=master=='MM_StructureKit_Metal'
    adobe=master=='MM_StructureKit_Adobe'
    x={'master':master,'parent':chainpaths[1:],'sources':[]}
    for k in ('EmissiveAmount','Roughness','Metallic','Metalness','CdotNContrastExp','IORMax','OpacityMax','OpacityMin','Normal_Surface_Strength','Surface_Normal_Tiling','Roughness_Min','Roughness_Max','Base Color Pow',*['Color'+str(i) for i in range(6)]):
        if k in d:x[k]=d[k]
    def read(key,p,n,mode):
        try:
            m,xy=surface(p,n,mode)
            x[key]=m;x[key+'XY']=xy;x['sources'].append(p)
        except Exception as e:errors[p]=str(e)
    if glass:
        x['kind']='glass'
        return x
    cc=active(d,'CCOT','UV2_CCOT','CCOT_UV2')
    mask=active(d,'Colorization','UV2_Colorization','ColorizationMask')
    color=active(d,'Diffuse','Albedo Map','BaseColor Map','Albedo','Base Color')
    norm=active(d,'Normal','Normal Map')
    lyr=active(d,'Layered','Material Map','Layered Map')
    if (tek or metal or adobe) and cc and mask:
        n=512 if tek or 'Greenhouse' in path else 384
        tex,xy=tile(cc,n)
        col,cxy=tile(mask,n)
        if col.size!=tex.size:col=resize_channels(col,tex.size)
        x['sources']+=[cc,mask]
        x['maskSRGB']=srgb(mask);x['mask']=pack(col.convert('RGB'),70,True);x['maskXY']=cxy;x['maskUV']=int(bool(adobe))
        r,g,b,a=ar(tex).transpose(2,0,1)
        cr,cg,cb,ca=ar(col).transpose(2,0,1)
        # MM_StructureKit_Tek parameter descriptions explicitly enumerate R,G,B,C,M,Y.
        if x['maskSRGB']:
            cr,cg,cb=(np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4) for c in (cr,cg,cb))
        weights=[np.clip(v,0,1) for v in (cr-cg-cb,cg-cr-cb,cb-cr-cg,cg*cb-cr,cr*cb-cg,cr*cg-cb)]
        base=(1-sum(weights))[:,:,None]*np.asarray([.46,.46,.46],'f')
        for i,w in enumerate(weights):
            base+=w[:,:,None]*np.array(d.get('Color'+str(i),[.5,.5,.5])[:3],'f')
        # Preview model for curved edges, cavity darkening and micro-roughness.
        # Coefficients tuned for Three.js, not claimed to reproduce UE's shader.
        c=base**float(d.get('Base Color Pow',1))
        if tek:
            z=(.24+.57*g+.15*r)*(.6+.4*ca)
            c=c*z[:,:,None] + (.11*r*g)[:,:,None]
            rough=d.get('Roughness_Min',.65)*(1-ca)+d.get('Roughness_Max',.27)*ca
            rough=np.clip(rough*.73+.09+.16*(1-g),.21,.78)
            metallic=np.clip(.46+.4*ca-.2*(1-g),.23,.92)*min(1,d.get('Metalness',1))
            x['kind']='tek'
            # CCOT alpha coincides with the small magenta emitters in the Tek masks.
            # Keep their coverage independent from surface RGB, including dark texels.
            lum=np.maximum(a,.45*weights[4]*a**.3)
            x['emit']=pack(im(lum),94)
            normal=active(d,'Surface_Normal')
            if normal:read('norm',normal,512,'n')
        elif metal:
            c*=((.09+.48*g+.28*r)*(.86+.14*ca))[:,:,None]
            rough=d.get('Roughness_Min',.5)+ca*(d.get('Roughness_Max',.5)-d.get('Roughness_Min',.5))+.1*(1-g)
            metallic=.51+.26*ca
            x['kind']='metal'
        else:
            c=c*np.array([.75,.46,.31],'f')*(.28+.34*g+.15*r)[:,:,None]
            rough=.8+.14*r
            metallic=.04*r
            x['kind']='adobe';x['uv1']=True
        x['map']=pack(im(c**(1/2.2)),91 if tek else 85);x['mapXY']=xy
        x['orm']=pack(im(np.stack([.65+.35*g,rough,metallic],axis=-1)).resize((max(1,tex.width//2),max(1,tex.height//2))),80)
        x['ormXY']=xy
    elif color:
        x['kind']='atlas' if 'StructureKit' in master else 'direct'
        n=1024 if x['kind']=='atlas' else 384
        read('map',color,n,'map')
        if norm:read('norm',norm,n,'n')
        if lyr:read('orm',lyr,n if n>500 else 256,'orm')
        if cc:
            try:
                occ,xy=tile(cc,256)
                x['ao']=pack(occ.getchannel('B'),81);x['aoXY']=xy;x['sources'].append(cc)
            except Exception as e:errors[cc]=str(e)
        if 'map' not in x: return None
        if mask:
            try:
                col,xy=tile(mask,384)
                x['maskSRGB']=srgb(mask);x['mask']=pack(col.convert('RGB'),70,True);x['maskXY']=xy
                x['maskUV']=int(mask==d.get('UV2_Colorization'));x['sources'].append(mask)
            except Exception as e:errors[mask]=str(e)
    else:return None
    if master.startswith('MM_StructureKit_') and x.get('mask'):
        x.update(material_flags(path))
    return x
if __name__=='__main__':
    for p in paths:
        try:
            record=bake(p)
            if record:
                stats[record['kind']]+=1;meta[p]=record
        except Exception as e:errors[p]=repr(e)
    skies={}
    for name,idx in [('day','09'),('night','20')]:
        p='/Game/PrimalEarth/Environment/Sky/Snapshots_V2/SimpleSky_'+idx
        image=decode(p,ROOT.parents[2]).convert('RGB').resize((384,384))
        skies[name]={'size':384,'path':p,'pixels':base64.b64encode(image.tobytes()).decode()}
    result={'definitions':meta,'maps':maps,'nSources':len(refs),'skies':skies}
    (here/'library.json').write_text(json.dumps(result,separators=(',',':')),'utf8')
    audit={'counts':dict(stats),'matPaths':len(paths),'sources':sorted(refs),'failed':errors,'missing':[p for p in paths if p not in meta]}
    (here/'coverage.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),'utf8')
    print('Coverage',len(meta),'/',len(paths),stats,'maps',len(maps),'raw textures',len(refs),'errors',len(errors))
    print(list(errors.items())[:4])
