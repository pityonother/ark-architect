// Extend a second stage when the source contains dependent railings or other
// conditional links. All retained and deferred instances keep their original ID.
import fs from 'node:fs'
import os from 'node:os'
import {unique,cat,loadSource,material} from './fleet.mjs'
import {marks,dir,rawRead,solution} from './select_fleet.mjs'
import {staged,checker,plans,modes,assess,requested,resolved,arrangements} from './sequence.mjs'
import {compactOrder,phaseArchive} from './order_copy.js'
import {isProtected} from '../exchange/base.js'
import {evaluateBuild} from './buildability.js'
globalThis.scheduler={yield:async()=>{}}
os.setPriority(0,os.constants.priority.PRIORITY_BELOW_NORMAL)
fs.mkdirSync(dir+'chains',{recursive:true})
const score=v=>v.reduce((z,g)=>z+(g.paths.includes('main')?100000:g.paths.includes('saved')?100:1),0)
const uniq=a=>[...new Set(a)].sort((x,y)=>x-y)
for(const f of unique){
 const data=rawRead(f)
 for(const r of data.rows.filter(marks)){
  const dst=dir+'chains/'+f.hash+'-'+r.id+'.json'
  const was=solution(f,r),goals=requested(r).filter(x=>x.safe)
  if(!was.remaining||!goals.some(g=>!was.cleared?.includes(g.id))||r.truncated||data.opaque||f.n>2000)continue
  if(process.argv[2]&&!f.hash.startsWith(process.argv[2]))continue
  const t=material(loadSource(f),r.target).copy,e=t.entries,all=modes(r),a=await evaluateBuild(cat,e)
  const base=plans(e,a,all),check=checker(e),orig=Object.fromEntries(all.map(k=>[k,check(base[k])]))
  let best=score(goals.filter(g=>was.cleared?.includes(g.id))),option=null
  const held=uniq(goals.map(g=>g.first))
  const blocked=new Set(e.flatMap((b,i)=>isProtected(b.structure,cat.classes[b.structure])||b.miscEntryData?[i]:[]))
  const seen=new Set(),queue=[],offer=(list,order=null,depth=0)=>{
   const mask=uniq(list),key=mask.join()+'|'+(order?JSON.stringify(compactOrder(order)):'')
   if(!mask.length||seen.has(key)||mask.some(i=>blocked.has(i))||depth>3||mask.length>100)return
   if(score(goals.filter(g=>mask.includes(g.first)))<=best)return
   seen.add(key);queue.push({mask,order,depth})
  }
  offer(held)
  if(held.length<=10)for(const j of held)offer(held.filter(i=>i!==j))
  const max=f.n<800?65:f.n<1500?30:18
  let n=0
  while(queue.length&&n++<max&&best<score(goals)){
   const {mask,order,depth}=queue.shift()
   if(score(goals.filter(g=>mask.includes(g.first)))<=best)continue
   const s=await staged(t,mask,all,base,a,true,order)
   if(!s)continue
   if(s.more){offer(mask.concat(s.more),order,depth+1);continue}
   const remaining=[]
   for(const k of all){
    const now=check(s.rows[k])
    for(const type of ['hits','unknown'])for(const key of now[type]){
     if(orig[k][type].has(key)||!key.includes('>'))continue
     const [first,last]=key.split('>').map(Number)
     if(!remaining.some(p=>p.first===first&&p.last===last))remaining.push({first,last})
    }
   }
   if(remaining.length){
    const other=remaining.map(p=>p.first)
    offer(mask.concat(other),order,depth+1)
    if(depth===0||mask.length===held.length&&!order){
     const pins=new Set([...blocked,...mask])
     const subset=remaining.filter(x=>!mask.includes(x.first)&&!mask.includes(x.last))
     if(subset.length){
      for(const arr of [subset,subset.slice(0,1)])for(const v of arrangements(e,arr,pins))offer(mask,v,depth+1)
     }
    }
    continue
   }
   const possible=resolved(e,goals,s.rows)
   if(score(possible)<=best)continue
   const proof=assess(all,s.rows,orig,check)
   if(!proof)continue
   const frontEdits=order?compactOrder(order):null
   phaseArchive(t,mask,s.anchors,a.plan.pending,frontEdits)
   option={before:r.sha,phase:{proof,cleared:possible.map(v=>v.id),delay:mask,anchors:s.anchors,frontEdits,pending:a.plan.pending}}
   best=score(possible)
  }
  if(option)fs.writeFileSync(dst,JSON.stringify(option))
  console.log(f.hash.slice(0,8),r.id,n,option?.phase.cleared.length??'-',goals.length)
 }
}
