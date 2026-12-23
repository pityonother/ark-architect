// Resume per author hash with a versioned dependency signature. Start from work/.
import fs from 'node:fs'
import os from 'node:os'
import {Worker,isMainThread,parentPort,workerData} from 'node:worker_threads'
import {gzipSync,gunzipSync} from 'node:zlib'
import {runOne,unique,hash,lib} from './fleet.mjs'
import assert from 'node:assert/strict'
const dir='output/fleet',files=dir+'/raw'
const inputs=['tiers/fleet.mjs','tiers/convert.js','tiers/buildability.js','tiers/placement.js','tiers/placement.json','tiers/relative.js','tiers/eligible.json','tiers/witnesses.json','order/simulate.js','order/analyze.js','order/plan.js','snap/solve.js','snap/diagnostics.js','snap/audit.js','snap/catalog.json','collision/collision.js','collision/shapes.json','mesh/meshes.json','support/support.js','exchange/exchange.js','exchange/base.js']
const signature=()=>hash(inputs.map(f=>f+' '+hash(fs.readFileSync(f))).join('\n'))
const path=h=>files+'/'+h+'.json.gz'
const save=(file,buf)=>{fs.writeFileSync(file+'.tmp',buf);fs.renameSync(file+'.tmp',file)}
if(!isMainThread){
 globalThis.scheduler={yield:async()=>{}}
 parentPort.on('message',async f=>{
  try{
   const result=await runOne(f)
   result.version=workerData.version
   save(path(f.hash),gzipSync(JSON.stringify(result),{level:4}))
   parentPort.postMessage({done:f.hash,n:f.n,alerts:result.rows.filter(x=>x.main.fresh.length||x.saved.fresh.length||x.main.wait.length||x.saved.wait.length||x.degraded.length).length})
  }catch(e){parentPort.postMessage({error:e.stack,hash:f.hash})}
 })
}else{
 os.setPriority(0,os.constants.priority.PRIORITY_BELOW_NORMAL)
 fs.mkdirSync(files,{recursive:true})
 const version=signature(),start=Date.now()
 const all=unique.slice().sort((a,b)=>b.n-a.n),jobs=[]
 assert.equal(all.length,lib.stats.read)
 let finished=0,count=0,alerts=0,skipped=0,stopped=0,started=0
 const errors=[]
 for(const f of all){
  let data
  try{data=JSON.parse(gunzipSync(fs.readFileSync(path(f.hash))))}catch{}
  if(data?.version===version&&data?.hash===f.hash&&data?.n===f.n&&data?.rows?.length===6){
   finished++;count+=f.n;skipped++;continue
  }
  jobs.push(f)
 }
 const concurrency=Math.min(Math.max(Number(process.argv[2]||6),1),10),log=()=>{
  const elapsed=Math.round((Date.now()-start)/1000),row={version,elapsed,finished,skipped,total:all.length,entries:count,allEntries:lib.stats.entries,runs:finished*6,alerts,errors}
  save(dir+'/progress.json',JSON.stringify(row))
  console.log(new Date().toISOString(),elapsed,finished, '/',all.length, 'entries',count,'runs',finished*6,'alerts',alerts,'errors',errors.length)
 }
 log()
 const timer=setInterval(log,30000)
 function spawn(){
  const w=new Worker(new URL(import.meta.url),{workerData:{version}})
  const task=()=>{
   if(started<jobs.length)w.postMessage(jobs[started++])
   else w.terminate()
  }
  w.on('message',msg=>{
   if(msg.error){errors.push(msg);console.error(JSON.stringify(msg))}
   else{finished++;count+=msg.n;alerts+=msg.alerts}
   if(finished%20===0||finished<10||msg.error)log()
   task()
  })
  w.on('exit',()=>{
   if(++stopped===concurrency){
    clearInterval(timer);log()
    assert.equal(signature(),version)
    assert.equal(errors.length,0)
    assert.equal(finished,all.length)
    assert.equal(count,lib.stats.entries)
   }
  })
  task()
 }
 for(let i=0;i<concurrency;i++)spawn()
}
