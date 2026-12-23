import {projected} from './field.js'
import {inspect,coversMargin} from './probe.js'
import {evaluateNative} from './native.js'

// Intersect a horizontal outline with a local X or Y section. For posts
// without a sampled rim the box is the only approximation displayed.
export function sectionSpan(row,along,fixed){
 const flip=1-along,b=row.box
 if(fixed<b[flip]||fixed>b[flip+3])return null
 if(!row.rim.length)return [b[along],b[along+3]]
 const hits=[]
 for(let i=0,j=row.rim.length-1;i<row.rim.length;j=i++){
  const a=row.rim[j],c=row.rim[i],u=a[flip],v=c[flip]
  if(Math.abs(u-fixed)<1e-6)hits.push(a[along])
  if((u<fixed)!==(v<fixed))hits.push(a[along]+(c[along]-a[along])*(fixed-u)/(v-u))
 }
 return hits.length?[Math.min(...hits),Math.max(...hits)]:null
}
export function sectionAt(result,field,id,axis=0,zoom=false){
 const {profile:p,site}=result,selected=result.byIndex.get(id)
 if(!selected)return null
 const target=selected.row,coord=[target.x,target.y],at=coord[axis],fixed=coord[1-axis]
 const radial=Math.max(450,(p.bounds[axis+3]-p.bounds[axis])*.045)
 const a=zoom?at-740:p.bounds[axis]-radial,b=zoom?at+740:p.bounds[axis+3]+radial
 const {xy}=projected(site)
 const points=[]
 const n=Math.max(250,Math.min(1800,Math.ceil((b-a)/14)))
 for(let i=0;i<=n;i++){
  const v=a+(b-a)*i/n
  const [x,y]=axis?xy(fixed,v):xy(v,fixed)
  points.push([v,field.height(x,y),field.waterAt?.(x,y)])
 }
 const pieces=[]
 for(const q of result.tested){
  const r=q.row
  if(q.isPost&&(r.top<p.walk-3200||r.base>p.walk+100)&&r.i!==id)continue
  const cut=sectionSpan(r,axis,fixed)
  if(!cut||cut[0]>b||cut[1]<a)continue
  pieces.push({q,l:Math.max(a,cut[0]),r:Math.min(b,cut[1]),lo:r.base+site.z,hi:r.top+site.z})
 }
 pieces.sort((x,y)=>Number(x.q.row.i===id)-Number(y.q.row.i===id)||x.lo-y.lo)
 return {a,b,axis,fixed,at,points,pieces,selected}
}
function qualifies(result,z){
 for(const q of result.tested){
  const r=q.row
  if(q.isPost&&!r.required)continue
  if(q.missing||q.high>z+(q.deck?r.base:r.top))return false
  if(!q.deck&&!evaluateNative(r.rule,r.z+z,q.h,q.mode).acceptable)return false
 }
 return !!result.n&&!result.missing
}
// These offsets form an editing sensitivity experiment, not a probability
// model. All poses use the same rigid group; the 12 protected foundations
// share the proposed change in height. Never relevel an individual part.
export function sensitivity(profile,field,site,{xy=50,angle=1,z=10,scene=false}={}){
 const steps=n=>n?[-n,0,n]:[0]
 const heights=steps(z),samples=[]
 let lo=-Infinity,hi=Infinity,pass=0,marginPass=0,covered=0,warning=0,below=0,zone=0
 let worst=null,rootRisk=new Map()
 for(const dx of steps(xy))for(const dy of steps(xy))for(const da of steps(angle)){
  const q=inspect(profile,field,{...site,x:site.x+dx,y:site.y+dy,yaw:site.yaw+da},{hazards:scene,sceneObjects:false,verticalPadding:z})
  lo=Math.max(lo,q.lo);hi=Math.min(hi,q.hi)
  const valid=!!q.n&&!q.missing
  if(valid)covered++
  let here=0
  for(const dz of heights){
   const h=site.z+dz
   if(qualifies(q,h)){pass++;here++}
   if(coversMargin(q,h))marginPass++
  }
  if(q.warnings.length)warning++
  if(q.excluded.length||q.flags.water)zone++
  if(q.wet.some(t=>!t.isPost&&t.dry<z))below++
  for(const f of q.failures)rootRisk.set(f.row.i,(rootRisk.get(f.row.i)||0)+1)
  const row={dx,dy,da,here,lo:q.lo,hi:q.hi,missing:q.missing,risks:q.failures.length}
  if(!worst||row.here<worst.here||row.here===worst.here&&row.risks>worst.risks)worst=row
  samples.push(row)
 }
 const n=samples.length,count=n*heights.length
 const common=covered===n&&Number.isFinite(lo+hi)&&lo<=hi
 return {lo,hi,common,goal:common?(lo+hi)*.5:null,count,n,pass,marginPass,covered,warning,below,zone,worst,samples,
  risk:[...rootRisk].sort((a,b)=>b[1]-a[1]||a[0]-b[0]),xy,angle,z}
}

