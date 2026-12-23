// End-to-end validation from the original Wikily JSON and the local atlas.
// The pose and layer metadata live outside all template-hammer JSON files.
import fs from 'node:fs'
import path from 'node:path'
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {unzipSync,strFromU8} from 'fflate'
import {HERE,combine,cases,world,catalog as c,atlas,run,scene,read,original} from './fixtures.mjs'
import {initialSite,areas,gps,onMap,simulated} from './field.js'
import {inspect,profile,landingCSV,reasons,coversMargin} from './probe.js'
import {sensitivity} from './section.js'
import {refine} from './refine.js'
import {siteCSV} from './obstacles.js'
import {adapt} from './adapt.js'
import {layerIndices,readStages,stageZip} from './assembly.js'
import {search,intensify} from './search.js'
import {stringifyTemplate,parseTemplate,checkTemplate,makeEntry} from '../exchange/exchange.js'
import {asCSV} from '../order/simulate.js'
import {checkCollisions} from '../collision/collision.js'
import {solve} from '../snap/solve.js'

const folder=path.resolve(HERE,'../../outputs/GTP-Genesis')
fs.mkdirSync(folder,{recursive:true})
const {t,layers}=combine()
const src=stringifyTemplate(t),authored=original(0),inset=layers[1].ids
const base=profile(c,t.entries,inset)
const f=world('Bog')
const site=name=>({...initialSite(),...cases[name]})
const num=v=>Number.isFinite(v)?+v.toFixed(5):null
const sig=x=>createHash('sha256').update(x).digest('hex')
const named=(file,data)=>{
 fs.writeFileSync(path.join(folder,file),data)
 const result=fs.readFileSync(path.join(folder,file))
 assert.equal(sig(data),sig(result))
 return {file,bytes:result.length,sha256:sig(result)}
}
const label=k=>c.classes[k]?.zh||k.split('.').pop()
function snapshot(q){
 const s=q.site,p=q.profile
 return {shore:q.shore.length,scene:{static:q.scenery?.solid,visual:q.scenery?.hits.filter(g=>g.visual).map(g=>g.name),
   instances:q.instances?.exact,approx:q.instances?.approx,surfaces:q.instances?.ground,affected:q.instances?.affected.size,
   protected:q.instances?[...p.protect].filter(i=>q.instances.affected.has(i)||q.scenery.affected.has(i)):[],truncated:!!(q.instances?.truncated||q.scenery?.truncated)},
  area:s.area,x:s.x,y:s.y,z:s.z,yaw:s.yaw,mode:s.mode,margin:s.margin,
  gps:s.area==='free'?null:gps(atlas.gps,s.x,s.y).map(num),
  entries:p.rows.length,roots:p.roots.length,matched:q.valid.length,passedInset:q.sunk,posts:p.feet.length,footings:p.footings.length,
  groundedFeet:p.feet.filter(v=>q.grounded[v.i]).length,lowDecks:p.decks.length,probes:q.tested.length,
  min:num(q.min),max:num(q.max),spread:num(q.spread),low:num(q.lo),high:num(q.hi),window:num(q.hi-q.lo),
  lowSetBy:q.hintLo,highSetBy:q.hintHi,marginRisk:q.attention.filter(v=>!v.isPost).length,
  failed:q.failures.length,missing:q.missing,terrainHits:q.terrainHits.length,wet:q.wet.length,flooded:q.flooded.length,
  markerDistance:num(q.marker?.distance),markerOrigin:num(q.marker?.origin),flags:q.flags,excluded:q.excluded,zoneOrigins:q.zoneHits.size,skin:q.profile.entries.filter(v=>v.skinId).length,
  snapped:q.compared.filter(v=>v.snapped).length,independent:q.compared.filter(v=>v.independent).length,
  divergent:q.split.length,neither:q.bothFailed.length,
  concerns:q.failures.slice(0,18).map(v=>({i:v.row.i,state:reasons[v.state],delta:num(v.delta),surface:num(v.h),gap:num(v.gap),snap:v.snapped,free:v.independent}))}
}
function stress(q){
 const cases=[]
 for(const dx of [-50,0,50])for(const dy of [-50,0,50])for(const da of [-1,0,1])for(const dz of [-10,0,10]){
  const s=q.site,pose={...s,x:s.x+dx,y:s.y+dy,z:s.z+dz,yaw:s.yaw+da}
  const r=inspect(q.profile,f,pose),o=r.instances,v=r.scenery
  cases.push([dx,dy,da,dz,r.valid.length,r.sunk,r.failures.length,+coversMargin(r,pose.z),r.excluded.length,
   v.solid,v.hits.length-v.solid,o.exact,o.approx,o.ground,o.affected.size,[...q.profile.protect].filter(i=>o.affected.has(i)||v.affected.has(i)).length,
   r.wet.length,r.shore.length,r.flooded.length,r.terrainHits.length,+!!(o.truncated||v.truncated)])
 }
 const range=i=>{const a=cases.map(row=>row[i]);return [Math.min(...a),Math.max(...a),a.filter(Boolean).length]}
 const head=['dX','dY','dYaw','dZ','通过的地基','通过的下沉区','高度硬冲突','含余量通过','PVE排除项','固定景物','仅显示网格','资源碰撞形','仅外框','其他地面实例','关联建筑件','下沉区关联件','中心遇水','轮廓遇水','行走面低于水面','其他埋入','未查完']
 return {total:cases.length,wet:range(16),edgeWet:range(17),flooded:range(18),sunk:range(5),failed:range(6),margin:range(7),excluded:range(8),
  fixed:range(9),visual:range(10),interactive:range(11),bounds:range(12),possibleFloor:range(13),affected:range(14),inset:range(15),buried:range(19),truncated:range(20),
  csv:'\uFEFF'+[head,...cases].map(t=>t.join(',')).join('\r\n')}
}
function tolerance(q){
 const v=sensitivity(q.profile,f,q.site,{scene:true})
 return {xy:v.xy,angle:v.angle,z:v.z,pass:v.pass,total:v.count,marginPass:v.marginPass,
  complete:v.covered,common:v.common,lo:num(v.lo),hi:num(v.hi),mean:num(v.goal),
  overlap:v.zone,wetFloor:v.below,frequent:v.risk.slice(0,6)}
}
const texture=read('texture-check.json'),observed=read('verification.json').areas
const study={schema:2,mode:'PVE · 地表',source:'Wikily #452 · GTP HQ 3.0',gameTest:false,
 originals:[0,1].map(i=>({num:original(i).entries.length,sha256:sig(fs.readFileSync(path.join(HERE,'../template-452-building-'+i+'.json')))})),
 assembly:{depth:60,yaw:90,pivot:combine().pivot,target:combine().target,protected:inset},
 geo:{foliage:read('foliage-check.json'),scenery:read('scenery-check.json'),actors:JSON.parse(fs.readFileSync(path.join(HERE,'actors.tmp'),'utf8')).length,
  objects:scene.objects.length,areas:{},flags:scene.volumes.reduce((o,[k])=>(o[k]=(o[k]||0)+1,o),{}),
  maps:scene.context.maps,water:scene.context.water.Bog.length,
  markers:Object.fromEntries(Object.entries(scene.context.markers).map(([k,{rings,...v}])=>[k,v]))},
 zones:[],pve:[],samples:{},depths:[],pveDepths:[],simulator:[],catalog:{...c.ruleStats,classes:Object.keys(c.classes).length}}
