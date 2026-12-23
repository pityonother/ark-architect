// Reproducible offline review per unique author file, with both order models.
// The renderer uses the same modules. Saved reports only contain original IDs.
import fs from 'node:fs'
import {gunzipSync} from 'node:zlib'
import {createHash} from 'node:crypto'
import assert from 'node:assert/strict'
import {baseTemplate,isProtected} from '../exchange/base.js'
import {parseTemplate,stringifyTemplate} from '../exchange/exchange.js'
import {makeCatalog,planUpgrade,upgrade,verifyUpgrade,tiers,ids} from './convert.js'
import {evaluateBuild,compareBuild,scanQueries,probePair} from './buildability.js'
import {simulate} from '../order/simulate.js'

const read=f=>JSON.parse(fs.readFileSync(f))
export const hash=x=>createHash('sha256').update(x).digest('hex')
export const cat=read('snap/catalog.json'),index=makeCatalog(cat,read('mesh/meshes.json'))
cat.collision=read('collision/shapes.json')
export const lib=read('tiers/eligible.json')
export const unique=[...new Map(lib.items.flatMap(w=>w.files.map(f=>[f.hash,f]))).values()]
export function loadSource(f){
 const buf=gunzipSync(fs.readFileSync('wikily/cache/gzip/'+f.hash+'.gz'))
 assert.equal(hash(buf),f.hash)
 const raw=parseTemplate(buf.toString('utf8')),t=baseTemplate(raw)
 assert.equal(raw.entries.length,f.n)
 let green=0
 for(const [i,e] of raw.entries.entries())if(isProtected(e.structure,cat.classes[e.structure])){
  assert.equal(t.entries[i],e);green++
 }
 assert.equal(green,f.green)
 return t
}
export function material(t,target){
 const plan=planUpgrade(t,index,{target})
 const copy=plan.swaps.size?upgrade(t,plan):t
 const text=stringifyTemplate(copy),readBack=parseTemplate(text)
 verifyUpgrade(t,readBack,plan,index)
 assert.equal(stringifyTemplate(readBack),text)
 for(const i of plan.green)assert.equal(JSON.stringify(readBack.entries[i]),JSON.stringify(t.entries[i]))
 return {plan,copy,text}
}
export function kind(h){
 if(h.inherited)return 'old'
 if(h.previousFirst==null||h.prior==='unknown')return 'unsure'
 return 'new'
}
const pass=p=>p.state==='filtered'||p.state==='clear'
export function digest(scan,src,dst,before,after,added){
 const oldSet=new Set(before.pending),newSet=new Set(after.pending)
 const fresh=[],unsure=[],wait=after.pending.filter(i=>!oldSet.has(i))
 let old=0
 for(const hit of scan.hits){
  const {first,last,points,sweeps}=hit
  let type=kind(hit)
  if(hit.previousFirst===last){
   const was=probePair(cat,src[first],src[last],src[before.rows[first].parent])
   type=was.state==='unknown'?'unsure':was.state==='hit'?'old':'new'
  }
  if(type==='old'){old++;continue}
  const rev=probePair(cat,dst[first],dst[last],dst[after.rows[first].parent])
  const key=Math.max(first,last)+'-'+Math.min(first,last)
  const row={first,last,points,sweeps,earlier:after.rows[first].phase,later:after.rows[last].phase,
    reverse:rev.state,reason:rev.reason,prior:hit.prior,priorReason:hit.priorReason,
    sensitive:pass(rev),static:added.has(key),uncertain:hit.uncertain||!!(rev.dynamicFloor||rev.uncertainSnap||rev.uncertainComponent),
    sameOrder:hit.previousFirst===first}
  if(type==='unsure')unsure.push(row)
  else fresh.push(row)
 }
 return {batches:after.batches.length,pending:after.pending.length,basePending:before.pending.length,
  wait,waitingReasons:wait.map(i=>after.rows[i].reason),restored:before.pending.filter(i=>!newSet.has(i)),fresh,unsure,old,
  tested:scan.tested,unknown:scan.unknown,missing:scan.missing,truncated:scan.limited,assumed:after.assumptions}
}
export function summarizePlan(p){
 return {batches:p.batches.length,pending:p.pending.length,assumed:p.assumptions,
   reasons:p.pending.reduce((a,i)=>{const k=p.rows[i].reason.split(' #')[0];a[k]=(a[k]||0)+1;return a},{})}
}
export async function runOne(f,targets=tiers){
 const t=loadSource(f),src=t.entries,before=await evaluateBuild(cat,src)
 const record={hash:f.hash,n:f.n,green:f.green,overrides:t.snapOverrides?.length||0,base:summarizePlan(before.plan),saved:summarizePlan(before.file),
  opaque:!!t.miscData||src.some(e=>!!e.miscEntryData),static:before.collisions.issues.length,rows:[]}
 const bottom=before.plan.pending.length&&before.support.some(s=>s.kind==='pillar'&&s.state==='conditional')?simulate(cat,src,before,{pillars:'bottom'}):null
 if(bottom)record.ground=summarizePlan(bottom)
 for(const target of targets){
  const {plan,copy,text}=material(t,target),dst=copy.entries
  const r=await compareBuild(cat,src,dst,{before}),a=r.after,d=r.delta
  assert.equal(r.before,before)
  assert.equal(plan.green.size,f.green)
  const keys=new Set(d.added.map(h=>h.i+'-'+h.j))
  const main=digest(r.scan,src,dst,before.plan,a.plan,keys)
  const alternate=async(prev,next)=>digest(await scanQueries(cat,src,dst,{plan:prev,file:prev},{plan:next,file:next},d),src,dst,prev,next,keys)
  const saved=await alternate(before.file,a.file)
  const ground=bottom?await alternate(bottom,simulate(cat,dst,a,{pillars:'bottom'})):null
  const c=r.changes
  const risk=p=>p.pending.filter(i=>!a.plan.pending.includes(i))
  const row={id:ids[target],target,swaps:plan.swaps.size,same:plan.same,skipped:plan.skipped,sha:hash(text),
   add:d.added.length,removed:d.removed.length,static:a.collisions.issues.length,uninspected:d.added.length-r.pairs.length,
   missing:a.collisions.unknown.length,truncated:!!(a.collisions.truncated||before.collisions.truncated||d.added.length>r.pairs.length),
   unknown:c.unknown.length,baseUnknown:before.support.filter(s=>s.state==='unknown').length,
   support:c.support,link:c.links,pose:c.snaps,degraded:c.degraded,
   changes:{phase:c.phase.length,order:c.order.length,parent:c.parent.length,root:c.root.length},
   types:{},priorWait:risk(r.scenarios.probes),main,saved,ground}
  for(const pair of r.pairs)row.types[pair.rank]=(row.types[pair.rank]||0)+1
  assert.equal(row.static,record.static+row.add-row.removed)
  if(!plan.swaps.size){
   assert.equal(row.add+main.fresh.length+saved.fresh.length+main.wait.length+saved.wait.length,0)
  }
  record.rows.push(row)
 }
 return record
}
