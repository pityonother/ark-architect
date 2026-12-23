"""Static approximation of the local Steampunk structure material's layered surfaces."""
import functools, hashlib, json
from PIL import Image
import numpy as np
from sources import KIT,CACHE
from texture.decode import decode,resize_channels

# Local MM_StructureKit_Steampunk. The two Lerp chains for base color and
# metallic use the same pairs. The inner alpha ("Model ColorSwap") is Wear.G.
# The outer chain runs from the magenta/default pair to red. The vertex color
# serves rust and damage, not albedo. Keep it separate from Colorization RGB.
PAIRS=((11,12),(8,9),(5,10),(6,7),(3,4),(1,2))
L=512
def preview_masks(color):
    r,g,b=np.moveaxis(color[...,:3],2,0)
    return [np.clip(v,0,1)[...,None] for v in (g*b-r,r*g-b,b-r-g,g-r-b,r-g-b)]

@functools.lru_cache(maxsize=12)
def tiled(path,repeat):
    if not path.startswith('/Game/')or '..' in path or '\\' in path:raise ValueError('Invalid albedo path')
    img=decode(path,KIT).convert('RGB')
    repeat=max(1,min(24,round(repeat)))
    size=round(L/repeat)
    tile=img.resize((size,size),Image.Resampling.LANCZOS)
    if repeat>1:
        target=Image.new('RGB',(repeat*size,repeat*size))
        for j in range(repeat):
            for i in range(repeat):target.paste(tile,(i*size,j*size))
        tile=target.resize((L,L),Image.Resampling.BILINEAR)
    return (np.asarray(tile,dtype=np.float32)/255)**2.2

def bake(cache,d):
    def inputs():
        for k,v in sorted(d.items()):
            if k in ('ccot','wear','colorization')or k.endswith('texturediffuse'):
                yield [k,cache.s.path('texture',v).stem]
    # Include source versions and the actual instance overrides in cache identity.
    token=json.dumps(['steam-v1',list(inputs()),d],sort_keys=True)
    files=[CACHE/'maps2'/(hashlib.sha256((token+k).encode()).hexdigest()[:26]+'.webp')for k in ['rgb','orm']]
    if not all(f.exists()for f in files):
        def mask(k):
            path=d[k]
            if not path.startswith('/Game/')or '..' in path or '\\' in path:raise ValueError('Invalid texture path')
            return np.asarray(resize_channels(decode(path,KIT),(L,L)),dtype=np.float32)/255
        cc=mask('ccot')
        swap=mask('wear')[...,1:2]
        region=preview_masks(mask('colorization'))
        def surface(i):
            attr='tex%02d'%i
            base='tex%02d'%(3 if i in (4,5,6,7) else i)
            color=tiled(d[base+'texturediffuse'],d.get(base+'uvtile',1))
            amount=d.get(attr+'desaturation',0.)
            if amount:
                y=color@np.array([.30,.59,.11],np.float32)
                color=color+(y[...,None]-color)*amount
            layer=np.empty((L,L,5),np.float32)
            layer[:,:,:3]=color*d.get(attr+'tint',[1,1,1])[:3]
            lo=d.get(attr+'roughmin',.32)
            hi=d.get(attr+'roughmax',.76)
            layer[:,:,3]=lo+(hi-lo)*cc[:,:,1]
            layer[:,:,4]=d.get(attr+'metalness',0)
            return layer
        out=None
        for j,(a,b) in enumerate(PAIRS):
            layer=surface(a)*(1-swap)+surface(b)*swap
            out=layer if out is None else out+(layer-out)*region[j-1]
        # Baked cavity response only. Dynamic weather and damage are not simulated.
        rgb=(np.clip(out[:,:,:3],0,1)**(1/2.2))*(.74+.26*cc[:,:,2:3])
        orm=np.concatenate((cc[:,:,2:3],out[:,:,3:]),axis=2)
        for target,channels in zip(files,[rgb,orm]):
            target.parent.mkdir(exist_ok=True)
            tmp=target.with_suffix('.part')
            Image.fromarray(np.rint(np.clip(channels,0,1)*255).astype(np.uint8)).save(tmp,'WEBP',quality=90,method=2)
            tmp.replace(target)
    for f in files:cache.registry[f.stem]=d['colorization']
    return [f.stem for f in files]
