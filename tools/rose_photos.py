"""Take actual WPF project photos with the measured game cameras, no UI overlays.

Run only on an isolated test profile. The renderer is the real workshop canvas.
The tool does not change the user's workshop preferences or edit image data.
"""
from pathlib import Path
import argparse
import json
import math
import struct
import sys

from rose_review import ROOT, read, dump, sha
from verify_desktop import library_of
sys.path.insert(0,str(ROOT/'work/desktop'))
from host_test import editor, sync_playwright, tempdir, wait_for
from orbit_test import settle

SCENE="""()=>{
 const v=arkAssets.testView, ap=v.appearances, lib=ap.lib, cat=lib.cat
 return v.rows.map(({i,p,e,box,matrix})=>{
  let look=null
  if(p.startsWith('@skin/')){
   const a=ap.item(p)
   const parts=ap.renderedParts(p).map(([key,basis,materials])=>[
    key,basis,materials,cat.models[key].name,cat.models[key].bounds])
   look={tag:a.tag,n:a.n,s:a.s,source:String(cat.sets[a.s].version),title:lib.meta(a.group).title,
         partial:!!a.partial,aliases:a.aliases||null,parts}
  }
  return {i,entry:e,path:p,mat:matrix.toArray(),bounds:[box.min.toArray(),box.max.toArray()],look}
 })
}"""
STAND="""([eye,aim,angle])=>{
 const v=arkAssets.testView
 v.visit(eye,aim,angle)
 return [v.cam.position.toArray(), v.controls.target.toArray(),v.cam.fov,v.cam.aspect]
}"""
MATERIALS="""()=>{
 const v=arkAssets.testView, ap=v.appearances, cat=ap.lib.cat, slots=[]
 for (const {i,p,o} of v.rows) {
  if(!p.startsWith('@skin/'))continue
  const used=new Set(o.geometry.groups.filter(g=>g.count>0).map(g=>g.materialIndex))
  let index=0
  for(const [model,basis,materials] of ap.renderedParts(p)){
   for(const [slot,key] of materials.entries()){
    const mat=o.material[index]
    slots.push({id:i, model,slot,name:cat.materials[key].name,rgb:mat.color.toArray(),
                metal:mat.metalness,rough:mat.roughness,opacity:mat.opacity,emission:mat.emissive.toArray(),
                referenced:mat.visible&&used.has(index)})
    index++
   }
  }
  if(index!==o.material.length)throw Error('Unmapped material index at '+i)
 }
 return slots
}"""


def capture(app, original, out, extra=()):
    out.mkdir(parents=True,exist_ok=False)
    shots=read(original/'shots.json')
    assert len(shots)==9 and all((original/(s[0]+'.png')).is_file() for s in shots)
    with tempdir()as tmp,sync_playwright()as pw,editor(pw,tmp,'--rose',exe=app/'ARK Architect.exe')as(_,p,errors):
        ev=p.evaluate
        wait_for(lambda:ev('()=>arkAssets.testView?.rows.length===2148'),35)
        settle(p,850)
        canvas=p.locator('#world')
        assert ev("""()=>{const v=arkAssets.testView
          return v.grass?.visible && v.surfaces.preset==='day' && v.surfaces.quality &&
          +document.getElementById('levelEv').value===84 && !v.wire && !v.pieceColors}""")
        # Fit the canvas without stretching or changing its scene or lighting.
        # The window belongs to this test's private --test-root.
        for _ in range(4):
            w,h,cw,ch=ev('()=>[innerWidth,innerHeight,arkAssets.testView.canvas.clientWidth,arkAssets.testView.canvas.clientHeight]')
            if (cw,ch)==(2228,1213):break
            p.set_viewport_size(dict(width=w+2228-cw,height=h+1213-ch))
            settle(p,280)
        ev("""()=>{
         const v=arkAssets.testView
         for(const element of v.canvas.parentElement.children){
           if(element!==v.canvas)element.style.visibility='hidden'
         }
         v.r.setPixelRatio(1)
         v.measure()
        }""")
        settle(p)
        assert ev('()=>[arkAssets.testView.canvas.width,arkAssets.testView.canvas.height]')==[2228,1213]
        scene=ev(SCENE)
        prior=read(original/'rendered.json')
        for s,v in zip(scene,prior,strict=True):
            if any(s[k]!=v[k]for k in ('i','entry','path','mat')):
                raise ValueError('Not the original workshop scene')
            if s['look']:
                for a,b in zip(s['look']['parts'],v['look']['parts'],strict=True):
                    if a[:4]!=b[:4]:
                        raise ValueError('Preview selection, part or material changed')
        dump(out/'rendered.json',scene)
        dump(out/'material-bindings.json',ev(MATERIALS))
        measured=[]
        for tag,eye,aim,hfov,*_ in [*shots,*extra]:
            vfov=math.degrees(2*math.atan(math.tan(math.radians(hfov)/2)*1213/2228))
            cam=ev(STAND,[eye,aim,vfov])
            settle(p,400)
            assert abs(cam[3]-2228/1213)<1e-6 and abs(cam[2]-vfov)<1e-5
            for actual,target in zip(cam[:2],(eye,aim)):
                assert math.dist([actual[0],actual[2],actual[1]],target)<.001
            dest=out/(tag+'.png')
            canvas.screenshot(path=str(dest),timeout=20000)
            with dest.open('rb')as fp:
                assert struct.unpack('>II',fp.read(24)[16:24])==(2228,1213)
            measured.append([tag,eye,aim,hfov,cam])
        if errors:
            raise ValueError(errors[:3])
        dump(out/'shots.json',measured[:9])
        if extra:dump(out/'closeups.json',measured[9:])
        dump(out/'renderer.json',dict(version=app.name,library=sha(library_of(app)/'catalog.db'),
                bindings=sha(out/'material-bindings.json'),
                scene=sha(out/'rendered.json'),images={s[0]:sha(out/(s[0]+'.png')) for s in measured}))
        print('Verified',len(scene),'rows and',len(measured),'aligned views',out.name)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('app',type=Path)
    parser.add_argument('reference',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--extra',type=Path)
    args=parser.parse_args()
    capture(args.app.resolve(),args.reference.resolve(),args.output.resolve(),read(args.extra) if args.extra else ())
