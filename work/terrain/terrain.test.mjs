import test from 'node:test'
import assert from 'node:assert/strict'
import crypto from 'node:crypto'
import {unzipSync,strFromU8} from 'fflate'
import {catalog as c,world,atlas,cases,combine,original,read,run} from './fixtures.mjs'
import {initialSite,projected,gps,worldCoords,simulated,restoreSite,landscape} from './field.js'
import {groundRule,nativeWindows,evaluateNative} from './native.js'
import {profile,inspect,landingCSV} from './probe.js'
import {adapt} from './adapt.js'
import {stageZip,align,center,copy,reindex,validLayers,stageList} from './assembly.js'
import {search} from './search.js'
import {parseTemplate,stringifyTemplate} from '../exchange/exchange.js'
import {checkCollisions} from '../collision/collision.js'
const {t,layers}=combine(),inset=layers[1].ids,base=profile(c,t.entries,inset),bog=world('Bog')
const at=id=>({...initialSite(),...cases[id]})
const near=(a,b,eps=.0001)=>assert(Math.abs(a-b)<eps,a+' differs from '+b)
test('Five lossless little-endian height planes, coverage, seams, texture checks',()=>{
 const tex=read('texture-check.json')
 let components=0,samples=0
 for(const [area,m] of Object.entries(atlas.areas)){
  const h=world(area).heights
  assert.equal(crypto.createHash('sha256').update(h).digest('hex'),m.sha256)
  assert.equal(m.mismatched,0)
  assert.equal(tex[area].different,0)
  assert.equal(tex[area].checked,m.components)
  components+=m.components;samples+=tex[area].samples
 }
 assert.equal(components,4024);assert.equal(samples,65929216)
})
test('World transform, GPS estimates, missing cells and chosen triangulation',()=>{
 const p={yaw:64.3,x:-13243.312,y:15111.1}
 const tr=projected(p),pt=tr.xy(152.1,-13.2),v=tr.local(...pt)
 near(v[0],152.1);near(v[1],-13.2)
 const [u,w]=worldCoords(atlas.gps,...gps(atlas.gps,p.x,p.y))
 near(u,p.x);near(w,p.y)
 const meta={width:2,height:2,origin:[0,0,30],seeds:[]}
 const f=landscape(meta,new Uint16Array([32768,32896,33024,33280]))
 near(f.height(0,0),30);near(f.height(50,50),390);near(f.height(100,25),345)
 assert(Number.isNaN(f.height(101,100)))
 f.heights[0]=0;assert(Number.isNaN(f.height(50,60)))
})
test('Native centre query + template height correction are not a single envelope',()=>{
 const r=groundRule(c.classes[t.entries[inset[0]].structure].rules,'root')
 assert.deepEqual(nativeWindows(r,'snap'),[-200,75])
 assert.deepEqual(nativeWindows(r,'free'),[-241,36])
 assert.deepEqual(nativeWindows(r,'both'),[-200,36])
 for(const [h,a,b] of [[-242,false,false],[-241,false,true],[-200,true,true],[36,true,true],[37,true,false],[75,true,false],[76,false,false]]){
  const v=evaluateNative(r,-1234,h-1234)
  assert.equal(v.snapped,a);assert.equal(v.independent,b)
  assert.equal(v.acceptable,a&&b)
 }
 const post=groundRule({PlacementFloorCheckZExtent:150,PlacementFloorCheckZExtentUp:150},'pillar')
 const q=evaluateNative(post,0,-156)
 assert(!q.acceptable&&q.finalWorld&&!q.finalBase)
})
test('Freeform brush, water and an unavailable landing produce distinct evidence',()=>{
 let s={...initialSite(),strokes:[[0,0,200,100]],water:110}
 const f=simulated(s);near(f.height(0,0),100);near(f.height(200,0),0)
 const g=profile(c,[{...t.entries[inset[0]],loc:{x:0,y:0,z:0}}])
 const a=inspect(g,f,s)
 assert.equal(a.flags.water,1);assert.equal(a.failures[0].state,'high')
 const v=inspect(g,bog,{...at('near'),x:-440000})
 assert.equal(v.failures[0].state,'void');assert(!v.grounded[0])
 assert.equal(restoreSite({area:'bad'}),null)
 assert.deepEqual(restoreSite(s),s)
})
test('GTP keeps 1,987 original records, a rigid 3 x 4 dropped floor and no new static collision',()=>{
 const shell=original(0),add=original(1)
 assert.deepEqual(t.entries.slice(0,1987),shell.entries)
 assert.equal(t.entries.length,1999);assert.equal(base.roots.length,200)
 assert.equal(base.feet.length,48);assert.equal(base.decks.length,190)
 for(const [k,i] of inset.entries()){
  const e=t.entries[i],s=add.entries[k]
  near(e.loc.x,74.9-s.loc.y);near(e.loc.y,1863.35+s.loc.x)
  near(e.loc.z,s.loc.z);near(e.rot.yaw,s.rot.yaw+90)
  assert.equal(e.structure,s.structure)
 }
 assert.equal(checkCollisions(c,t.entries).issues.filter(p=>Math.max(p.i,p.j)>=1987).length,0)
 assert.equal(combine(80).t.entries.at(-1).loc.z,20)
 assert.throws(()=>combine(0))
})
test('Same site: orientation changes the branches and can require real footings',async()=>{
 const strong=inspect(base,bog,at('near'))
 assert.equal(strong.valid.length,200)
 assert.equal(strong.sunk,12);assert.equal(strong.split.length,0);assert.equal(strong.failures.length,0)
 const a=inspect(base,bog,at('split'))
 assert(a.split.length>0);assert.equal(a.bothFailed.length,0)
 const s=at('west'),before=stringifyTemplate(t)
 const d=adapt(c,t,layers,bog,s,{replace:true})
 assert.equal(d.before.bothFailed.length,1);assert.equal(d.before.failures[0].row.i,1064)
 assert.equal(d.added.length,1);assert.equal(d.changes.length,1)
 assert.equal(d.t.entries.length,2000)
 assert.equal(d.after.failures.length,0);assert.equal(d.after.sunk,12)
 assert.equal(d.after.byIndex.get(1999).native,true)
 assert.equal(d.after.profile.rows[1064].top,d.before.profile.rows[1064].top)
 assert.equal(d.overlaps.length,0)
 for(const i of inset)assert.deepEqual(d.t.entries[i],t.entries[i])
 assert.equal(stringifyTemplate(t),before)
 const a2=await run(d.t,d.after)
 assert.deepEqual(a2.plan.pending.sort((a,b)=>a-b),[735,1000])
 assert(a2.plan.rows[1999].phase>0&&a2.plan.rows[1064].phase>0)
 const locked=adapt(c,t,layers,bog,s,{replace:true,locked:new Set([1064])})
 assert.equal(locked.added.length,0)
 assert.equal(adapt(c,t,layers,bog,s,{maxSegments:0,replace:true}).added.length,0)
})
test('No terrain contact means no independent root for a simple house, even on retry',async()=>{
 const house=read('../snap/starter.json'),s={...initialSite(),z:800}
 const q=inspect(profile(c,house.entries),simulated(s),s)
 const a=await run(house,q)
 assert(a.plan.terrain);assert.equal(a.plan.batches.length,0)
 assert.equal(a.plan.pending.length,43)
 assert(a.plan.rows.filter(v=>v.reason.includes('脚下悬空')).length>=9)
})
test('Adaptation on real sloping terrain, over-limit staging and exact reassembly of raw indices',async()=>{
 const d=adapt(c,t,layers,bog,at('rough'),{replace:true})
 assert(d.before.bothFailed.length>0&&d.before.split.length>0)
 assert(d.t.entries.length>2000);assert.equal(d.after.failures.length,0)
 assert(d.piles.every(v=>d.after.grounded[v.ids[0]]===true))
 const fixed=new Set([31,213])
 d.t.snapOverrides=[0,31,950,1988,2001]
 const raw=unzipSync(stageZip(d.t,d.layers,fixed,d.after.site)),manifest=JSON.parse(strFromU8(raw['alignment.json']))
 const got=new Map(),snap=[]
 for(const g of manifest.stages){
  const data=parseTemplate(strFromU8(raw[g.filename]))
  assert(data.entries.length<=2000)
  data.entries.forEach((e,j)=>got.set(g.ids[j],e))
  snap.push(...data.snapOverrides.map(j=>g.ids[j]))
 }
 assert.deepEqual(snap.sort((x,y)=>x-y),[0,950,1988,2001]);assert.equal(got.size,d.t.entries.length-2)
 for(const [i,e] of got)assert.deepEqual(e,d.t.entries[i])
 const ids=d.t.entries.map((_,i)=>i).filter(i=>i!==0)
 assert.equal(reindex(d.layers,ids).find(v=>v.role==='sunk').ids[0],1986)
 assert.equal(validLayers([{ids:[2,-1,2,'3']}],6)[0].ids.length,1)
 assert.equal(stageList(d.t,[],new Set()).length,2)
})
test('Group anchor/yaw transform and CSV preserve positions in their respective coordinate frames',()=>{
 const v=copy(t),pivot=center(v.entries,inset)
 align(v.entries,inset,pivot,{x:0,y:0,z:40},-90)
 const b=original(1)
 inset.forEach((i,k)=>{for(const a of ['x','y','z'])near(v.entries[i].loc[a],b.entries[k].loc[a])})
 const q=inspect(base,bog,at('near'))
 const csv=landingCSV(q,atlas.gps).split('\r\n')
 assert.equal(csv.length,q.tested.length+1)
 assert(csv.every(row=>row.split(',').length===csv[0].split(',').length))
})
test('Regional and local search recheck all edge probes and never score unmapped sites as clear',async()=>{
 const s=at('near')
 const d=await search(base,bog,s)
 assert(d.results.length===5&&d.runs>=3200&&d.fine>=100)
 assert.equal(d.results[0].failures.length,0);assert.equal(d.results[0].sunk,12)
 assert(d.results.every(q=>q.missing===0))
 const a=await search(base,bog,{...s,x:-500000},{region:false,radius:300,yawStep:0})
 assert.equal(a.results.length,0)
 const cancelled=await search(base,bog,s,{stale:()=>true})
 assert.equal(cancelled,null)
})

