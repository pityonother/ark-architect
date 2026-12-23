// Run from work/. No browser, DevKit or game writes.
import fs from 'node:fs'
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {gunzipSync} from 'node:zlib'
import {parseTemplate,stringifyTemplate,checkTemplate} from '../exchange/exchange.js'
import {isProtected,baseTemplate} from '../exchange/base.js'
import {passages} from './access.mjs'
import {evaluateBuild,scanQueries} from '../tiers/buildability.js'
import {profile,inspect,groundOptions} from '../terrain/probe.js'
import {simulated,initialSite} from '../terrain/field.js'
import {validLayers} from '../terrain/assembly.js'
import {asCSV} from '../order/simulate.js'
globalThis.scheduler={yield:async()=>{}}
const out='../outputs/Tideworks/',cache='output/design/',read=f=>JSON.parse(fs.readFileSync(f))
const {t:raw,project,report,variants,items,dependencies}=read(cache+'candidate.json')
const t=parseTemplate(raw),entries=t.entries,N=entries.length,rows=entries.map((e,i)=>i)
const cat=read('snap/catalog.json'),models=read('mesh/meshes.json'),ref=read(cache+'references.json')
cat.collision=read('collision/shapes.json')
assert.equal(N,275)
assert.deepEqual(checkTemplate(t,new Set(Object.keys(cat.classes))),{errors:[],warnings:[]})
assert.equal(stringifyTemplate(t),raw);assert.equal(project.templateText,raw)
assert.deepEqual(baseTemplate(t),t);assert.deepEqual(project.locked,[])
assert.equal(entries.filter(e=>isProtected(e.structure,cat.classes[e.structure])).length,45)
assert.equal(entries.filter(e=>models[e.structure]?.vertices).length,N)
const layers=validLayers(project.survey.layers,N)
assert.equal(layers.length,10);assert.deepEqual(layers,project.survey.layers)
assert.deepEqual(layers.flatMap(g=>g.ids).sort((a,b)=>a-b),rows)
const site=initialSite(),survey=inspect(profile(cat,entries),simulated(site),site)
assert.equal(survey.valid.length,63);assert.equal(survey.n,63)
assert.equal(survey.failures.length+survey.missing+survey.terrainHits.length+survey.split.length,0)
const a=await evaluateBuild(cat,entries,groundOptions(survey))
const posts=survey.attention.map(x=>{
 const i=x.row.i,s=a.support[i].state
 assert.ok(!x.row.required&&x.row.kind==='pillar'&&['pillar','linked'].includes(s))
 return {i,via:a.plan.rows[i].parent,root:a.plan.rows[i].root,support:s}
})
assert.equal(a.collisions.issues.length+a.collisions.unknown.length,0);assert.ok(!a.collisions.truncated)
assert.equal(a.collisions.checked,N)
assert.deepEqual(dependencies[0],-1);assert.equal(dependencies.length,N)
for(const i of rows){
 const piece=i<report.structural
 assert.ok(['linked','foundation','pillar','exempt'].includes(a.support[i].state))
 assert.equal(a.snaps[i].diagnostic.state,piece?'matched':'free')
 if(!piece)continue
 assert.equal(a.snaps[i].state,'exact')
 if(i)assert.ok(dependencies[i]>=0&&dependencies[i]<i&&a.parents[i].includes(dependencies[i]),'Lost source relation '+i)
}
const plans={}
for(const [name,plan] of Object.entries({presort:a.plan,sourceOrder:a.file})){
 assert.equal(plan.pending.length,0)
 assert.equal(plan.batches.length,55)
 assert.deepEqual(plan.batches.flat().sort((a,b)=>a-b),rows)
 for(const row of plan.rows)if(row.parent>=0)assert.ok(plan.rows[row.parent].phase<row.phase)
 for(const {i,floor} of items)assert.ok(plan.rows[floor].phase<plan.rows[i].phase)
 const test=await scanQueries(cat,entries,entries,{plan},{plan},{added:[]},undefined,undefined,true)
 assert.equal(test.hits.length+test.missing+test.unknown,0);assert.ok(!test.limited)
 plans[name]={count:N,pending:0,batches:plan.batches.length,broadPhaseCandidates:test.tested,hits:0,unknown:0,missing:0,truncated:false,earlyEquipment:0}
}
const available=new Set()
const clearance=passages(cat,models,entries,items,60,210,(up,cells)=>{if(!up)for(const p of cells.keys())available.add(p)})
const spots=Object.fromEntries(clearance.run[0].reached.map(p=>[p.name,[p.spot.x,p.spot.y]]))
spots['右门外']=[600,900]
assert.deepEqual(clearance.run.map(x=>x.reached.length),[9,3])
assert.equal(variants.valid,144)
assert.equal(variants.chosen.score,Math.min(...variants.ranking.map(r=>r.score)))
let score=0
for(const path of variants.routes){
 let sum=0
 for(const [i,leg] of path.legs.entries()){
  const line=leg.path
  assert.deepEqual(line[0],spots[path.stops[i]]);assert.deepEqual(line.at(-1),spots[path.stops[i+1]])
  let cm=0
  for(let k=1;k<line.length;k++){
   const [x,y]=line[k-1],[X,Y]=line[k]
   assert.ok(x===X||y===Y)
   const span=Math.abs(X-x)+Math.abs(Y-y);assert.equal(span%15,0)
   for(let j=0;j<=span;j+=15)assert.ok(available.has((x+Math.sign(X-x)*j)+'/'+(y+Math.sign(Y-y)*j)))
   cm+=span
  }
  assert.equal(cm,leg.cm);sum+=cm
 }
 assert.equal(path.cm,sum);score+=sum
}
assert.equal(score,variants.chosen.score)
const shell=fs.readFileSync(out+'Open-Tideworks.html','utf8')
const b64=shell.match(/id="materialSeed">([^<]+)/)[1]
const seed=JSON.parse(gunzipSync(Buffer.from(b64,'base64')))
assert.equal(seed.text,raw);assert.deepEqual(seed.survey,project.survey)
const save=(file,data)=>fs.writeFileSync(out+file,data)
const digest=data=>createHash('sha256').update(data).digest('hex')
const checks={
 scope:'本机工坊离线推演。关卡、服务器和游戏内自动建造均未测试。仅对这版未修改的模板有效。',
 hammerSHA256:digest(raw),report,
 sample:{pveFiles:ref.pve,minimum:ref.minimum,maximum:ref.maximum,withFabricator:ref.refs.StorageBox_Fabricator.files,withBoth:ref.groups.craft},
 simulatedFlat:{terrain:'flat',offset:0,grounded:survey.valid.length,failed:0,intrusions:0,directPostNotRequired:posts,...plans},
 clearance:{assumption:'门扇已开，按 120 × 210 cm 净空、15 cm 正交网格估算。设备操作侧取局部 -X，不模拟玩家、坐骑、门扇与交互距离。',...clearance},
 comparison:{assumption:'24 种设备位置，每种对应 6 种柜子分工。存货、制作、出发、制药各一次，按总路程排序。厘米制。',...variants},
 equipment:items.map(p=>({...p,heightExamples:ref.refs[p.key].heights[p.h?'Ceiling_Tek':'Floor_Tek'][p.dz].examples}))
}
save('Tideworks.arkwork',JSON.stringify(project))
save('Tideworks.json',raw)
save('Checks.json',JSON.stringify(checks,null,2))
save('Construction.csv',asCSV(a.plan,entries,p=>cat.classes[p]?.zh||p))
for(const [file,name] of [['studio','Preview'],['night','Night'],['lower','Floor'],['upper','Upper']])fs.copyFileSync(cache+file+'.png',out+name+'.png')
assert.equal(digest(fs.readFileSync(out+'Tideworks.json')),checks.hammerSHA256)
assert.deepEqual(read(out+'Tideworks.arkwork'),project)
assert.equal(read(out+'Checks.json').comparison.chosen.score,score)
console.log(JSON.stringify({components:N,posts:posts.length,routes:variants.routes.length,layers:layers.length,score,plans,hammerSHA256:checks.hammerSHA256}))
