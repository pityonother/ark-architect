"""Pre-screen alternate surface sites using static collision and foliage density.

This only selects seeds. The building is evaluated in the browser, with all
current structure transforms and the actual profiles of nearby instances.
"""
import gzip
import json
from pathlib import Path
import sys
import numpy as np
sys.dont_write_bytecode=True
from atlas import zone_mask,BASE
from scipy.ndimage import minimum_filter,maximum_filter,uniform_filter

def bounds(area,kind):
    ref=json.loads((BASE/(kind+'.json')).read_bytes())
    zone=ref['areas'][area]
    raw=gzip.decompress((BASE/(kind+'-'+area+'.gz')).read_bytes())
    rows=np.frombuffer(raw,'u1').reshape(48,-1).T.copy().view('<f4').reshape(-1,4,3)
    a=0
    for mid,n,profile,mask in zone['order']:
        m=ref['models'][mid]
        local=rows[a:a+n];a+=n
        if kind=='scenery' and m['kind'] not in ('CTF_UseComplexAsSimple','Simple'):continue
        v=np.array(m['box'])
        center=(v[:3]+v[3:])/2@local[:,:3]+local[:,3]
        half=(v[3:]-v[:3])/2@abs(local[:,:3])
        yield center,half,mask,kind=='scenery',bool(m.get('approx'))
    assert a==zone['count']

def scout(k,atlas,scene):
    origin=np.array(atlas['areas'][k]['origin'])
    with np.load(BASE/(k+'.npz')) as d:
        raw,valid=d['raw'],d['valid']
    valid=valid&(raw>1650)&(raw<64400)
    if k=='Bog':valid&=raw>=32627
    if k=='Ocean':valid&=raw>5500
    stride=4
    step=100*stride
    z=((raw[::stride,::stride].astype('f4')-32768)*180/128+origin[2])
    yy,xx=z.shape
    risk=zone_mask(z.shape,origin,z,scene,stride)
    touch=np.zeros(z.shape,'f4')
    solid=np.zeros(z.shape,'u1')
    for name in ['scenery','foliage']:
        for center,half,mask,fixed,fallback in bounds(k,name):
            x,y=np.rint((center[:,:2]-origin[:2])/step).astype('i4').T
            h=z[np.clip(y,0,yy-1),np.clip(x,0,xx-1)]
            active=(x>=0)&(y>=0)&(x<xx)&(y<yy)&(center[:,2]+half[:,2]>h-100)&(center[:,2]-half[:,2]<h+2400)
            if fixed:
                # Use a filled coarse footprint for fixed scenery. This pass
                # is deliberately stricter than the 3D overlap review.
                for pt,d in zip(center,half):
                    l,t=np.maximum(np.floor((pt[:2]-d[:2]-origin[:2])/step).astype('i4'),0)
                    r,b=np.minimum(np.ceil((pt[:2]+d[:2]-origin[:2])/step).astype('i4')+1,[xx,yy])
                    if r<=l or b<=t:continue
                    u=z[t:b,l:r]
                    solid[t:b,l:r]|=((pt[2]+d[2]>u-120)&(pt[2]-d[2]<u+2400))
            else:
                w=np.clip(np.sqrt(half[:,0]*half[:,1])/290,.55,2.2)
                if fallback:w*=.65
                if mask&1:w*=10
                np.add.at(touch,(y[active],x[active]),w[active])
    # Two footprint sizes cover irregular and rectangular buildings.
    selections=[]
    for sy,sx in [(53,57),(43,49)]:
        lo=minimum_filter(np.where(valid,raw,0),size=(sy,sx))[::stride,::stride]
        hi=maximum_filter(raw,size=(sy,sx))[::stride,::stride]
        variation=(hi.astype('f4')-lo)*180/128
        n=15 if sy>50 else 13
        count=np.maximum(uniform_filter(touch,size=n)*n*n,0)
        danger=maximum_filter((risk>0).astype('f4'),size=n)
        hard=maximum_filter(solid,size=n).astype('f4')
        cost=variation+np.maximum(variation-170,0)*2+count*52+danger*1800+hard*1450
        cost[lo==0]=1e6
        cost[:22]=cost[-22:]=1e6
        cost[:,:22]=cost[:,-22:]=1e6
        for j in range(0,yy,10):
            for i in range(0,xx,10):
                sl=cost[j:j+10,i:i+10]
                y,x=np.unravel_index(sl.argmin(),sl.shape)
                y+=j;x+=i
                if cost[y,x]>=10000:continue
                selections.append((round(float(cost[y,x]),2),int(x)*stride,int(y)*stride))
    seen={(a//32,b//32) for a,b,_ in atlas['areas'][k]['seeds']}
    picks=[]
    for cost,x,y in sorted(selections):
        key=x//32,y//32
        if key in seen:continue
        seen.add(key)
        picks.append([x,y,cost])
        if len(picks)==400:break
    return picks

if __name__=='__main__':
    atlas=json.loads((BASE/'atlas.json').read_bytes())
    scene=json.loads((BASE/'hazards.json').read_bytes())
    seeds={}
    for k in atlas['areas']:
        seeds[k]=scout(k,atlas,scene)
        print(k,len(seeds[k]),seeds[k][:2],flush=True)
    (BASE/'clearing.json').write_text(json.dumps(seeds,separators=(',',':')),'utf8')
