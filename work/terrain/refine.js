import {inspect} from './probe.js'
import {sensitivity} from './section.js'

const pause=()=>new Promise(r=>setTimeout(r,0))
// Hold heading fixed. First find a small XY displacement, then verify a
// common Z interval across lateral/yaw errors and both extremes of Z error.
export async function refine(profile,field,site,{xy=50,angle=1,z=10,radius=800,stale=()=>false,progress=()=>{}}={}){
 if(!profile.anchors.length)throw Error('需要可测的地基或底柱')
 if(![xy,angle,z,radius].every(Number.isFinite)||radius<10||radius>5000)throw Error('微调半径需在 0.1 至 50 米')
 let tested=0,full=0,best=null
 const visited=new Set()
 function check(x,y){
  const distance=Math.hypot(x-site.x,y-site.y)
  if(distance>radius+.001||best&&distance>=best.distance-.001)return
  const id=x.toFixed(4)+','+y.toFixed(4)
  if(visited.has(id))return
  visited.add(id);tested++
  const v={...site,x,y}
  // The centre-only interval is a necessary condition. Reject it early
  // before constructing the envelope of all polygon edge samples.
  const light=inspect(profile,field,v,{light:true,auto:true,hazards:false})
  if(!light.n||light.missing||light.hi-light.lo<2*z)return
  let lo=light.lo,hi=light.hi
  for(const [u,w] of [[-xy,0],[xy,0],[0,-xy],[0,xy],[-xy,-xy],[xy,xy],[-xy,xy],[xy,-xy],[0,0]]){
   for(const da of angle?[-angle,angle,0]:[0]){
    const q=inspect(profile,field,{...v,x:x+u,y:y+w,yaw:site.yaw+da},{light:true,hazards:false})
    if(q.missing||!q.n)return
    lo=Math.max(lo,q.lo);hi=Math.min(hi,q.hi)
    if(hi-lo<2*z)return
   }
  }
  full++
  const range=sensitivity(profile,field,v,{xy,angle,z})
  if(!range.common||range.hi-range.lo<2*z)return
  const action={...v,z:range.goal}
  const q=inspect(profile,field,action)
  if(q.failures.length||q.terrainHits.length||q.flooded.length||q.excluded.length||q.flags.water)return
  const pass=sensitivity(profile,field,action,{xy,angle,z,scene:true})
  if(pass.marginPass!==pass.count||pass.pass!==pass.count||pass.below||pass.zone)return
  best={result:q,range:pass,distance}
 }
 const sweep=async(center,step,n)=>{
  const list=[]
  for(let i=-n;i<=n;i++)for(let j=-n;j<=n;j++){
   if(i*i+j*j>n*n)continue
   const x=center.x+i*step,y=center.y+j*step
   list.push([x,y,Math.hypot(x-site.x,y-site.y)])
  }
  list.sort((a,b)=>a[2]-b[2])
  let time=performance.now()
  for(const [x,y,r] of list){
   if(stale())return
   if(best&&r>=best.distance)break
   check(x,y)
   if(performance.now()-time>55){progress(tested,full);await pause();time=performance.now()}
  }
 }
 await sweep(site,radius/16,16)
 for(const factor of [64,256]){
  if(!best||best.distance<.01||stale())break
  await sweep(best.result.site,radius/factor,6)
 }
 if(stale())return null
 return {tested,full,best}
}

