// Stress-test only the newly introduced contacts. This optional scenario
// does not conflate a geometric probe with an actual server rejection.
import fs from 'node:fs'
import os from 'node:os'
import {cat,loadSource,material,unique} from './fleet.mjs'
import {dir,rawRead,marks} from './select_fleet.mjs'
import {evaluateBuild} from './buildability.js'
import {simulate} from '../order/simulate.js'
globalThis.scheduler={yield:async()=>{}}
os.setPriority(0,os.constants.priority.PRIORITY_BELOW_NORMAL)
let records={},checks=0,max=0
for(const f of unique){
 const data=rawRead(f)
 const rows=data.rows.filter(marks)
 if(!rows.length&&f.n<=2000)continue
 const t=loadSource(f)
 for(const r of (f.n>2000?data.rows:rows)){
  const e=material(t,r.target).copy.entries,a=await evaluateBuild(cat,e)
  const d=records[r.sha]={}
  if(f.n>2000)d.pending=a.plan.pending
  for(const k of ['main','saved','ground']){
   const q=r[k]
   if(!q?.fresh.length)continue
   const blockers=[],options=k==='main'?{}:k==='saved'?{fileOrder:true}:{pillars:'bottom'}
   for(const h of q.fresh){
    ;(blockers[h.last]??=[]).push(h.first)
    if(h.reverse==='hit')(blockers[h.first]??=[]).push(h.last)
   }
   const base=k==='main'?a.plan:k==='saved'?a.file:simulate(cat,e,a,options)
   const s=simulate(cat,e,a,{...options,blockers})
   const pending=s.pending.filter(i=>base.rows[i].phase>=0),direct=pending.filter(i=>s.rows[i].blockedBy!=null)
   d[k]={pending,direct,downstream:pending.length-direct.length,commit:pending.filter(i=>s.rows[i].atCommit)}
   max=Math.max(max,pending.length)
   checks++
  }
 }
 if(Object.keys(records).length%30===0)console.log(Object.keys(records).length,checks)
}
fs.writeFileSync(dir+'stress.json',JSON.stringify(records))
console.log('Scenarios',checks,'largest incremental pending count',max)
