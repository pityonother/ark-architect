// Recover all reported static pairs, then inspect ordinary probes for parts
// without a schedule in either the default or bottom-post scenario. This
// second group is a question for site planning, never an assumed build order.
import assert from 'node:assert/strict'
import {gzipSync,gunzipSync} from 'node:zlib'
import fs from 'node:fs'
import os from 'node:os'
import {parentPort,Worker,isMainThread} from 'node:worker_threads'
import {cat,unique,loadSource,material,hash} from './fleet.mjs'
import {evaluateBuild,staticDelta} from './buildability.js'
import {simulate} from '../order/simulate.js'
import {probePair,placementQuery} from './placement.js'
import {checkCollisions,structureBody} from '../collision/collision.js'
const idx=(i,j)=>i>j?i+'-'+j:j+'-'+i
const path='output/fleet/',out=path+'evidence/'
const sig=hash(JSON.parse(fs.readFileSync(path+'progress.json')).version+hash(fs.readFileSync(new URL(import.meta.url))))
async function extract(f){
 const data=JSON.parse(gunzipSync(fs.readFileSync(path+'raw/'+f.hash+'.json.gz')))
 const work={hash:f.hash,sig,rows:{}}
 if(!data.rows.some(r=>r.swaps&&(r.add||r.main.fresh.length||r.saved.fresh.length||r.ground?.fresh.length||r.main.pending)))return work
 const t=loadSource(f),src=t.entries,original=await evaluateBuild(cat,src)
 const eligibility=(a,e,ground)=>ground?simulate(cat,e,a,{pillars:'bottom'}):a.plan
 for(const r of data.rows){
  if(!r.swaps)continue
  const doc=material(t,r.target),e=doc.copy.entries
  assert.equal(hash(doc.text),r.sha)
  const a=r.changes.phase||r.changes.parent||r.link.length||r.support.length?await evaluateBuild(cat,e):original
  const plan=eligibility(a,e,r.ground)
  assert.equal(plan.pending.length,(r.ground||r.main).pending)
  const pairs={},candidates=new Set(plan.pending)
  if(r.add){
   const hits=checkCollisions(cat,e),d=staticDelta(cat,src,e,original.collisions,hits)
   assert.equal(d.added.length,r.add)
   for(const h of d.added){
    const {i,j}=h,first=a.plan.rows[i],last=a.plan.rows[j]
    const blocked=first.phase<0||last.phase<0
    const prior=first.phase<last.phase||first.phase===last.phase&&first.pos<last.pos
    const [x,y]=prior?[i,j]:[j,i],probe=probePair(cat,e[y],e[x],e[a.plan.rows[y].parent])
    pairs[idx(i,j)]={i,j,depth:h.depth,static:h.state,placement:blocked?'pending':probe.state,reason:blocked?'waiting':probe.reason,first:blocked?null:x}
   }
  }
  for(const item of [r.main,r.saved,r.ground])for(const {first:i,last:j} of item?.fresh||[]) {
   (pairs[idx(i,j)]??={i,j}).fresh=true
  }
  let tested=0
  if(candidates.size){
   const boxes=e.map(x=>structureBody(cat,x)?.box),changed=e.map((x,i)=>x.structure!==src[i].structure)
   for(let i=0;i<e.length;i++){
    if(!boxes[i])continue
    const unassigned=candidates.has(i)
    const q=placementQuery(cat,e[i]),b=q?.field?.bounds
    if(!b)continue
    let prior
    for(let j=0;j<e.length;j++){
     if(j===i||(!unassigned&&!candidates.has(j))||(!changed[i]&&!changed[j]))continue
     const x=boxes[j]
     if(!x||x[3]<b[0]||x[0]>b[3]||x[4]<b[1]||x[1]>b[4]||x[5]<b[2]||x[2]>b[5])continue
     tested++
     const p=probePair(cat,e[i],e[j],null,q)
     if(p.state!=='hit')continue
     const s=probePair(cat,src[i],src[j],null,prior??=placementQuery(cat,src[i]))
     if(!['clear','filtered'].includes(s.state))continue
     const pair=pairs[idx(i,j)]??={i,j}
     if(pair.fresh)continue
     const reverse=probePair(cat,e[j],e[i])
     ;(pair.potential??=[]).push({first:j,last:i,reverse:reverse.state,reason:reverse.reason,points:p.points,sweeps:p.sweeps})
    }
   }
  }
  work.rows[r.id]={tested,pairs:Object.values(pairs)}
 }
 return work
}
if(isMainThread){
 os.setPriority(0,os.constants.priority.PRIORITY_BELOW_NORMAL)
 fs.mkdirSync(out,{recursive:true})
 const tasks=unique.slice().sort((x,y)=>y.n-x.n).filter(f=>{
  try{return JSON.parse(gunzipSync(fs.readFileSync(out+f.hash+'.gz'))).sig!==sig}catch{return true}
 })
 let done=0,errors=0
 console.log('Input',tasks.length,sig)
 await Promise.all(Array.from({length:5},()=>new Promise((resolve,reject)=>{
  const w=new Worker(new URL(import.meta.url))
  w.on('error',reject)
  const next=()=>{if(tasks.length)w.postMessage(tasks.shift());else w.terminate().then(resolve)}
  w.on('message',r=>{
   if(r.error){console.error(r.hash,r.error);errors++}
   if(++done%100===0)console.log(new Date().toISOString(),done)
   next()
  });next()
 })))
 console.log('Completed',done,'errors',errors);assert.equal(errors,0)
}else{
 globalThis.scheduler={yield:async()=>{}}
 parentPort.on('message',async f=>{
  try{
   const d=await extract(f),p=out+f.hash+'.gz'
   fs.writeFileSync(p+'.tmp',gzipSync(JSON.stringify(d),{level:3}))
   fs.renameSync(p+'.tmp',p)
   parentPort.postMessage({ok:true})
  }catch(e){parentPort.postMessage({hash:f.hash,error:e.stack})}
 })
}
