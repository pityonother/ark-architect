"""Decode local color maps from cooked blocks, tiled VTs, and DevKit source assets."""
from sources import *
import io,bisect,functools,struct
import numpy as np
from PIL import Image,ImageFilter
sys.path[:0]=[str(ROOT),str(ROOT/'materials')]
from texture.decode import decode,_values
from steampunk import bake as bake_steam
from surface_maps import bind_surface, normal_pixels, surface_color
import read as material_reader
def decode_block(b,fmt,w,h):
    if fmt=='PF_B8G8R8A8':return Image.frombytes('RGBA',(w,h),b,'raw','BGRA')
    if fmt=='PF_G8':return Image.frombytes('L',(w,h),b).convert('RGBA')
    if fmt=='PF_FloatRGBA':
        values=np.frombuffer(b,'<f2').reshape(h,w,4)
        return Image.fromarray(np.rint(np.clip(values,0,1)*255).astype('uint8'))
    code={'PF_DXT1':1,'PF_DXT5':3,'PF_BC7':7,'PF_BC4':4,'PF_BC5':5,'PF_BC6H':6}.get(fmt)
    if not code:raise ValueError(fmt)
    return Image.frombytes({4:'L',5:'RGB',6:'RGB'}.get(code,'RGBA'),(w,h),b,'bcn',(code,'')).convert('RGBA')

def unmorton(x,y):
    return sum(((x>>i)&1)<<(2*i)|((y>>i)&1)<<(2*i+1)for i in range(14))

def baked(path):
    attrs=read(path)
    b=path.with_suffix('.dat').read_bytes()
    fmt=attrs['format'];w=attrs['width'];h=attrs['height']
    if not attrs['vt']:return decode_block(b,fmt,w,h)
    img=Image.new('RGBA',(w,h))
    off=attrs['offsets'];dim=attrs['tile'];pad=attrs['border'];size=dim+2*pad;step=attrs['layer']
    for y in range(off['Height']):
        for x in range(off['Width']):
            a=unmorton(x,y);j=bisect.bisect_right(off['Addresses'],a)-1
            if j<0:raise ValueError('virtual address')
            offset=(off['Offsets'][j]+a-off['Addresses'][j])*step
            if offset<0 or offset+step>len(b):raise ValueError('virtual data')
            tile=decode_block(b[offset:offset+step],fmt,size,size)
            img.paste(tile.crop((pad,pad,pad+dim,pad+dim)),(x*dim,y*dim))
    return img

def normkey(txt):
    # Preserve distinct named parameters in localized materials.
    key=re.sub(r'[\W_]','',txt.casefold())
    return {'基础色':'basecolor','基础颜色':'basecolor','基本颜色':'basecolor','底色':'basecolor',
            '颜色':'color','法线':'normal','法线贴图':'normalmap','粗糙度':'roughness','金属度':'metallic',
            '自发光':'emissive','自发光颜色':'emissivecolor','透明度':'opacity'}.get(key,key)
def signal(c):
    if isinstance(c,dict) and 'R' in c:return [round(float(c[k]),5)for k in ('R','G','B')]
    if type(c) in [float,int]:return round(c,5)
    if isinstance(c,list) and len(c)>=3:return c[:3]
    return ref(c)

def first(d,opts,default=None):
    return next((d[x]for x in opts.split() if x in d),default)

