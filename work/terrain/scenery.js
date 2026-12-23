import {gunzipSync} from 'fflate'
import {projected} from './field.js'
import {readInstances,worldBox} from './instances.js'

// All three vertex channels share the asset's unreduced extent.
export function sceneModels(meta,bytes){
 const data=gunzipSync(bytes)
 if(data.byteLength!==meta.bytes)throw Error('固定景物数据长度不符')
 return meta.models.map(q=>{
  const {box:b}=q,points=new Uint16Array(data.buffer,data.byteOffset+q.offset,q.nv*3)
  const faces=new Uint16Array(data.buffer,data.byteOffset+q.offset+q.nv*6,q.nf*3)
  const v=new Float32Array(points.length)
  for(let i=0;i<points.length;i++){
   const k=i%3
   v[i]=b[k]+points[i]*Math.max(1,b[k+3]-b[k])/65535
  }
  return {...q,v,faces}
 })
}
export function staticWorld(meta,bytes,models){return readInstances(meta,bytes,models)}

function positioned(item,tr,z){
 const {model,m}=item,v=model.v,vertices=new Float32Array(v.length)
 const [x,y]=tr.local(m[9],m[10])
 for(let j=0;j<v.length;j+=3){
  const a=v[j],b=v[j+1],c=v[j+2]
  const u=m[0]*a+m[3]*b+m[6]*c,w=m[1]*a+m[4]*b+m[7]*c
  vertices[j]=x+u*tr.co+w*tr.si
  vertices[j+1]=y+w*tr.co-u*tr.si
  vertices[j+2]=m[11]-z+m[2]*a+m[5]*b+m[8]*c
 }
 return {...item,vertices,faces:model.faces}
}

// Clip against the six planes of the building envelope. No assumption is
// made that the scene mesh is closed, or that its back faces support building.
function inBox(a,b,c,box){
 let ring=[a,b,c]
 for(let i=0;i<6;i++){
  const k=i%3,d=i<3?1:-1,v=box[i]
  if(!ring.length)return false
  if(ring.every(p=>d*(p[k]-v)>=0))continue
  const out=[]
  let p=ring.at(-1),front=d*(p[k]-v)>=0
  for(const q of ring){
   const here=d*(q[k]-v)>=0
   if(here!==front){
    const t=(v-p[k])/(q[k]-p[k])
    out.push([p[0]+t*(q[0]-p[0]),p[1]+t*(q[1]-p[1]),p[2]+t*(q[2]-p[2])])
   }
   if(here)out.push(q)
   p=q;front=here
  }
  ring=out
 }
 return ring.length>0
}
export function sceneGeometries(field,site,b){
 if(!field.scenery)return []
 const t=projected(site)
 return field.scenery.query(b).slice(0,180).map(i=>positioned(field.scenery.get(i),t,site.z))
}
export function scanWorld(profile,field,site,probes=[]){
 if(!field.scenery||!profile.entries.length)return null
 const ids=field.scenery.query(worldBox(profile,site)),tr=projected(site)
 const hits=[],affected=new Map()
 const box=profile.bounds.slice()
 // Fully buried scenery below every observed contact cannot obstruct the floor.
 let minimum=Infinity
 for(const q of probes)if(!q.missing&&(!q.isPost||q.row.foot))minimum=Math.min(minimum,q.low)
 if(Number.isFinite(minimum))box[2]=Math.max(box[2],minimum-site.z-1)
 let truncated=false,tested=0
 const a=[0,0,0],b=[0,0,0],c=[0,0,0]
 for(const i of ids){
  if(tested>350000){truncated=true;break}
  const ob=positioned(field.scenery.get(i),tr,site.z),{vertices:v,faces:f}=ob
  const contact=new Map()
  let count=0
  tested+=f.length/3
  for(let j=0;j<f.length;j+=3){
   const u=f[j]*3,w=f[j+1]*3,k=f[j+2]*3
   const x=Math.min(v[u],v[w],v[k]),X=Math.max(v[u],v[w],v[k])
   if(x>box[3]||X<box[0])continue
   const y=Math.min(v[u+1],v[w+1],v[k+1]),Y=Math.max(v[u+1],v[w+1],v[k+1])
   if(y>box[4]||Y<box[1])continue
   const z=Math.min(v[u+2],v[w+2],v[k+2]),Z=Math.max(v[u+2],v[w+2],v[k+2])
   if(z>box[5]||Z<box[2])continue
   for(let n=0;n<3;n++){a[n]=v[u+n];b[n]=v[w+n];c[n]=v[k+n]}
   if(!inBox(a,b,c,box))continue
   count++
   if(!(ob.mask&1)||!['Simple','CTF_UseComplexAsSimple'].includes(ob.model.kind))continue
   const dx=b[0]-a[0],dy=b[1]-a[1],ex=c[0]-a[0],ey=c[1]-a[1],det=dx*ey-dy*ex
   if(Math.abs(det)<.00001)continue
   for(const q of probes){
    const r=q.row
    if(q.deck||q.isPost&&!r.foot||r.x<x||r.x>X||r.y<y||r.y>Y)continue
    const A=r.x-a[0],B=r.y-a[1],s=(A*ey-B*ex)/det,t=(B*dx-A*dy)/det
    if(s<-.00001||t<-.00001||s+t>1.00001)continue
    const h=a[2]+s*(b[2]-a[2])+t*(c[2]-a[2])+site.z
    if(h>q.h+1&&h>(contact.get(r.i)??-Infinity))contact.set(r.i,h)
   }
  }
  if(count){
   for(const [j,h] of contact)if(h>(affected.get(j)??-Infinity))affected.set(j,h)
   hits.push({i,name:ob.model.name,source:ob.model.kind,profile:ob.profile,mask:ob.mask,count,contact,m:ob.m,visual:!['Simple','CTF_UseComplexAsSimple'].includes(ob.model.kind)})
  }
 }
 return {ids:ids.length,tested,hits,affected,truncated,solid:hits.filter(h=>!h.visual).length}
}

// Keep ranking separate from the recovered height equations and the editable
// site. Search never treats a possible obstacle as an automatic game failure.
export function workCost(q){
 const o=q.instances,g=q.scenery
 const blocked=(o?.truncated||g?.truncated)?50000:0
 const sunk=o?[...q.profile.protect].filter(i=>o.affected.has(i)).length:0
 const headroom=q.n?Math.max(0,40-(q.hi-q.lo)):0
 return blocked+sunk*470+headroom*15+(q.shore.length?145:0)+(g?.solid||0)*12000+(g?.hits.length||0)*90+(o?.ground||0)*8000+(o?.exact||0)*110+
   (o?.approx||0)*65+Math.min(500,o?.affected.size||0)*.55+q.failures.length*8000+q.flooded.length*2000+
   (q.flags.object?3800:0)+(q.terrainHits.length?9000:0)+(q.wet.length?900:0)
}
export function earlyCost(profile,field,site){
 if(!field.instances&&!field.scenery)return 0
 const b=worldBox(profile,site)
 const staticCount=field.scenery?.query(b).filter(i=>{const m=field.scenery.get(i).model;return m.kind==='Simple'||m.kind==='CTF_UseComplexAsSimple'}).length||0
 return staticCount*65+Math.min(130,field.instances?.query(b).length||0)*1.2
}

