import fs from 'node:fs'
import os from 'node:os'
import {gunzipSync} from 'node:zlib'
import {Worker,isMainThread,parentPort,workerData} from 'node:worker_threads'
import assert from 'node:assert/strict'
import {hash,unique,loadSource,material} from './fleet.mjs'
import {search} from './sequence.mjs'
const root='output/fleet/',out=root+'decisions/'
const raw=f=>root+'raw/'+f.hash+'.json.gz'
const file=(f,r)=>out+f.hash+'-'+r.id+'.json'
const current=JSON.parse(fs.readFileSync(root+'progress.json'))
const sig=hash(current.version+['order_copy.js','sequence.mjs'].map(p=>hash(fs.readFileSync('tiers/'+p))).join())
const willing=r=>r.degraded.length||[r.main,r.saved,r.ground].some(v=>v&&(v.fresh.length||v.wait.length))
if(isMainThread){
 os.setPriority(0,os.constants.priority.PRIORITY_BELOW_NORMAL)
 fs.mkdirSync(out,{recursive:true})
 const jobs=[],errors=[]
 let count=0,total=0
 for(const f of unique.slice().sort((a,b)=>b.n-a.n)){
  if(!fs.existsSync(raw(f)))continue
  const o=JSON.parse(gunzipSync(fs.readFileSync(raw(f))))
  if(o.version!==current.version)continue
  count++
  for(const r of o.rows.filter(willing)){
   total++
   const path=file(f,r)
   if(fs.existsSync(path)){
    const old=JSON.parse(fs.readFileSync(path))
    if(old.sig===sig&&old.sha===r.sha)continue
   }
   jobs.push([f,r])
  }
 }
 const size=Number(process.argv[2]||2)
 console.log('Read',count,'requests',total,'jobs',jobs.length,sig)
 let done=0
 await Promise.all(range(size).map(async()=>new Promise((resolve,reject)=>{
  const w=new Worker(new URL(import.meta.url),{workerData:{sig}})
  w.on('error',reject)
  const next=()=>{if(jobs.length)w.postMessage(jobs.shift());else w.terminate().then(resolve)}
  w.on('message',x=>{if(x.error)errors.push(x);console.log(++done,x.time,x.id,x.material,x.kind,x.solved,x.left,x.error||'');next()})
  next()
 })))
 console.log('Done',done,'errors',errors.length)
 assert.equal(errors.length,0)
 function range(n){return [...Array(n).keys()]}
}else{
 globalThis.scheduler={yield:async()=>{}}
 parentPort.on('message',async ([f,r])=>{
  const meta={id:f.hash.slice(0,8),material:r.id},start=Date.now()
  try{
   const {copy,text}=material(loadSource(f),r.target)
   assert.equal(hash(text),r.sha)
   const record=await search(copy,r)
   record.sig=workerData.sig
   const dst=file(f,r)
   fs.writeFileSync(dst+'.part',JSON.stringify(record))
   fs.renameSync(dst+'.part',dst)
   parentPort.postMessage({...meta,time:Date.now()-start,kind:record.outcome,solved:(record.phase||record.full)?.cleared?.length||0,left:(record.left||record.goals).length})
  }catch(e){parentPort.postMessage({...meta,error:e.stack})}
 })
}