class ShaderCache:
    def __init__(self,s):
        self.s=s;self.registry={};self.mats={};self.seen=set();self.misses={}
        self.direct=read(ROOT/'materials/library.json')['definitions']
        self.debug={};self.atlas={}
    @functools.cache
    def image(self,path,role='color'):
        if not path:return None
        try:
            isKit=path.startswith('/Game/')
            src=self.s.path('texture',path)
            if not isKit and not src.exists():return None
            if isKit and ('..' in path or '\\' in path):raise ValueError('invalid texture')
            dst=self.s.path('maps2',path).with_suffix('.webp')
            petals=(path=='/Trees/vegetation/arbrefleuri/rose/AS30_Flower03Back_dif_su'
                    and self.s.ver.get('Trees')=='9404131')
            if petals:
                dst=dst.with_name(hashlib.sha256((dst.stem+'-petal2').encode()).hexdigest()[:26]+'.webp')
            raw=role!='color'
            if raw:
                dst=dst.with_name(hashlib.sha256((dst.stem+'-surface1-'+role).encode()).hexdigest()[:26]+'.webp')
            large=isKit and '_UDIM' in path.upper()
            if large:
                a=material_reader.asset(path)
                xy=[1+max(_values(a,k) or [0]) for k in ('BlockX','BlockY')]
                dst=dst.with_name(hashlib.sha256((dst.stem+'-atlas1').encode()).hexdigest()[:26]+'.webp')
                self.atlas[dst.stem]=xy
            if not dst.is_file():
                if isKit:
                    if '..' in path or '\\'in path:raise ValueError()
                    img=decode(path,KIT).convert('RGBA')
                else:img=baked(src)
                if petals and img.getextrema()[3]==(255,255):
                    # This two-sided masked material has just one BC1 colour
                    # map without an alpha channel. Approximate its coverage
                    # from the petals' local contrast against the flat border.
                    rgb=np.asarray(img,dtype='f4')[:,:,:3]
                    bg=np.median(rgb[:8].reshape(-1,3),axis=0)
                    diff=np.linalg.norm(rgb-bg,axis=2)
                    mask=Image.fromarray(np.clip((diff-9)*14,0,255).astype('uint8'))
                    img.putalpha(mask.filter(ImageFilter.GaussianBlur(2.0)))
                if large or raw:img=img.convert('RGB')
                limit=1024 if large else 512 if raw or petals else 384
                img.thumbnail((limit,limit),Image.Resampling.LANCZOS)
                if role=='normal':
                    img=normal_pixels(img)
                elif role=='kit-layered':
                    img=Image.merge('RGB',img.split()[::-1])
                elif role=='scalar':
                    img=img.getchannel('R').convert('RGB')
                if img.mode=='RGBA' and img.getextrema()[3]==(255,255):img=img.convert('RGB')
                tmp=dst.with_suffix('.part')
                dst.parent.mkdir(exist_ok=True)
                img.save(tmp,format='WEBP',quality=87,method=2,exact=True,lossless=raw)
                tmp.replace(dst)
            self.registry[dst.stem]=path
            return dst.stem
        except Exception as exc:
            self.misses[path]=type(exc).__name__
            return None

    @functools.cache
    def has_alpha(self,tex):
        with Image.open(CACHE/'maps2'/(tex+'.webp')) as img:
            if img.mode!='RGBA':return False
            mn,mx=img.getextrema()[3]
            return mn<82<=mx

    @functools.cache
    def params(self,path,depth=0):
        if not path or depth>=8:return {},'',[]
        if path.startswith('/Game/'):
            try:
                data=material_reader.chain(path)[1]
                return {normkey(k):signal(c) for k,c in data.items()},'',[]
            except Exception:return {},'',[]
        a=self.s.get('material',path)
        d,blend,refs=self.params(ref(a.get('parent')),depth+1) if a.get('parent')and not ref(a.get('parent')).startswith('/Game/') else ({},'',[])
        d=dict(d)
        # Imported defaults can include values from *inactive* graph branches.
        # Only inherit verified inputs and let instance/component overrides win.
        defaults=a.get('defaults') or {}
        allowed={
            '/ArkitectsParadise/Materials/Flat/M_Glass':('glasscolor','metallic','roughness','opacitymin'),
            '/ArkitectsParadise/Materials/Flat/M_Chrome':('basecolor','roughness'),
            '/OrientalSanctum/Materials/GoldMat_Main':('metallic','roughness'),
            '/DollhouseDeluxe/Materials/MM_BaseMat':('uvtiling',),
            '/Skins_ModernPlaster/_Material/Black_Metal_PBS_Flora':('color','metallic','roughness'),
            '/Skins_ModernPlaster/_Material/Black_Metal_PBS_Matte_Flora':('color','metallic','roughness'),
            '/Skins_ModernPlaster/_Material/Glass/M_Reg_Glass_Flora':('glasscolor','opacity','roughness'),
            '/Skins_ModernPlaster/Skin_Parent/_Material/M_Master_MU':('basecolor',),
        }.get(path,())
        if path=='/ArkitectsParadise/Materials/Flat/M_Chrome':
            d.setdefault('metallic',1)
        if path=='/ArkitectsParadise/Materials/Flat/M_Glass':
            d['flatglass']=True
        for family in ('Scalar','Vector'):
            for k,v in defaults.get(family,{}).items():
                if normkey(k) in allowed:
                    d.setdefault(normkey(k),signal(v))
        if path.startswith('/DollhouseDeluxe/'):
            for k,v in defaults.get('StaticSwitch',{}).items():
                if isinstance(v,bool):d.setdefault('switch'+normkey(k),v)
            for k,v in (a.get('switches') or {}).items():
                if isinstance(v,bool):d['switch'+normkey(k)]=v
        for family in ['color','scalars','textures']:
            for r in a.get(family)or[]:
                k=normkey(r.get('ParameterInfo',{}).get('Name',''))
                d[k]=signal(r.get('ParameterValue'))
        refs=[ref(q)for name in ('referenced','fallback')for q in a.get(name) or [] if 'Texture2D' in str(q) and ref(q)]+refs
        return d,(a.get('overrides')or{}).get('BlendMode')or a.get('blend') or blend,refs
    def material(self,path,over=None):
        over=over or {}
        path=ref(over.get('MaterialOverride')) or path or ''
        token=json.dumps([path,over],sort_keys=True)
        id=hashlib.sha256(token.encode()).hexdigest()[:16]
        if id in self.mats:return id
        base,blend,refs=self.params(path)
        d=dict(base)
        # Cooked Vines instances have a null local Albedo Map import. Resolve
        # the confirmed matching Extinction material in the installed kit.
        if (path in ('/Vines/Materials/MI_Yucca_Flowered_EX','/Vines/Materials/MI_Yucca_Flowered_EX_Bark')
                and self.s.ver.get('Vines')=='9558097' and not d.get('albedomap')):
            kit_material='/Game/Extinction/Environment/Desert/Vegetation/Foliage/'+path.split('/')[-1]
            d['albedomap']=self.params(kit_material)[0].get('albedomap')
        for k in ['TextureParams','ColorParams','FloatParams']:
            for e in over.get(k,[]):
                d[normkey(str(e.get('Key','')))]=signal(e.get('Value'))
        name=path.split('/')[-1]
        tx=[v for k,v in d.items() if k not in SURFACE_PINS and isinstance(v,str) and v.startswith('/') and
             not re.search('normal|rough|[cm]ask|[om]rm|occlu|metal|colori[sz]|emiss|bump|spec|height|ao|detail|layered|ccot|wear|rust|swatch|surface|materialmap|gradient|noise|normal|dentanr|packed|opacity',k)]
        albedo=first(d,'diffuse basecolortexture albedomap basecolor basemap basecolormap albedo diffusemap texture colormap colortexture basecolourtexture icontexture icon albedomap0')
        def iscolor(p):
            return isinstance(p,str)and p.startswith('/')and not re.search(r'(?i)(?:_[nm]|_or[mh]|_rma|_mask|_normal|_CCOT|_CM|_AO|_R|_MRA|_RHAM|_ROM|_RMO|_RM|_roughness|_noise|_WEAR|_Masks|_CNR|_colorized)(?:_NVT)?(?:_VT)?$',p)
        candidates=[albedo,*tx,*[t for t in refs if re.search('(?i)(diffuse|_BC|_D(_VT)?$|albedo|base.?color|_COLOR)',t)]]
        if path.startswith('/Trees/'):
            candidates.extend(t for t in refs if re.search('(?i)(_dif_|_diff_|_col$)',t))
        layered=None
        if path.startswith('/Game/Packs/Steampunk/Structures/Tileset/') and 'tex12texturediffuse'in d:
            try:layered=bake_steam(self,d)
            except (KeyError,OSError,ValueError,TypeError)as err:self.misses[path]='layered '+str(err)[:95]
        al=layered[0] if layered else next((tex for v in candidates if iscolor(v)and (tex:=self.image(v))),None)
        tint=next((d[k] for k in 'basecolorfactor albedocolor basecolor glasscolor colortint basecolortint tint multiplycolor color basecolour albedo tintcolor basecoloroverride maincolor color0'.split() if isinstance(d.get(k),list)),None)
        glow=next((d[k] for k in 'emissivefactor emissivecolor emissivecolorandintensity emissivemult emissioncolor emissivetint lightcolor emissive glowcolor'.split() if isinstance(d.get(k),list)and max(d[k])>.001),None)
        lit=first(d,'emissivetexture emissivemap emission emissive')
        # UE materials keep maps for disabled switches. A default TekBits
        # mask without an emission signal must not illuminate a plant.
        if isinstance(lit,str) and re.search(r'(?i)(?:tekbits|_metalyc|_mask|_masks|_ccot|_rma)',lit):lit=None
        et=self.image(lit) if iscolor(lit)and(glow or re.search('(?i)(emiss|_E$|_E_VT$|neon|light)',lit)) else None
        glass=bool(re.search('glass|translucent|crystal_clear|windowpane',name,re.I))
        metal=bool(re.search('steel|iron|metal|gold|brass|chrome|[Tt]ek',name,re.I))
        hidden=bool(re.search('invisible|_transparent$|_invis_|hidden',name,re.I))
        if isinstance(tint,list) and (not np.isfinite(tint).all() or al and max(tint)<.02):tint=None
        cut=bool(al and self.has_alpha(al) and (blend=='BLEND_Masked' or re.search('leav|petal|leaf|flower|foliage|fern|garland|bush|grass|vine|frond|branch|ivy|plant',name,re.I)))
        def param(names,x):
            v=first(d,names,x)
            return round(min(1,max(0,float(v))),3) if type(v) in (int,float) else x
        if al or tint or et or glow:quality='local'
        elif path in self.direct:quality='kit'
        else:quality='plain'
        mat=dict(name=name or 'Default',kind=quality,map=al,color=tint,emissive=glow,lit=et,metal=param('metallic metalness metallicfactor',.68 if metal else .04),
                 rough=param('roughnessfactor roughness',.16 if glass else .42 if metal else .72),mask=cut,
                 alpha=0 if hidden else param('opacity opacityvalue opacitymin' if d.get('flatglass') else 'opacity opacityvalue',
                                              .32 if glass else .66 if blend in ('BLEND_Translucent','BLEND_Additive')else 1))
        if layered:
            mat.update(orm=layered[1],metal=1,rough=1,color=None,emissive=None,lit=None)
        if path.startswith('/Skins_ModernPlaster/'):
            # Only apply a dye to a whole slot if both the uniform mask and
            # the material parameter identify that region.
            mask=str(d.get('colorization',''))
            for i,color in enumerate(('Red','Green','Blue','Cyan','Magenta','Yellow')):
                if mask.endswith('/Colorization/T_'+color+'_CM') and ('color'+str(i)) in d:
                    mat['dyeSlot']=i
                    break
        if path.startswith(('/ElvenStructureSkins/','/OrientalSanctum/')):
            # Only uniform single-region masks allow a whole-slot override.
            mask=str(d.get('colorizationmask',''))
            for i,color in enumerate(('Red','Green','Blue','Cyan','Magenta','Yellow')):
                if mask not in (f'/ElvenStructureSkins/Materials/Colorized/MM/Masks/T_{color}_VT1',
                                f'/OrientalSanctum/Materials/Color_Mask/ColoMask_{i}_GoldenDynasty'):continue
                mat['dyeSlot']=i
                tint=d.get('color'+str(i))
                if isinstance(tint,list) and d.get('usingcolor'+str(i),1)>0:
                    mat.update(color=tint,kind='local')
                break
            if (path=='/OrientalSanctum/Materials/GoldMat_Main_MI'
                    and albedo=='/OrientalSanctum/Materials/Textures/BlackTexture_VT'
                    and mat.get('dyeSlot')==0 and mat.get('color')):
                # UE adds the mask's gold over a black base. Multiplying by
                # that map would zero the material, including user dyes.
                mat.pop('map',None)
                intensity=d.get('color0redintensity',1)
                if isinstance(intensity,(int,float)) and 0<intensity<=4:
                    mat['color']=[round(v*intensity,5) for v in mat['color']]
        surface_color(mat,path,d)
        if not layered and not hidden:
            bind_surface(self,mat,path,d)
        if al in self.atlas:
            mat['xy']=self.atlas[al]
            # Color0 tints one paint region, not the entire Frontier atlas.
            if name.startswith('MI_Frontier_'):mat['color']=None
        if quality=='kit':mat['kit']=path
        self.mats[id]={k:v for k,v in mat.items()if v!=None and v is not False}
        self.debug[id]=path
        return id
