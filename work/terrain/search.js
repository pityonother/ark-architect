import {inspect} from './probe.js'
import {clamp} from './field.js'
import {earlyCost,workCost} from './scenery.js'

const pause=()=>new Promise(r=>setTimeout(r,0))
function shortlist(scores,count,separation){
 const picked=[]
 for(const q of scores.sort((a,b)=>a.cost-b.cost||a.spread-b.spread)){
  if(!Number.isFinite(q.spread)||q.n===0||q.missing>0||q.excluded)continue
  if(picked.every(k=>Math.hypot(k.site.x-q.site.x,k.site.y-q.site.y)>=separation)){
   picked.push(q)
   if(picked.length===count)break
  }
 }
 return picked
}
// Coarse-to-fine search. Every reported result is rechecked using all probes,
// including edge samples and scene hazards. Never fabricate missing terrain.
export async function search(profile,field,site,{region=true,radius=6500,yawStep=45,clear=false,limit=5,progress=()=>{},stale=()=>false}={}){
 if(!profile.anchors.length)throw Error('当前工程没有能参与选址的地基或底柱')
 radius=clamp(radius,100,200000)
 const seeds=region&&field.seeds.length?[...field.seeds]:[]
 if(clear&&region&&field.meta?.clearSeeds)for(const [x,y] of field.meta.clearSeeds)seeds.push([field.x0+x*100,field.y0+y*100])
 if(!seeds.length)for(let v=-10;v<=10;v++)for(let u=-10;u<=10;u++){
  if(Math.hypot(u,v)>10)continue
  seeds.push([site.x+u*radius/10,site.y+v*radius/10])
 }
 seeds.unshift([site.x,site.y])
 const angles=[]
 for(let n=0;n<360;n+=yawStep>0?Math.max(yawStep,15):360)angles.push((site.yaw+n)%360)
 const light=[],medium=[],full=[]
 let eliminated=0
 let runs=0,fine=0
 const rate=Math.min(48,Math.max(4,Math.floor(120000/Math.max(1,profile.tests.length*angles.length))))
 for(let j=0;j<seeds.length;j++){
  const [x,y]=seeds[j]
  for(const yaw of angles){
   const row=inspect(profile,field,{...site,x,y,yaw},{auto:true,light:true,hazards:false})
   runs++
   if(Number.isFinite(row.spread)&&!row.missing&&row.n){
    if(field.meta&&region&&j>0){
     const n=field.meta.seeds?.length||0
     row.cost+=((j<=n?field.meta.seeds[j-1]:field.meta.clearSeeds?.[j-1-n])?.[2]||0)*(clear?.025:.2)
    }
    if(clear)row.cost+=earlyCost(profile,field,row.site)
    light.push(row)
   }
  }
  if(j%rate===0){progress('初筛',j,seeds.length);await pause();if(stale())return null}
 }
 // Retain the best two angles per location before applying a dense check.
 const unique=new Map()
 for(const t of light.sort((a,b)=>a.cost-b.cost)){
  const id=t.site.x+'/'+t.site.y,n=unique.get(id)||0
  if(n===2)continue
  unique.set(id,n+1)
  medium.push(t)
  if(medium.length>=(clear?500:350))break
 }
 const run=pose=>{
  const row=inspect(profile,field,pose,{auto:true,sceneObjects:clear})
  fine++
  const excluded=row.excluded.length>0
  if(excluded)eliminated++
  return {site:row.site,cost:row.cost+(clear?workCost(row):0),spread:row.spread,n:row.n,missing:row.missing,excluded}
 }
 // If all of the best-looking poses hit a zone, continue through the
 // reserve. Otherwise keep the original reproducible search budget.
 let budget=Math.min(medium.length,clear&&region?200:100),usable=0
 for(let j=0;j<budget;j++){
  const pose=run(medium[j].site)
  full.push(pose)
  if(!pose.excluded&&!pose.missing)usable++
  if(j+1===budget&&usable<limit*2)budget=Math.min(medium.length,budget+50)
  if(j%8===0){progress('逐件复核',j,budget);await pause();if(stale())return null}
 }
 const range=field.meta&&region?400:Math.max(20,radius/10)
 const picks=shortlist(full,Math.max(limit*2,8),range*.65)
 for(let j=0;j<picks.length;j++){
  let best=picks[j]
  for(const step of [range*.5,range*.16]){
   let list=[best]
   for(const [u,v] of [[0,-1],[-1,0],[1,0],[0,1],[-1,-1],[1,1],[1,-1],[-1,1]]){
    const x=best.site.x+u*step,y=best.site.y+v*step
    if((!region||!field.meta)&&Math.hypot(x-site.x,y-site.y)>radius+.001)continue
    list.push(run({...best.site,x,y}))
   }
   if(yawStep)for(const k of [-1,1])list.push(run({...best.site,yaw:(best.site.yaw+k*Math.min(15,yawStep/3)+360)%360}))
   best=shortlist(list,1,0)[0]||best
   full.push(best)
  }
  progress('精调位置',j+1,picks.length);await pause();if(stale())return null
 }
 const results=shortlist(full,limit,Math.max(50,range*.9)).map(r=>inspect(profile,field,r.site))
 return {results,runs,fine,eliminated}
}


