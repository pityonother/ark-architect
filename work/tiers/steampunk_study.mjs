/** Compare untouched Wikily #212 with the two exact material exports. */
import fs from 'node:fs'
import zlib from 'node:zlib'
import {createHash} from 'node:crypto'
import assert from 'node:assert/strict'
import {fileURLToPath} from 'node:url'
import {parseTemplate,stringifyTemplate,subsetTemplate} from '../exchange/exchange.js'
import {baseTemplate} from '../exchange/base.js'
import {makeCatalog,planUpgrade,verifyUpgrade,serialize,ids} from './convert.js'
import {compareBuild,proofSize} from './buildability.js'
import {verifyStage} from './stage.js'
import {bitCounts,reportCSV,stepsCSV} from './review_text.js'
import {asCSV} from '../order/simulate.js'
process.chdir(fileURLToPath(new URL('../',import.meta.url)))
const read=f=>JSON.parse(fs.readFileSync(f))
const out='../outputs/Lookout-Materials/Steampunk-212/',proof='output/compat/'
const cat=read('snap/catalog.json'),index=makeCatalog(cat,read('mesh/meshes.json'))
cat.collision=read('collision/shapes.json')
const meta=read(proof+'devkit-verified.json')
const work=read('wikily/cache/library.json').items.find(w=>w.id==='212'),h=work.files[0].hash
const raw=zlib.gunzipSync(fs.readFileSync('wikily/cache/gzip/'+h+'.gz'))
const hash=x=>createHash('sha256').update(x).digest('hex')
assert.equal(hash(raw),h)
const original=baseTemplate(parseTemplate(raw.toString('utf8')))
const label=k=>cat.classes[k].zh
const summary={id:'212',hash:h,filesCompared:proofSize,dllSHA256:meta.sha256,checks:Object.keys(meta.checks).length,items:{}}
for(const target of ['金属','泰克']){
 const plan=planUpgrade(original,index,{target}),id=ids[target],key='Steampunk-212-'+id
 const contents=serialize(original,plan,index),doc=parseTemplate(contents)
 verifyUpgrade(original,doc,plan,index)
 assert.deepEqual(doc,parseTemplate(fs.readFileSync(out+key+'.json','utf8')))
 assert.equal(doc.entries.length,615);assert.equal(plan.swaps.size,607)
 const r=await compareBuild(cat,original.entries,doc.entries)
 const seen=new Set(r.pairs.flatMap(p=>[doc.entries[p.i].structure,doc.entries[p.j].structure]))
 const profiles={}
 for(const k of seen){
  const rec=meta.profiles.classes[k]
  assert(rec.every(x=>x.trace==='CTF_UseSimpleAsComplex'&&x.enabled==='QueryAndPhysics'&&x.profile==='BlockAllDynamic'))
  profiles[k]=rec.map(x=>x.mesh)
 }
 assert(!r.limited&&!r.scan.unknown)
 assert.equal(r.pairs.length,id==='Metal'?18:2)
 assert.equal(r.scan.oldHits,r.scan.hits.length)
 assert.equal(r.scan.oldHits,20)
 assert.deepEqual(r.scan.outside,[])
 assert.deepEqual(r.scenarios.newOnly.pending,[])
 assert.deepEqual(r.scenarios.probes.pending,id==='Metal'?[337]:[])
 assert.deepEqual(r.scenarios.file.pending,r.scenarios.probes.pending)
 for(const a of Object.values(r.changes))assert.equal(a.length,0)
 const tally=bitCounts(r)
 const variant={target,hash:hash(contents),profiles,tally,changes:r.changes,checked:r.scan.tested,hits:r.scan.hits.length,
  originalHits:r.scan.oldHits,added:r.delta.added.length,removed:r.delta.removed.length,
  byScenario:Object.fromEntries(Object.entries(r.scenarios).map(([k,p])=>[k,{pending:p.pending,batches:p.batches.length}])),
  rows:r.pairs}
 fs.writeFileSync(out+key+'-Review.csv',reportCSV(r,doc,label))
 fs.writeFileSync(out+key+'-Order.csv',asCSV(r.after.plan,doc.entries,label))
 if(id==='Metal'){
  const phase=await verifyStage(cat,doc,r)
  assert.deepEqual(phase.delay,[336]);assert.deepEqual(phase.steps.map(s=>s.j),[243])
  const main=parseTemplate(phase.text)
  assert.equal(phase.text,stringifyTemplate(subsetTemplate(doc,phase.kept)))
  assert.equal(main.entries.length,614)
  for(const [j,e] of main.entries.entries())assert.deepEqual(e,doc.entries[j+(j>=336?1:0)])
  fs.writeFileSync(out+key+'-Body-614.json',phase.text)
  fs.writeFileSync(out+key+'-Finish.csv',stepsCSV(phase,doc,label))
  variant.phase={hash:hash(phase.text),steps:phase.steps,mainBatches:phase.plan.batches.length,finish:phase.rest.batches}
 }
 console.log(id,'body pairs',r.delta.before.issues.length,r.delta.now.issues.length,'witnesses',tally.watched,'probes',r.scan.tested,r.scan.oldHits,'direct',r.scenarios.probes.pending)
 summary.items[id]=variant
}
fs.writeFileSync(proof+'steampunk.json',JSON.stringify(summary,null,2))
console.log('Pair table, actual exported templates, schedules and phased construction verified')
