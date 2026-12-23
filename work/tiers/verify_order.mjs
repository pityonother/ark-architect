// Re-open serialized records and snapshots, not the cached solver objects.
import fs from 'node:fs'
import assert from 'node:assert/strict'
import os from 'node:os'
import {parentPort,Worker,isMainThread} from 'node:worker_threads'
import {cat,unique,hash,loadSource,material} from './fleet.mjs'
import {rawRead,solution,marks,dir} from './select_fleet.mjs'
import {checker,plans,staged,modes,assess,requested,validateGraph} from './sequence.mjs'
import {evaluateBuild} from './buildability.js'
import {expandOrder,orderedCopy,phaseArchive} from './order_copy.js'
import {readStages} from '../terrain/assembly.js'
import {parseTemplate,stringifyTemplate} from '../exchange/exchange.js'
import {unzipSync,strFromU8} from 'fflate'
const okDir=dir+'validated/'
async function verify([f,r,p]){
 const src=loadSource(f),{text}=material(src,r.target)
 assert.equal(hash(text),p.before)
 const t=parseTemplate(text)
 const a=await evaluateBuild(cat,t.entries),all=modes(r),base=plans(t.entries,a,all),check=checker(t.entries)
 const original=Object.fromEntries(all.map(k=>[k,check(base[k])]))
 for(const g of requested(r))for(const k of g.paths)assert.ok(original[k].hits.has(g.id))
 let rows
 if(p.mode==='full'){
  const ids=expandOrder(f.n,p.edits)
  const output=stringifyTemplate(orderedCopy(t,ids)),copy=parseTemplate(output)
  assert.equal(hash(output),p.sha)
  const inv=[];ids.forEach((v,i)=>inv[v]=i)
  assert.equal(stringifyTemplate(orderedCopy(copy,inv)),text)
  const b=await evaluateBuild(cat,copy.entries)
  assert.ok(validateGraph(a,b,ids))
  rows=plans(copy.entries,b,all,ids)
 }else{
  const bytes=phaseArchive(t,p.delay,p.anchors,p.pending,p.frontEdits)
  const data=unzipSync(bytes),report=JSON.parse(strFromU8(data['alignment.json']))
  const counts=report.stages.map(s=>parseTemplate(strFromU8(data[s.filename])).entries.length)
  assert.equal(counts.length,2)
  assert.equal(counts[0]+counts[1],f.n)
  assert.equal(counts[1],p.delay.length)
  assert.ok(counts.every(x=>x>0&&x<=2000))
  const doc=readStages(bytes).t
  assert.equal(stringifyTemplate(doc),text)
  const order=p.frontEdits?expandOrder(f.n,p.frontEdits):null
  assert.deepEqual(report.stages[0].ids,(order||t.entries.map((x,i)=>i)).filter(i=>!p.delay.includes(i)))
  assert.deepEqual(report.stages[1].ids,p.delay)
  const actual=await staged(doc,p.delay,all,base,a,true,order)
  assert.ok(actual?.rows,'Recheck did not yield complete stage plans')
  assert.deepEqual(actual.anchors,p.anchors)
  assert.equal(actual.anchors.length,p.delay.length)
  assert.equal(new Set(actual.anchors.map(x=>x.i)).size,p.delay.length)
  rows=actual.rows
 }
 const proof=assess(all,rows,original,check)
 assert.ok(proof)
 for(const k of all){
  for(const name of ['before','after','batches','pending','unknown'])assert.equal(proof[k][name],p.proof[k][name])
  assert.deepEqual(proof[k].removed.slice().sort(),p.proof[k].removed.slice().sort())
  for(const id of proof[k].removed){
   const [first,last]=id.split('>').map(Number)
   assert.ok(rows[k][first].phase>0&&rows[k][last].phase>0)
  }
 }
 assert.ok(p.cleared.length)
 for(const goal of requested(r))if(p.cleared.includes(goal.id))for(const k of goal.paths)assert.ok(proof[k].removed.includes(goal.id))
 return {version:hash(JSON.stringify(p)),sha:r.sha,n:f.n,proof,green:f.green}
}
if(isMainThread){
 os.setPriority(0,os.constants.priority.PRIORITY_BELOW_NORMAL)
 fs.mkdirSync(okDir,{recursive:true})
 const jobs=[]
 let expected=0
 for(const f of unique)for(const r of rawRead(f).rows.filter(marks)){
  const s=solution(f,r)
  if(s.mode==='review')continue
  const p={...s,before:r.sha},path=okDir+f.hash+'-'+r.id+'.json'
  expected++
  if(!process.env.VALIDATE_AGAIN&&fs.existsSync(path)&&JSON.parse(fs.readFileSync(path)).version===hash(JSON.stringify(p)))continue
  jobs.push([f,r,p])
 }
 let done=0,errors=0
 console.log('Corrections',expected,'need verification',jobs.length)
 await Promise.all(Array.from({length:5},()=>new Promise((resolve,reject)=>{
  const w=new Worker(new URL(import.meta.url))
  w.on('error',reject)
  const next=()=>{if(jobs.length)w.postMessage(jobs.pop());else w.terminate().then(resolve)}
  w.on('message',x=>{
   if(x.error){console.log(x.hash,x.id,x.error);errors++}
   if(++done%10===0)console.log(done,errors)
   next()
  })
  next()
 })))
 console.log('Readback',done,'errors',errors)
 assert.equal(errors,0)
}else{
 globalThis.scheduler={yield:async()=>{}}
 parentPort.on('message',async x=>{
  const [f,r]=x
  try{
   const record=await verify(x),p=okDir+f.hash+'-'+r.id+'.json'
   fs.writeFileSync(p+'.tmp',JSON.stringify(record));fs.renameSync(p+'.tmp',p)
   parentPort.postMessage({status:true})
  }catch(e){parentPort.postMessage({error:e.stack,hash:f.hash,id:r.id})}
 })
}