// Repeat the regional screen with the lead pose as an unpenalized seed, then
// search inside two successively smaller disks. Keep the original if none of
// the local moves improves the fully checked pose. Never override fixed yaw.
export async function intensify(profile,field,first,{yawStep=45,clear=false,progress=()=>{},stale=()=>false}={}){
 if(!first||!field.meta)throw Error('请先选择一个真实地表候选')
 let best=first,runs=0,fine=0,eliminated=0
 const steps=[]
 for(const [label,region,radius] of [['全区复筛',true,6500],['15 米精搜',false,1500],['4 米精搜',false,400]]){
  const result=await search(profile,field,best.site,{region,radius,yawStep:region?yawStep:yawStep?15:0,clear,stale,
   progress:(s,i,n)=>progress(label+' · '+s,i,n)})
  if(!result||stale())return null
  const next=result.results[0]
  const score=q=>q.cost+(clear?workCost(q):0)
  if(next&&!next.excluded.length&&!next.missing&&score(next)<score(best)&&next.failures.length<=best.failures.length&&
    next.sunk>=best.sunk&&next.flooded.length<=best.flooded.length)best=next
  runs+=result.runs;fine+=result.fine;eliminated+=result.eliminated
  steps.push({label,best,runs:result.runs,fine:result.fine,eliminated:result.eliminated})
 }
 let protectedSite=false
 if(clear&&field.instances&&field.scenery&&!best.excluded.length&&!best.missing&&!best.failures.length){
  const last=await settle(profile,field,best,{yawStep,progress,stale})
  if(!last||stale())return null
  best=last.best;protectedSite=last.passed
  runs+=last.runs;fine+=last.fine;eliminated+=last.eliminated
  steps.push({label:'岸线与下沉区',...last})
 }
 return {best,steps,runs,fine,eliminated,protectedSite}
}

// Local review of a real site. A slight translation may keep the entire
// protected group clear of resource instances and the footprint off water.
// Evaluate the same 3 x 3 x 3 lateral / yaw grid as the tolerance panel.
function canSettle(q,slack=10){
 const o=q.instances,w=q.scenery
 return !!(q.n&&o&&w&&!q.failures.length&&!q.missing&&!q.excluded.length&&!q.terrainHits.length&&
  !q.flags.object&&!q.flags.edge&&!q.flags.water&&!q.wet.length&&!q.shore.length&&!q.flooded.length&&
  !w.truncated&&!w.hits.length&&!o.ground&&!o.truncated&&
  [...q.profile.protect].every(i=>!o.affected.has(i))&&q.site.z>=q.lo+slack&&q.site.z<=q.hi-slack)
}
export async function settle(profile,field,first,{yawStep=45,progress=()=>{},stale=()=>false}={}){
 if(!field.instances||!field.scenery)return null
 const origin=first.site,rot=yawStep?[0,-2,2]:[0],locations=[]
 const ranked=[]
 for(let x=-10;x<=10;x++)for(let y=-10;y<=10;y++)if(x*x+y*y<=100){
  for(const da of rot)locations.push({...origin,x:origin.x+100*x,y:origin.y+100*y,yaw:(origin.yaw+da+360)%360})
 }
 let fine=0,runs=0,eliminated=0,last=performance.now()
 for(const pose of locations){
  if(stale())return null
  runs++
  if(performance.now()-last>60){progress('复核岸线与下沉区',runs,locations.length);await pause();last=performance.now()}
  const light=inspect(profile,field,pose,{auto:true,light:true,hazards:false})
  if(light.missing||light.hi-light.lo<20||!light.n)continue
  const q=inspect(profile,field,pose,{auto:true})
  fine++
  if(q.excluded.length)eliminated++
  if(!canSettle(q))continue
  ranked.push({site:q.site,score:q.cost+workCost(q)+Math.min(60,q.instances.affected.size)*.8+
   (pose.yaw===origin.yaw?0:5)})
 }
 ranked.sort((a,b)=>a.score-b.score)
 let found=null
 for(const [j,r] of ranked.slice(0,20).entries()){
  if(stale())return null
  let ok=true,lo=-Infinity,hi=Infinity
  for(const da of [-1,0,1])for(const dx of [-50,0,50])for(const dy of [-50,0,50]){
   if(!ok)break
   const s=r.site,q=inspect(profile,field,{...s,x:s.x+dx,y:s.y+dy,yaw:s.yaw+da},{verticalPadding:10})
   fine++
   if(q.excluded.length)eliminated++
   lo=Math.max(q.lo,lo);hi=Math.min(q.hi,hi)
   if(!canSettle(q))ok=false
  }
  progress('复核周围偏差',j+1,Math.min(20,ranked.length))
  await pause()
  if(ok){
   // Balance vertical slack over the common interval. Do not move to its
   // midpoint without testing the actual scene again at every extreme.
   const mid=(lo+hi)*.5
   for(const z of [mid,r.site.z]){
    let safe=true
    for(const da of [-1,0,1])for(const dx of [-50,0,50])for(const dy of [-50,0,50])for(const dz of [-10,0,10]){
     if(!safe)break
     if(stale())return null
     const s=r.site,q=inspect(profile,field,{...s,x:s.x+dx,y:s.y+dy,yaw:s.yaw+da,z:z+dz})
     fine++
     if(q.excluded.length)eliminated++
     if(!canSettle(q,0))safe=false
     if(performance.now()-last>60){progress('检查整体高度与清障',fine,fine+1);await pause();last=performance.now()}
    }
    if(safe){found=inspect(profile,field,{...r.site,z});break}
   }
   if(found)break
  }
 }
 return {best:found||first,passed:!!found,runs,fine,eliminated}
}