for(const [k,m] of Object.entries(atlas.areas)){
 const {proxies,components,seams,mismatched,boundsMismatch}=observed[k]
 study.geo.areas[k]={proxies,components,seams,mismatched,boundsMismatch,chaosMaxError:m.chaos.maxError,verified:texture[k].samples,different:texture[k].different}
 assert.equal(mismatched,0);assert.equal(texture[k].different,0)
}
let lead=null
for(const [name,zh] of Object.entries(areas)){
 const view=name==='Bog'?f:world(name),[x,y]=view.seeds[0]
 const d=await search(base,view,{...initialSite(),x,y,area:name})
 const coords=v=>onMap(view.mini,v.site.x,v.site.y).map(n=>num(100*n))
 assert(d.results.length>0&&d.results.every(q=>!q.missing&&!q.excluded.length))
 if(name==='Bog'){
  const s=d.results[0].site
  for(const key of ['x','y','z','yaw'])assert(Math.abs(s[key]-cases.near[key])<1e-4,'Update the stored Bog pose')
 }
 study.zones.push({name,zh,coarse:d.runs,fine:d.fine,rejected:d.eliminated,
  best:d.results.map(q=>({...snapshot(q),onMap:coords(q)}))})
 const balanced=await search(base,view,{...initialSite(),x,y,area:name},{clear:true})
 assert(balanced.results.length&&balanced.results.every(q=>!q.missing&&!q.excluded.length))
 study.pve.push({name,zh,coarse:balanced.runs,fine:balanced.fine,rejected:balanced.eliminated,
  best:balanced.results.map(q=>({...snapshot(q),onMap:coords(q)}))})
 if(name==='Bog')lead=balanced.results[0]
 console.log(name,d.runs,d.fine,d.eliminated,'pve',balanced.runs,balanced.fine,balanced.results[0].instances.hits.length,balanced.results[0].scenery.solid)
}
const flat=initialSite()
for(const [shape,sx,a] of [['flat',0,0],['slope',5,0],['ravine',0,320],['edge',0,450],['terrace',0,150],['ridge',0,150]]){
 const s={...flat,shape,sx,amplitude:a},field=simulated(s)
 const q=inspect(base,field,s,{auto:true})
 study.simulator.push({shape,spread:num(q.spread),valid:q.valid.length,issues:q.failures.length})
}
const dedi=Object.keys(c.classes).find(k=>c.classes[k].tag==='DediStorage')
const single=makeEntry(dedi)
const dims=profile(c,[single]).rows[0]
study.storage={class:dedi,bottom:dims.base,top:dims.top,step:solve(c,single,dedi).find(s=>s.loc.z>0)?.loc.z}
for(const depth of [30,45,60,75,85,90,105,120,135,150,165,180,210,240,270]){
 const sub=combine(depth),pr=profile(c,sub.t.entries,inset)
 const q=inspect(pr,f,site('near'),{auto:true})
 const pairs=checkCollisions(c,sub.t.entries).issues.filter(v=>Math.max(v.i,v.j)>=1987)
 const pve=inspect(pr,f,site('clear'),{auto:depth!==60})
 study.pveDepths.push({depth,lowerZ:pr.rows[1987].z,goal:num(pve.site.z),sunk:pve.sunk,valid:pve.valid.length,
  failure:pve.failures.length,range:num(pve.hi-pve.lo),other:pve.terrainHits.length,pairs:pairs.length,
  stable:tolerance(pve).marginPass,resources:pve.instances.exact,water:pve.wet.length,affected:[...pr.protect].filter(i=>pve.instances.affected.has(i)).length})
 study.depths.push({depth,lowerZ:pr.rows[1987].z,goal:num(q.site.z),sunk:q.sunk,valid:q.valid.length,
  failure:q.failures.length,range:num(q.hi-q.lo),other:q.terrainHits.length,pairs:pairs.length,
  stable:tolerance(q).marginPass})
}
const rawPairs=checkCollisions(c,authored.entries).issues.map(q=>[q.i,q.j,q.state])
study.initialPairs=rawPairs
function checkOriginal(part,changed){
 const skip=new Set(changed.map(g=>g.i))
 for(const [i,e] of authored.entries.entries())if(!skip.has(i))assert.deepEqual(e,part.entries[i])
 for(const i of inset)assert.deepEqual(part.entries[i],t.entries[i])
 for(const item of changed){
  const e=t.entries[item.i],v=part.entries[item.i]
  assert.deepEqual({...e,structure:v.structure,loc:{...e.loc,z:e.loc.z+item.delta}},v)
 }
}