import {readStages,stageFiles} from './assembly.js'
import {sectionAt,sensitivity} from './section.js'
import {refine} from './refine.js'
import {onMap,mapPoint,hydrography} from './field.js'
import {strToU8,zipSync} from 'fflate'
import {makeEntry as entry} from '../exchange/exchange.js'
test('Calibrated minimap frames, actual Bog water outline, lakes and holes',()=>{
 const pt=at('west')
 const uv=onMap(bog.mini,pt.x,pt.y),real=mapPoint(bog.mini,...uv)
 near(real[0],pt.x);near(real[1],pt.y)
 assert.equal(world('Ocean').mini.min[2],129392)
 near(bog.waterAt(pt.x,pt.y),-200)
 near(bog.waterAt(266204.5,278222.71875),1211)
 assert(Number.isNaN(bog.waterAt(0,0)))
 const ring=(a,b)=>[[a,a],[a,b],[b,b],[b,a],[a,a]]
 const f=hydrography([{z:26,bounds:[0,0,12,12],rings:[ring(0,12),ring(3,8)]}])
 assert(Number.isNaN(f(5,5)));near(f(9,9),26)
 const q=inspect(base,bog,pt)
 assert.equal(q.wet.length,33);assert.equal(q.flooded.length,0)
 assert.equal(inspect(base,bog,at('near')).wet.length,0)
})
test('Footing chain remains a required ground probe after moving the adapted project',()=>{
 const d=adapt(c,t,layers,bog,at('west'),{replace:true})
 const after=d.after,q=after.byIndex.get(1999)
 assert(q.native&&q.row.required);assert.equal(after.profile.footings.length,1)
 assert.equal(after.profile.walk,base.walk)
 const h=inspect(after.profile,bog,{...at('west'),z:500})
 assert(h.failures.some(p=>p.row.i===1999));assert(h.blocks[1999])
 const cut=sectionAt(after,bog,1999)
 assert(cut.pieces.some(p=>p.q.row.i===1999))
 assert(cut.points.length>200&&cut.points.every(v=>v[2]===-200))
 const p=sectionAt(after,bog,1987,0)
 assert.equal(p.pieces.filter(v=>v.q.row.protected).length,4)
})
test('Vertical interval, lateral and angular robustness, GTP preservative relocation',async()=>{
 const a=sensitivity(base,bog,at('near'))
 assert.equal(a.pass,81);assert.equal(a.marginPass,81);assert(a.common)
 const b=sensitivity(base,bog,at('west'))
 assert.equal(b.pass,0);assert(!b.common)
 const d=adapt(c,t,layers,bog,at('west'),{replace:true})
 assert.equal(sensitivity(d.after.profile,bog,at('west')).pass,71)
 const fine=await refine(base,bog,at('west'))
 assert(fine.best.distance>400&&fine.best.distance<440)
 assert.equal(fine.best.range.marginPass,81)
 assert.equal(fine.best.result.sunk,12);assert.equal(fine.best.result.terrainHits.length,0)
 assert.equal(fine.best.result.site.yaw,at('west').yaw)
 assert.strictEqual(fine.best.result.profile,base)
 assert.equal((await refine(base,bog,at('west'),{radius:100})).best,null)
 assert.equal(await refine(base,bog,at('west'),{stale:()=>true}),null)
 const flat=initialSite()
 assert.equal(sensitivity(base,simulated(flat),flat,{angle:0,xy:0,z:0}).count,1)
})
test('Stage ZIP round trip with batch order, review parts, locked items and reference points',async()=>{
 const d=adapt(c,t,layers,bog,at('rough'),{replace:true}),a=await run(d.t,d.after)
 const points=d.t.entries.map((_,i)=>i)
 d.t.snapOverrides=[1988,38,1000,2002]
 for(const plan of [null,a.plan]){
  const buf=stageZip(d.t,d.layers,new Set(),d.after.site,plan)
  const data=readStages(buf)
  assert.deepEqual(data.t,d.t);assert.deepEqual(data.survey.layers,d.layers)
  assert.deepEqual(data.survey.site,d.after.site)
  const manifest=JSON.parse(strFromU8(unzipSync(buf)['alignment.json']))
  for(const g of manifest.stages.slice(1)){
   assert(g.link);const prev=g.link.previous,cur=g.link.current
   assert(g.ids.includes(cur.sourceIndex));assert(!g.ids.includes(prev.sourceIndex))
   near(cur.loc.z-prev.loc.z,g.link.delta.z)
   near(cur.loc.z+d.after.site.z,cur.world.z)
  }
  if(plan)assert.equal(manifest.stages.at(-1).role,'review')
 }
 const locked=new Set([0,1,5,1000])
 const partial=readStages(stageZip(d.t,d.layers,locked,d.after.site))
 assert.equal(partial.omitted,4)
 assert.deepEqual(partial.t.entries,points.filter(i=>!locked.has(i)).map(i=>d.t.entries[i]))
 assert.deepEqual(partial.t.snapOverrides,[1984,35,1998])
 assert.deepEqual(partial.survey.layers.find(g=>g.role==='sunk').ids,inset.map(i=>i-4))
 const files=stageFiles(t,layers,new Set(),at('near'))
 const m=JSON.parse(files['alignment.json'])
 m.stages[0].ids[0]=m.stages[0].ids[1]
 files['alignment.json']=JSON.stringify(m)
 assert.throws(()=>readStages(zipSync(Object.fromEntries(Object.entries(files).map(([k,s])=>[k,strToU8(s)])))))
 assert.throws(()=>readStages(zipSync({})))
})
test('Unobserved tree anchor cannot be treated as a terrain foundation',async()=>{
 const k=Object.keys(c.classes).find(k=>c.classes[k].tag==='Platform_Tree')
 const tree=entry(k),site=initialSite()
 const q=inspect(profile(c,[tree]),simulated(site),site)
 const a=await run({entries:[tree]},q)
 assert.equal(q.n,0)
 assert.equal(q.blocks[0],'需外部支撑')
 assert.deepEqual(a.plan.pending,[0])
})

