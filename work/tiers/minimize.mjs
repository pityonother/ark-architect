// A change in a five-actor collection can change a neighbouring receiver's
// parent. Try anchors from different batches, then pare each plan down.
import {isMainThread,Worker,parentPort} from 'node:worker_threads'
import fs from 'node:fs'
import os from 'node:os'
import {cat,unique,material,loadSource} from './fleet.mjs'
import {solution,rawRead,dir,marks} from './select_fleet.mjs'
import {plans,staged,checker,modes,requested,resolved,assess} from './sequence.mjs'
import {isProtected} from '../exchange/base.js'
import {trial} from './projection.mjs'
import {evaluateBuild} from './buildability.js'
import {phaseArchive,expandOrder} from './order_copy.js'
const where=dir+'minimal/'
const uniq=x=>[...new Set(x)].sort((a,b)=>a-b)
const range=n=>Array.from({length:n},(_,i)=>i)
async function trim({f,r,s}){
 const t=material(loadSource(f),r.target).copy,e=t.entries,a=await evaluateBuild(cat,e)
 const goals=requested(r).filter(g=>g.safe),all=modes(r),base=plans(e,a,all),check=checker(e)
 const orig=Object.fromEntries(all.map(k=>[k,check(base[k])]))
 const missing=goals.filter(g=>!s.cleared.includes(g.id)),frontEdits=s.frontEdits||null
 const order=frontEdits?expandOrder(f.n,frontEdits):range(f.n)
 const tests=new Set()
 const priority=all.slice()
 if(!missing.length&&r.ground)priority.unshift(...priority.splice(priority.indexOf('groundFile'),1))
 let saved=null,full=0
 async function test(mask){
  const held=new Set(mask),str=mask.join()
  if(!mask.length||tests.has(str))return false
  tests.add(str)
  const keep=order.filter(i=>!held.has(i))
  if(priority.some(k=>!trial(e,a,keep,k,base[k],orig[k],check)))return false
  full++
  const b=await staged(t,mask,all,base,a,true,frontEdits?order:null)
  if(!b?.rows)return false
  const cleared=resolved(e,goals,b.rows).map(g=>g.id)
  if(cleared.length!==goals.length||!s.cleared.every(id=>cleared.includes(id)))return false
  const proof=assess(all,b.rows,orig,check)
  if(!proof)return false
  phaseArchive(t,mask,b.anchors,a.plan.pending,frontEdits)
  saved={before:r.sha,phase:{delay:mask,proof,cleared,anchors:b.anchors,pending:a.plan.pending,frontEdits}}
  return true
 }
 const essentials=uniq(goals.map(g=>g.first))
 if(missing.length){
  const phase=Math.max(...missing.map(g=>base.main[g.first].phase))+1
  const z=Math.max(...missing.map(g=>e[g.first].loc.z))+5
  const available=range(f.n).filter(i=>!essentials.includes(i)&&!isProtected(e[i].structure)&&!e[i].miscEntryData&&
   e[i].loc.z<z&&base.main[i].phase>=1&&base.main[i].phase<=phase&&a.parents[i].length>=1&&!cat.classes[e[i].structure]?.rules?.bIsFoundation)
  let seed=783233
  const next=n=>((seed=(Math.imul(seed,1664525)+1013904223)>>>0)>>>10)%n
  const pools=[available.filter(i=>base.main[i].phase>phase-13),available.filter(i=>base.main[i].phase>phase-28&&base.main[i].phase<phase-2),
   available.filter(i=>/Railing|Ceiling|Slope/.test(e[i].structure)),available.filter(i=>i<phase*2+29),available]
  for(let k=0;k<400;k++){
   const choices=pools[k%pools.length],count=[1,2,3,4,4,4,4,5,6,7,8,9][next(12)]
   if(!choices.length)continue
   const extra=Array.from({length:count},()=>choices[next(choices.length)])
   if(await test(uniq(essentials.concat(extra))))break
  }
  if(!saved)return [tests.size,full,'unchanged']
 }
 const initial=saved?.phase||s
 const optional=initial.delay.filter(i=>!essentials.includes(i))
 // Smallest subset first, including the empty subset. For long optional
 // lists do single-removal and pair-removal passes to bound runtime.
 if(optional.length<=8){
  const lengths=range(2**optional.length-1)
  const count=n=>n.toString(2).split('1').length
  lengths.sort((a,b)=>count(a)-count(b))
  for(const n of lengths){
   const list=initial.delay.filter(i=>essentials.includes(i)||(n&(1<<optional.indexOf(i))))
   if(await test(list))break
  }
 }else{
  for(const i of optional){
   const keep=(saved?.phase||initial).delay.filter(j=>j!==i)
   await test(keep)
  }
  for(const [i,v] of optional.entries())for(const j of optional.slice(i+1)){
   const keep=(saved?.phase||initial).delay.filter(k=>k!==v&&k!==j)
   await test(keep)
  }
 }
 if(!saved)return [tests.size,full,'unchanged']
 const file=where+f.hash+'-'+r.id+'.json'
 fs.writeFileSync(file+'.tmp',JSON.stringify(saved));fs.renameSync(file+'.tmp',file)
 return [tests.size,full,s.cleared.length+' -> '+saved.phase.cleared.length,s.delay.length+' -> '+saved.phase.delay.length]
}
if(isMainThread){
 os.setPriority(0,os.constants.priority.PRIORITY_BELOW_NORMAL)
 fs.mkdirSync(where,{recursive:true})
 const jobs=[]
 for(const f of unique)for(const r of rawRead(f).rows.filter(marks)){
  if(process.argv[2]&&!f.hash.startsWith(process.argv[2]))continue
  const s=solution(f,r)
  if(s.mode!=='phase')continue
  const g=requested(r).filter(x=>x.safe)
  if(g.length===s.cleared.length&&s.delay.every(i=>g.some(k=>k.first===i)))continue
  if(fs.existsSync(where+f.hash+'-'+r.id+'.json'))continue
  jobs.push({f,r,s})
 }
 jobs.sort((a,b)=>a.s.remaining-b.s.remaining)
 console.log('Optimizing',jobs.length)
 await Promise.all(range(Math.min(4,jobs.length)).map(()=>new Promise((resolve,reject)=>{
  const w=new Worker(new URL(import.meta.url))
  const go=()=>jobs.length?w.postMessage(jobs.pop()):w.terminate().then(resolve)
  w.on('message',r=>{console.log(...r);go()});w.on('error',reject);go()
 })))
}else{
 globalThis.scheduler={yield:async()=>{}}
 parentPort.on('message',async job=>parentPort.postMessage([job.f.hash.slice(0,10),job.r.id,...await trim(job)]))
}
