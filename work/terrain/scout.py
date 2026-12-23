"""Explore the sparsest open patches of the Bog for a large PvE building.
This ranking is a fast raster prefilter only. survey.mjs verifies the world geometry."""
import sys
import numpy as np
import json
from clearing import bounds, zone_mask, BASE
from scipy.ndimage import minimum_filter,maximum_filter, uniform_filter
from scipy.signal import fftconvolve

def open_areas(k='Bog',spacing=2):
 with np.load(BASE/(k+'.npz')) as raw:
    h,valid,origin=raw["raw"],raw["valid"],raw["origin"]
 s=spacing
 z=(h[::s,::s].astype("f4")-32768)*1.40625+origin[2]
 valid=valid&(h>1650)&(h<64400)
 if k=='Bog':valid&=h>=32621
 risk=zone_mask(z.shape,origin,z,json.loads((BASE/'hazards.json').read_bytes()),s)
 lengths=np.array(z.shape)[::-1]
 density=np.zeros_like(z)
 for center,half,mask,fixed,fallback in bounds(k,"foliage"):
    pos=np.rint((center[:,:2]-origin[:2])/(s*100)).astype(int)
    x,y=np.clip(pos,[0,0],lengths-1).T
    a=(abs(center[:,2]-z[y,x]-900)<=half[:,2]+1100)&(pos==np.column_stack([x,y])).all(axis=1)
    np.add.at(density,(y[a],x[a]),6 if mask&1 else 1)
 den=[]
 for radius in [19,25,29]:
    j,i=np.mgrid[-17:18,-17:18]
    kernel=(((j*j+i*i)*s*s)<=radius*radius).astype("f4")
    den.append(np.rint(fftconvolve(density,kernel,"same")).astype("i4"))
 base=den[0]*.55+den[1]*.34+den[2]*.11
 options={}
 for size in [59,49,39]:
    low=minimum_filter(np.where(valid,h,0),size=(size,size))[::s,::s]
    high=maximum_filter(h,size=(size,size))[::s,::s]
    variation=(high.astype("f4")-low)*1.40625
    score=base+.004*variation+.04*np.maximum(variation-181,0)
    invalid=(low==0)|(maximum_filter(risk>0,size=size//s)>0)
    invalid[:40]=invalid[-40:]=True
    invalid[:,:40]=invalid[:,-40:]=True
    score[invalid]=1e5
    yy,xx=np.where((score==minimum_filter(score,size=9))&(score<15))
    for x,y in zip(xx,yy):
        b=float(score[y,x])
        # Additional lower cost for terrain that's clear over the full width.
        v=round(b+(59-size)*.1,3)
        key=(int(round(origin[0]+x*s*100)),int(round(origin[1]+y*s*100)))
        options[key]=min(v,options.get(key,1e9))
    print(k,size,len(xx),np.histogram(score,bins=[0,1,2,3,4,5,6,8,15])[0],flush=True)
 return [[x,y,q] for (x,y),q in sorted(options.items(),key=lambda r:r[1])]
if __name__=="__main__":
 k=sys.argv[1] if len(sys.argv)>1 else 'Bog'
 assert k in ('Bog','Arctic','Volcanic')
 a=open_areas(k)
 print(len(a),a[:4])
 (BASE/("scout-"+k+".tmp")).write_text(json.dumps(a[:1400]),'utf-8')