import {chaosSample,markerCheck,offLimits} from './field.js'
import {capsuleHit,instanceWire} from './instances.js'
import {siteCSV} from './obstacles.js'
import {coversMargin} from './probe.js'
import {intensify} from './search.js'

test('Physical heightfield storage uses truncation inside the component range',()=>{
 near(chaosSample(120,100,3),118)
 near(chaosSample(100,100,0),100)
 const h=bog.height(372812,337924)
 near(h,-132.36460574465866,1e-7)
 near(bog.sourceHeight(372812,337924),-132.35625,1e-6)
 for(let i=0;i<bog.seeds.length;i+=7){
  let [x,y]=bog.seeds[i]
  x+=51.4;y+=39.3
  const diff=bog.sourceHeight(x,y)-bog.height(x,y)
  assert(diff>=-1e-6&&diff<=atlas.areas.Bog.chaos.maxError+.00001)
 }
})
test('PVE exclusion, visual marker projection, rotation, holes and real blocking volumes',async()=>{
 const box=[-10,-50,-100,10,50,100],s=initialSite()
 const ring=(a,b,c,d)=>[[a,b],[a,d],[c,d],[c,b],[a,b]]
 const marker={rings:[ring(20,-4,42,4)]}
 near(markerCheck(marker,s,box).distance,10)
 assert(markerCheck(marker,{...s,yaw:90},box).overlap)
 const cut={rings:[ring(-500,-500,500,500),ring(-60,-90,60,90)]}
 assert(!markerCheck(cut,s,box).overlap)
 assert(markerCheck(cut,{...s,x:51},box).overlap)
 const q=inspect(base,bog,at('clear'))
 near(q.marker.origin,98276.71875,.01);near(q.marker.distance,95239.57303,.03)
 assert.deepEqual(offLimits({water:1,object:20,mission:1,block:1,marker:1}),['mission','marker','block'])
 const blocked={...at('near'),x:302226.6485,y:148129.7575,z:-53.4357695962035}
 const r=inspect(base,bog,blocked)
 assert(r.excluded.includes('mission'));assert.equal(r.zoneHits.size,1999)
 assert(r.blocks.every(v=>!!v))
 const denied=await search(base,bog,blocked,{region:false,radius:100,yawStep:0})
 assert.equal(denied.results.length,0);assert(denied.eliminated>=100)
 const visual={...simulated(s),marker:{rings:[ring(-10000,-10000,10000,10000)]}}
 const test=inspect(base,visual,s)
 assert.deepEqual(test.excluded,['marker']);assert.equal(test.zoneHits.size,0)
 assert.equal(test.blocks.filter(Boolean).length,0)
})
test('Capsule vs convex handles faces, oblique edges, sphere and crossing segments',()=>{
 const cube={v:[-1,-1,-1,-1,-1,1,-1,1,-1,-1,1,1,1,-1,-1,1,-1,1,1,1,-1,1,1,1],
  n:[1,0,0,0,1,0,0,0,1],e:[0,1,0,2,0,4,1,3,1,5,2,3,2,6,3,7,4,5,4,6,5,7,6,7]}
 for(const [p,q,r,want] of [
   [[-3,0,0],[3,0,0],.05,true],[[1.4,.2,.1],[1.4,.2,.9],.41,true],
   [[1.4,1.4,0],[1.4,1.4,0],.55,false],[[1.4,1.4,0],[1.4,1.4,0],.57,true],
   [[1.4,1.4,1.4],[1.4,1.4,1.4],.68,false],[[1.4,1.4,1.4],[1.4,1.4,1.4],.7,true],
   [[2,0,0],[2,0,2],1,false],[[1.3,1.3,-10],[1.3,1.3,10],.43,true],
   [[1.3,1.3,-10],[1.3,1.3,10],.42,false],[[0,0,0],[0,0,0],.1,true]
  ])assert.equal(capsuleHit(p,q,r,cube),want)
})
test('Scene checks distinguish fixed terrain meshes, resources, unknown envelopes and dry floors',()=>{
 const q=inspect(base,bog,at('clear')),level=inspect(base,bog,at('best'))
 assert.equal(q.scenery.hits.length,0);assert.equal(q.shore.length,0)
 assert.equal(q.instances.exact,5);assert.equal(q.instances.approx,0)
 assert.equal(q.instances.affected.size,22)
 assert.equal(q.instances.hits.filter(a=>a.model.name.includes('LeafyBranch')).length,4)
 for(const h of q.instances.hits){
  assert.equal(h.mask,2)
  assert.equal(h.ground,false)
  assert(!h.indices.some(i=>inset.includes(i)))
  const pts=instanceWire(h);assert(pts.every(Number.isFinite)&&pts.length%6===0)
 }
 assert.equal(level.instances.exact,18);assert.equal(level.instances.approx,4)
 assert.equal(siteCSV(q).split('\r\n').length,6)
 const q2=inspect(base,bog,{...at('near'),x:336700,y:70850},{auto:true})
 assert.equal(q2.instances.hits.length,0)
 assert.equal(q2.scenery.solid,3);assert.equal(q2.scenery.affected.size,22)
 assert(q2.scenery.hits.filter(h=>!h.visual).every(h=>h.mask&1))
 assert(landingCSV(q2,atlas.gps).split('\r\n').every(r=>r.split(',').length===32))
 assert(siteCSV(q2).split('\r\n').every(r=>r.split(',').length===10))
 const q3=inspect(base,bog,{...at('near'),x:372247,y:337201},{auto:true})
 assert(q3.shore.length>0&&!q3.wet.length&&!q3.flooded.length)
 assert(!q3.scenery.solid)
})
test('Clearance and scene checks repeat for all 81 offset combinations without editing the hammer',async()=>{
 const s=at('clear'),before=stringifyTemplate(t),q=inspect(base,bog,s)
 const r=sensitivity(base,bog,s,{scene:true})
 assert.equal(r.marginPass,81);assert.equal(r.pass,81)
 near(s.z,r.goal)
 for(const {dx,dy,da} of r.samples)for(const dz of [-10,0,10]){
  const pose={...s,x:s.x+dx,y:s.y+dy,z:s.z+dz,yaw:s.yaw+da}
  const a=inspect(base,bog,pose)
  assert(coversMargin(a,pose.z));assert.equal(a.sunk,12)
  assert(!a.failures.length&&!a.excluded.length&&!a.scenery.hits.length&&!a.shore.length&&!a.wet.length)
  assert(!inset.some(i=>a.instances.affected.has(i)))
 }
 assert.equal(await intensify(base,bog,q,{clear:true,stale:()=>true}),null)
 assert.equal(stringifyTemplate(t),before)
})
test('Reference archive counts, scene channel mappings and terrain proof anchors',()=>{
 const fo=read('foliage-check.json'),sm=read('scenery-check.json'),ev=read('proof.json')
 assert.equal(fo.counts.queries,577870)
 assert.equal(fo.counts.accepted,fo.counts.queries)
 assert(fo.maxDelta<.001);assert.equal(sm.models,347)
 assert.equal(sm.read,39108);assert.equal(sm.triangles,621746)
 assert.deepEqual(ev.channels,{'8':'StructureFloor','14':'WorldGeometry','16':'GroundTrace','31':'TerrainTrace'})
 assert.equal(ev.methods.length,16)
 const files=read('foliage.json')
 assert.equal(files.areas.Bog.count,bog.instances.count)
 assert.equal(read('scenery.json').areas.Bog.count,bog.scenery.count)
})