async function execute(id,q,{outKey=null,slug=null,d=null,full=false,extra={}}={}){
 const part=d?.t??t,groups=d?.layers??layers
 const {plan,collisions}=await run(part,q)
 const changes=d?.changes||[]
 checkOriginal(part,changes)
 const files={}
 const json=stringifyTemplate(part)
 const pairs=collisions.issues.map(q=>[q.i,q.j,q.state])
 const addedPairs=pairs.filter(pair=>!rawPairs.some(v=>String(v)===String(pair)))
 assert.equal(addedPairs.length,0)
 const row={...snapshot(q),...extra,tolerance:tolerance(q),batches:plan.batches.length,queued:plan.batches.flat().length,
  pending:[...plan.pending].sort((a,b)=>a-b),pendingReasons:plan.pending.map(i=>[i,plan.rows[i].reason]),
  obstacles:q.instances?.hits.map(g=>({source:g.model.name,instance:g.i,profile:g.profile,channels:g.mask,coord:Array.from(g.m.slice(9),num),hit:g.indices,bounds:g.approximate})),
  collisions:pairs.length,newPairs:addedPairs.length,changed:changes.map(s=>s.i),added:d?.added.length||0,
  columns:d?.piles.map(v=>({source:v.i,posts:v.ids,depth:num(v.buried),base:v.base,phase:v.ids.map(i=>plan.rows[i].phase)}))||[],
  referenceIndices:[q.hintLo,q.hintHi],onMap:onMap(f.mini,q.site.x,q.site.y).map(n=>num(100*n)),files}
 if(d){
  assert(d.after.failures.length===0&&d.piles.every(v=>q.grounded[v.ids[0]]===true))
  assert(changes.every(v=>Math.abs(d.after.profile.rows[v.i].top-d.before.profile.rows[v.i].top)<.001))
  assert(d.added.every(v=>plan.rows[v.i].phase>0))
  assert.equal(d.after.sunk,12)
 }
 if(!row.failed)assert.deepEqual(row.pending,[735,1000])
 if(outKey){
  assert(!row.scene.truncated)
  files.site=named(outKey+'-site.csv',siteCSV(q))
  const {csv,...stressSummary}=stress(q)
  row.stress=stressSummary
  files.stress=named(outKey+'-81.csv',csv)
  assert.equal(stressSummary.margin[2],row.tolerance.marginPass)
  assert.equal(stressSummary.truncated[1],0)
  const save={arkArchitect:1,templateText:json,locked:[],ref:3,survey:{site:q.site,layers:groups}}
  files.project=named(outKey+'.arkwork',JSON.stringify(save))
  const verify=JSON.parse(fs.readFileSync(path.join(folder,files.project.file),'utf8'))
  assert.deepEqual(parseTemplate(verify.templateText),part)
  assert.deepEqual(verify.survey.layers,groups)
  assert.deepEqual(verify.survey.site,q.site)
 }
 if(slug){
  const summary=checkTemplate(part,new Set(Object.keys(c.classes)))
  assert(!summary.errors.length)
  if(part.entries.length<=2000){
   files.hammer=['best','clear','westFine','roughFine'].includes(id)?study.samples.near.files.hammer:named(slug+'.json',json)
   assert.deepEqual(parseTemplate(fs.readFileSync(path.join(folder,files.hammer.file),'utf8')),part)
  }
  if(full){
   const probes=landingCSV(q,atlas.gps)
   assert.equal(probes.split('\r\n').length-1,row.probes)
   files.ground=named(slug+'-ground.csv',probes)
   files.plan=named(slug+'-plan.csv',asCSV(plan,part.entries,label))
   for(const [name,cut] of [['groups',null],['batches',plan]]){
    const zip=stageZip(part,groups,new Set(),q.site,cut)
    const fromZip=readStages(zip)
    assert.deepEqual(fromZip.t,part)
    assert.deepEqual(fromZip.survey,saveSurvey(q,groups))
    const items=unzipSync(zip),index=JSON.parse(strFromU8(items['alignment.json']))
    files[name]={...named(slug+'-'+name+'.zip',zip),stages:index.stages.map(k=>[k.role,k.ids.length])}
    for(const stage of index.stages){
     const local=parseTemplate(strFromU8(items[stage.filename]))
     assert(local.entries.length===stage.ids.length&&stage.ids.length<=2000)
     local.entries.forEach((e,j)=>assert.deepEqual(e,part.entries[stage.ids[j]]))
    }
   }
  }
 }
 study.samples[id]=row
 console.log(id,row.entries,row.matched,row.failed,row.passedInset,'stability',row.tolerance.pass,row.tolerance.marginPass,'batches',row.batches,row.pending.length)
 return row
}
function saveSurvey(q,layers){return {site:q.site,layers}}
await execute('near',inspect(base,f,site('near')),{outKey:'01-Bog',slug:'GTP-1999',full:true})
const deep=await intensify(base,f,inspect(base,f,site('near')))
study.refinement=deep.steps.map(({label,best,runs,fine,eliminated})=>({label,...snapshot(best),runs,fine,eliminated}))
for(const key of ['x','y','z','yaw'])assert(Math.abs(deep.best.site[key]-cases.best[key])<1e-4,'Update the refined Bog pose')
const refined=await execute('best',deep.best,{outKey:'06-Bog-refined',slug:'GTP-Refined-1999',full:true})
assert(refined.tolerance.marginPass===81&&refined.wet===0&&refined.passedInset===12&&refined.spread<study.samples.near.spread)
assert.equal(refined.files.hammer.sha256,study.samples.near.files.hammer.sha256)
const final=await intensify(base,f,lead,{clear:true})
study.drySteps=final.steps.map(({label,best,runs,fine,eliminated})=>({label,...snapshot(best),runs,fine,eliminated}))
const cleared=await execute('clear',final.best,{outKey:'07-Bog-PVE',slug:'GTP-PVE-1999',full:true})
for(const key of ['x','y','z','yaw'])assert(Math.abs(cleared[key]-cases.clear[key])<1e-4,'PVE site changed '+key+' '+cleared[key])
assert(final.protectedSite&&cleared.tolerance.marginPass===81)
for(const key of ['wet','edgeWet','flooded','inset','failed','excluded','fixed','visual','possibleFloor','buried','truncated'])assert.equal(cleared.stress[key][1],0,key)
assert.equal(cleared.stress.sunk[0],12)
assert.equal(cleared.files.hammer.sha256,study.samples.near.files.hammer.sha256)
for(const [id,key,tag,stage] of [['west','02-West-adjusted','03-West-supported','GTP-West-2000'],['rough','04-Slope-adjusted','05-Slope-supported','GTP-Slope-2013']]){
 const at=site(id)
 const d=adapt(c,t,layers,f,at,{replace:true})
 await execute(id,d.before)
 const res=await refine(base,f,at)
 assert(res.best&&res.best.range.marginPass===81)
 await execute(id+'Fine',res.best.result,{outKey:key,slug:id==='west'?'GTP-West-adjusted-1999':'GTP-Slope-adjusted-1999',full:true,extra:{move:res.best.distance,attempts:res.tested}})
 await execute(id+'Base',d.after,{outKey:tag,slug:stage,d,full:true})
}
await execute('split',inspect(base,f,site('split')))
assert.equal(stringifyTemplate(t),src)
assert.equal(study.samples.near.matched,200)
assert.equal(study.samples.westBase.entries,2000)
assert.equal(study.samples.roughBase.entries,2013)
assert.equal(study.samples.near.passedInset,12)
assert.equal(study.samples.near.tolerance.marginPass,81)
fs.writeFileSync(path.join(HERE,'study.json'),JSON.stringify(study,null,2)+'\n')
console.log('All comparison projects, hammer JSON, stages and probe exports verified')
