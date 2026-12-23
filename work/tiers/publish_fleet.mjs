import fs from 'node:fs'
import os from 'node:os'
import assert from 'node:assert/strict'
import {Worker,isMainThread,parentPort} from 'node:worker_threads'
import {deflateRawSync,inflateRawSync} from 'node:zlib'
import {loadSource,material,unique,hash} from './fleet.mjs'
import {parseTemplate,stringifyTemplate} from '../exchange/exchange.js'
import {readStages} from '../terrain/assembly.js'
import {expandOrder,orderedCopy} from './order_copy.js'
import {extraName,publishPlan} from './fleet_export.js'
const dir='output/fleet/'
const stock=dir+'stocks/'
function write(f,rows,sig){
 const original=loadSource(f)
 let pos=0,files={}
 const data=[]
 for(const r of rows){
  const {text,plan}=material(original,r.target)
  assert.equal(hash(text),r.sha);assert.equal(plan.green.size,f.green);assert.equal(plan.swaps.size,r.swaps)
  const v=publishPlan(text,r),buf=Buffer.from(v),z=typeof v!=='string'
  const payload=z?buf:deflateRawSync(buf,{level:6})
  const doc=z?readStages(buf).t:parseTemplate(inflateRawSync(payload).toString('utf-8'))
  const fix=r.fix
  let restored=doc
  if(fix?.mode==='full'){
   assert.equal(hash(buf),fix.sha)
   const inverse=[]
   expandOrder(f.n,fix.edits).forEach((j,i)=>inverse[j]=i)
   restored=orderedCopy(doc,inverse)
  }
  assert.equal(stringifyTemplate(restored),text)
  for(const i of plan.green)assert.equal(JSON.stringify(restored.entries[i]),JSON.stringify(original.entries[i]))
  files[r.id]={pos,len:payload.length,bytes:buf.length,sha:hash(buf),suffix:extraName(r),z}
  data.push(payload);pos+=payload.length
 }
 const base=stock+f.hash
 const bin=Buffer.concat(data)
 fs.writeFileSync(base+'.bin.tmp',bin);fs.renameSync(base+'.bin.tmp',base+'.bin')
 fs.writeFileSync(base+'.json.tmp',JSON.stringify({files,sig,sha:hash(bin)}));fs.renameSync(base+'.json.tmp',base+'.json')
 return pos
}
if(isMainThread){
 os.setPriority(0,os.constants.priority.PRIORITY_BELOW_NORMAL)
 fs.mkdirSync(stock,{recursive:true})
 const db=JSON.parse(fs.readFileSync('tiers/fleet-index.json'))
 const signature=hash(['tiers/fleet_export.js','tiers/order_copy.js','tiers/publish_fleet.mjs','terrain/assembly.js'].map(f=>hash(fs.readFileSync(f))).join('|'))
 const jobs=[]
 let size=0,errors=0,done=0
 for(const f of unique){
  const rows=db.files[f.hash].rows,sig=hash(signature+JSON.stringify(rows)),base=stock+f.hash
  try{
   const o=JSON.parse(fs.readFileSync(base+'.json'))
   if(sig===o.sig&&o.sha===hash(fs.readFileSync(base+'.bin'))){size+=fs.statSync(base+'.bin').size;continue}
  }catch{}
  jobs.push([f,rows,sig])
 }
 const count=jobs.length
 jobs.sort((a,b)=>a[0].n-b[0].n)
 console.log('Build',count,'sources',new Date().toISOString())
 await Promise.all(Array.from({length:Math.min(6,jobs.length)},()=>new Promise((resolve,reject)=>{
  const w=new Worker(new URL(import.meta.url))
  w.on('error',reject)
  const next=()=>{if(jobs.length)w.postMessage(jobs.pop());else w.terminate().then(resolve)}
  w.on('message',m=>{
   if(m.error){console.error(m.hash,m.error);errors++}
   else size+=m.size
   if(++done%200===0)console.log(done,count,'bytes',size,'errors',errors)
   next()
  });next()
 })))
 assert.equal(errors,0)
 fs.writeFileSync(dir+'published.json',JSON.stringify({signature,sources:unique.length,size,manifest:hash(fs.readFileSync('tiers/fleet-index.json'))}))
 console.log('Published',unique.length*6,'variants',size,'bytes')
}else parentPort.on('message',job=>{
 try{parentPort.postMessage({size:write(...job)})}catch(e){parentPort.postMessage({hash:job[0].hash,error:e.stack})}
})