import {assess,recommend,constructionLines} from './verdict.js'
import {obBrief,direction,records} from './obstacles.js'
import {checklist,mapAdvice} from './site-ui.js'
import {gtpLayersFromText} from './assembly.js'
const advise=(s,locked=new Set())=>recommend(inspect(base,bog,s),bog,{catalog:c,t,locked},layers)
test('PvE site status separates support, possible clearance and unremovable scenery',()=>{
 const a=inspect(base,bog,at('clear'))
 const yes=assess(a)
 assert.equal(yes.state,'pass')
 assert.equal(yes.title,'地形支持当前建筑')
 assert.match(mapAdvice(a),/杂物 5 处/)
 assert.deepEqual(obBrief(a).types,['树枝 × 4','小石块 × 1'])
 assert.equal(records(a)[0].ids.length,11)
 assert.equal(direction(a.site,records(a)[0].pos),'西南 2.3 m')
 assert.equal(obBrief(a).review,0)
 const z=inspect(base,bog,{...at('near'),x:336700,y:70850},{auto:true})
 assert.equal(obBrief(z).count,0)
 assert.equal(obBrief(z).review,3)
 assert.notEqual(assess(z).state,'pass')
 const blocked=advise({...at('near'),x:302226.6485,y:148129.7575,z:-53.4357695962035})
 assert.equal(blocked.state,'zone')
 assert.equal(blocked.kind,'none')
 assert.equal(advise({...at('near'),x:4500000,y:4700000}).state,'unknown')
 assert.equal(assess(inspect(profile(c,[]),bog,at('clear'))).state,'unknown')
 const sim={...initialSite(),water:140}
 assert.equal(assess(inspect(base,simulated(sim),sim)).state,'review')
})
test('Direct selected site preview never changes the origin, yaw, source or sunken layer',()=>{
 const digest=stringifyTemplate(t)
 for(const id of ['west','rough']){
  const s=at(id),q=inspect(base,bog,s)
  const v=recommend(q,bog,{catalog:c,t},layers)
  assert.equal(v.kind,'structure')
  const d=v.fix
  assert.equal(d.added.length,id==='west'?1:14)
  assert.equal(d.changes.length,id==='west'?1:9)
  assert.deepEqual(d.before.profile.entries,t.entries)
  assert.deepEqual(v.check.site,s)
  assert.equal(assess(v.check).state,'pass')
  assert.equal(d.after.sunk,12)
  for(const i of inset)assert.deepEqual(d.t.entries[i],t.entries[i])
  assert.deepEqual(gtpLayersFromText(d.t,original(0),original(1)),d.layers)
  if(id==='west'){
   const first=constructionLines(d)[0]
   assert.equal(first.title,'#1064 泰克三角地基')
   assert.match(first.action,/泰克三角天花板/)
   assert.equal(first.posts,'#1999 泰克柱子')
   assert.match(v.reason,/57.7 cm/)
   const list=checklist(q,v)
   assert.match(list,/原地改法/);assert.match(list,/关联 #/);assert.match(list,/#1999/)
  }
 }
 const locked=advise(at('west'),new Set([1064]))
 assert.equal(locked.kind,'none')
 assert.match(locked.action,/已锁定/)
 assert.equal(stringifyTemplate(t),digest)
})
test('A Z-only repair wins over rebuilding. Imported hammer protection requires matching landmarks',()=>{
 for(const z of [250,-325,-1000]){
  const q=advise({...at('clear'),z})
  assert.equal(q.kind,'height')
  assert.equal(q.fix,undefined)
  assert.deepEqual(q.check.site,{...at('clear'),z:q.target})
  assert.equal(q.check.failures.length,0)
  assert.equal(q.check.sunk,12)
 }
 assert.deepEqual(gtpLayersFromText(t,original(0),original(1)),layers)
 const altered=copy(t)
 altered.entries[1989].loc.x+=1
 assert.equal(gtpLayersFromText(altered,original(0),original(1)),null)
})
