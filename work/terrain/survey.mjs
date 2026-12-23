// Broad independent cross-check for sparse PVE plots, after running scout.py.
import fs from 'node:fs'
import path from 'node:path'
import {HERE,combine,world,catalog as c,read} from './fixtures.mjs'
import {initialSite,localHazards,offLimits} from './field.js'
import {profile,inspect} from './probe.js'
import {settle} from './search.js'
const area=process.argv[2]||'Bog'
if(!['Bog','Arctic','Volcanic'].includes(area))throw Error('Unexpected area')
const {t,layers}=combine(), p=profile(c,t.entries,layers[1].ids), f=world(area)
const origin={...initialSite(),area}
const picks=[]
const count={total:0,missing:0,limited:0,reviewed:0,wet:0,solid:0,visual:0,clear:0}
for(const [i,[x,y]]of read('scout-'+area+'.tmp').entries()){
 for(let yaw=0;yaw<360;yaw+=15){
   count.total++
   const a=inspect(p,f,{...origin,x,y,yaw},{light:true,hazards:false,auto:true})
   if(a.missing||a.hi-a.lo<30){count.missing++;continue}
   const {flags}=localHazards(f,a.site,p,a.site.z)
   if(offLimits(flags).length||flags.object||flags.water||flags.edge){count.limited++;continue}
   const q=inspect(p,f,a.site,{auto:true})
   count.reviewed++
   if(q.wet.length||q.shore.length||q.flooded.length){count.wet++;continue}
   if(q.scenery.solid||q.instances.ground||q.instances.truncated||q.scenery.truncated){count.solid++;continue}
   if(q.scenery.hits.length){count.visual++;continue}
   if(q.terrainHits.length||q.excluded.length||q.missing||q.failures.length||q.hi-q.lo<30)continue
   count.clear++
   const ob=q.instances
   const sunk=[...p.protect].filter(i=>ob.affected.has(i)).length
   const score=ob.hits.length*100+sunk*20+Math.min(200,ob.affected.size)*.3+q.spread*.08+Math.max(0,80-q.hi+q.lo)*1.5
   picks.push({x,y,z:q.site.z,yaw,score,spread:q.spread,width:q.hi-q.lo,count:ob.hits.length,affected:ob.affected.size,sunk})
 }
 if(i%100===0)console.log(i,count.reviewed,count.clear)
}
picks.sort((a,b)=>a.score-b.score)
const best=[]
for(const k of picks)if(best.every(v=>Math.hypot(v.x-k.x,v.y-k.y)>800))best.push(k)
console.log(count,best.length,best.slice(0,6))
fs.writeFileSync(path.join(HERE,'investigate-'+area+'.tmp'),JSON.stringify({count,best,picks}))
const checked=[]
for(const {x,y,yaw,z} of best.slice(0,5)){
 const q=await settle(p,f,inspect(p,f,{...origin,x,y,yaw,z}))
 const r=q.best
 checked.push({accepted:q.passed,site:r.site,spread:r.spread,width:r.hi-r.lo,objects:r.instances.hits.length,affected:r.instances.affected.size})
 console.log('verified',q.passed,r.site.x,r.site.y,r.site.z,r.site.yaw,r.hi-r.lo,r.spread,r.instances.hits.length,r.instances.affected.size)
}
fs.writeFileSync(path.join(HERE,'survey-'+area+'.json'),JSON.stringify({area,count,verified:checked},null,2)+'\n')
