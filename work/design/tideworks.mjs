// Tideworks, an authored design using only the same public project modules as the editor.
// This generator does not import a single Wikily layout or use a previous project's records.
import fs from 'node:fs'
import assert from 'node:assert/strict'
import {solve} from '../snap/solve.js'
import {parseTemplate,stringifyTemplate,makeEntry,newTemplate,checkTemplate} from '../exchange/exchange.js'
import {evaluateBuild,scanQueries} from '../tiers/buildability.js'
import {asCSV} from '../order/simulate.js'
import {inspectPlacement} from '../snap/diagnostics.js'
import {setColor} from '../paint/paint.js'
import {layout} from './layout.mjs'
globalThis.scheduler={yield:async()=>{}}
const read=p=>JSON.parse(fs.readFileSync(p))
const cat=read('snap/catalog.json'),models=read('mesh/meshes.json'),ref=read('output/design/references.json')
cat.collision=read('collision/shapes.json')
const cache='output/design/'
const t=newTemplate('白汐 · 双翼工坊')
t.creator='ARK Architect'
t.description='9×7 格 PvE 工坊。正面双入口，室外双宽楼梯通往卧室与屋顶平台。平地设计，需按落点确认接地。'
const entries=t.entries,paths=Object.fromEntries(Object.keys(cat.classes).map(p=>[p.split('.')[1].slice(0,-2),p]))
const F='Floor_Tek',W='Wall_Tek',C='Ceiling_Tek',G='Greenhouse_Wall',S='Greenhouse_Ceiling',P='Pillar_Tek',R='Railing_Tek',D='BP_DoubleDoorframe_Tek',H='BP_DoubleDoor_Tek',T='BP_Ramp_Tek',L='Greenhouse_Roof'
const variant=e=>e.structure.split('.')[1].slice(0,-2)
const cls=k=>cat.classes[paths[k]]
const label=p=>cat.classes[p]?.zh||p.split('.')[1]
const points=k=>cat.snaps[cls(k).snaps]
const front=points(F).find(p=>p.to&&p.name==='TO Front Middle').p
const unit=front[0]*2,up=points(W).find(p=>p.to&&p.name==='TO Top Middle').p[2]*2,top=front[2]
const pos=(x,y,h)=>({x:unit*x,y:unit*y,z:h===null?0:h*up+top})
const range=(a,b)=>Array.from({length:b-a+1},(_,i)=>a+i)
const grid=(l,r,n,s)=>range(n,s).flatMap(y=>range(l,r).map(x=>[x,y]))
const distance=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y,a.z-b.z)
const match=(s,p,yaw)=>distance(s.loc,p)<.001&&Math.abs((((s.rot.yaw-yaw)%360)+540)%360-180)<.001&&Math.abs(s.rot.pitch)<.001&&Math.abs(s.rot.roll)<.001
const dependencies=[],layers=[],items=[]
let current
function zone(name,role='part'){
 current={name,role,ids:[]};layers.push(current)
}
const light=[106,105,104,106,122,106],shadow=[100,99,102,100,122,101],deck=[104,101,101,105,122,101]
function color(e,key,colors){
 if(!key.includes('Greenhouse'))(colors??(key===F?shadow:key===C?deck:light)).forEach((c,i)=>setColor(e,i,c))
}
function add(key,x,y,h,yaw=0,colors){
 const path=paths[key],p=pos(x,y,h)
 assert.ok(path&&models[path]?.vertices&&cls(key)?.item,'Missing '+key)
 let placed=null,parent=-1
 if(!entries.length&&key===F)placed=makeEntry(path,p)
 else{
  const near=entries.map((v,i)=>({v,i,d:distance(v.loc,p)})).filter(x=>x.d<unit*1.62).sort((a,b)=>a.d-b.d||a.i-b.i)
  for(const {v,i} of near){
   const q=solve(cat,v,path,p,yaw).find(t=>match(t,p,yaw))
   if(!q)continue
   placed=makeEntry(path,q.loc,q.rot);parent=i;break
  }
 }
 if(!placed)throw Error('No eligible earlier socket for '+[entries.length,key,x,y,h,yaw].join(' '))
 color(placed,key,colors)
 dependencies.push(parent);current.ids.push(entries.length);entries.push(placed)
}
function wall(key,x,y,h,yaw,colors){
 add(key,x,y,h+.5,yaw,colors)
 if(key===D)add(H,x,y,h+.5,yaw,shadow)
}
const railing=(x,y,h,yaw)=>add(R,x,y,h+50/up,yaw)
const pillars=(x,y,h,n)=>{for(let i=h;i<h+n;i++)add(P,x,y,i+.5,0,light)}
zone('01 · 卸货坪与基础','base')
const teal=[51,122,51,122,52,122],silver=[105,105,103,106,122,105]
for(const [x,y] of grid(-4,4,-3,3).sort(([x,y],[i,j])=>Math.abs(x)+Math.abs(y)-Math.abs(i)-Math.abs(j)))add(F,x,y,null,0,(y>=2&&(x===-3||x===2))?deck:shadow)
zone('02 · 双入口加工厅','shell')
for(const h of [0,1]){
 for(const x of range(-4,3))wall((h===0||[-4,-1,0,3].includes(x))?W:G,x,-3.5,h,-90)
 for(const y of range(-3,1)){
  wall(y===-3||y===1||!h&&y===-1?W:G,-4.5,y,h,-180)
  wall(y===-3||y===1?W:G,3.5,y,h,0)
 }
 for(const x of [-4,-3,-2,1,2,3]){
  const door=h===0&&(x===-3||x===2)
  wall(door?D:x===-4||x===1?W:G,x,1.5,h,90)
 }
 for(const x of [-1,0])wall(h?G:W,x,.5,h,90,shadow)
 wall(W,-1.5,1,h,0)
 wall(W,.5,1,h,-180)
}
zone('03 · 雨廊与中置双梯','shell')
for(const [x,y] of [[-4.5,2.5],[-1.5,2.5],[.5,2.5],[4.5,2.5],[4.5,-.5],[4.5,-3.5]])pillars(x,y,0,2)
for(const x of [-1,0])for(const h of [0,1])add(T,x,2-h,h+.5,-90)
add('StructureBP_Railing_Sloped_Right_Tek',-1.5,2,.5+50/up,-180)
add('StructureBP_Railing_Sloped_Tek',.5,2,.5+50/up,0)
zone('04 · 屋顶平台','shell')
const plates=[]
for(const [x,y] of grid(-4,4,-3,2)){
 if((x===-1||x===0)&&y>=1)continue
 plates.push([x,y])
}
for(const [x,y] of plates.sort((a,b)=>a[1]-b[1]||b[0]-a[0])){
 const sky=(x===-1||x===0)&&y===-2
 const landing=x>=1&&x<=3&&y>=-2&&y<=0&&(x!==2||y===-1)
 add(sky?S:C,x,y,2,0,landing?teal:(x===4||y===2||x< -1)?silver:shadow)
}
zone('05 · 二层玻璃起居室','shell')
for(const y of [-2,-1,0]){
 wall(y===-2?W:G,-4.5,y,2,-180)
 wall(y===0?D:y===-2?W:G,-1.5,y,2,0)
}
for(const s of [-1,1]){
 const y=s===1?.5:-2.5
 for(const x of [-4,-3,-2])wall(s===1&&x===-3?D:s===-1&&x!==-3?W:G,x,y,2,90*s)
}
zone('06 · 折面玻璃采光顶','shell')
for(const s of [-1,1]){
 const y=s===1?.5:-2.5
 wall(G,-3,y,3,90*s)
 for(const x of [-4,-2]){
  const left=(x===-4)===(s===1)
  add('Greenhouse_Sloped_Wall_'+(left?'Left':'Right'),x+(x===-4?.25:-.25),y,3.5,90*s)
 }
}
for(const y of [-2,-1,0,1]){
 add(L,-4,y,3.5,0)
 add(L,-2,y,3.5,-180)
 add(C,-3,y,4,0,light)
}
zone('07 · 护栏与挑檐柱','part')
for(const x of range(-4,4))railing(x,-3.5,2,-90)
for(const x of [-4,-3,-2,1,2,3,4])railing(x,2.5,2,90)
for(const y of [-3,-2,-1,0,1,2])railing(4.5,y,2,0)
for(const y of [-3,1,2])railing(-4.5,y,2,-180)
for(const y of [1,2]){railing(-1.5,y,2,0);railing(.5,y,2,-180)}
for(const [x,y,z] of [[-4.5,1.5,2],[-1.5,1.5,2]])pillars(x,y,z,1)
for(const x of [-4,3,4])railing(x,3.5,0,90)
for(const y of [-3,-2,-1,0,1,2,3])railing(4.5,y,0,0)
railing(-4.5,3,0,-180)
const structural=entries.length
function equipment(key,x,y,h,yaw,title){
 const base=h===0?F:C
 const samples=Object.entries(ref.refs[key].heights[base]||{}).sort((a,b)=>b[1].n-a[1].n)
 assert.ok(samples.length,key+' no comparable placement')
 const dz=Number(samples[0][0])
 const floor=entries.findIndex(e=>variant(e)===base&&Math.abs(e.loc.x/unit-x)<=.5&&Math.abs(e.loc.y/unit-y)<=.5&&Math.abs(e.loc.z-(h?up*h+top:0))<.001)
 assert.ok(floor>=0,key+' missing floor')
 const e=makeEntry(paths[key],{x:x*unit,y:y*unit,z:entries[floor].loc.z+dz},{yaw})
 assert.ok(models[e.structure]?.vertices&&cls(key)?.item,key)
 if(key==='StorageBox_Huge')e.containerName=title
 items.push({i:entries.length,key,title,x,y,h,yaw,dz,floor,samples:samples[0][1].n})
 dependencies.push(floor);current.ids.push(entries.length);entries.push(e)
}
zone('08 · 加工线')
equipment('StorageBox_Fabricator',-2.85,-2.92,0,-90,'机床')
equipment('StorageBox_AnvilBench',-4,-1.32,0,-180,'铁匠台')
equipment('StorageBox_ChemBench',-.84,-2.89,0,-90,'化学实验桌')
zone('09 · 到货、冷藏与能源')
for(const [i,x] of [.66,1.72,2.78].entries())equipment('StorageBox_Huge',x,-2.91,0,-90,['原料','成品','装备'][i])
equipment('StorageBox_TekGenerator',2.91,-1.36,0,0,'泰克发电机')
equipment('IceBox',3.02,-.15,0,0,'冰箱')
equipment('CryoFridge',3.1,.77,0,0,'低温冰箱')
zone('10 · 休息区')
equipment('ModernBed',-3.91,-1.71,2,-90,'双层床')
equipment('SimpleBed',-2.1,-1.75,2,-90,'简易床')
equipment('StorageBox_Huge',-3.92,-.24,2,-180,'随身物资')
const variants=layout(cat,models,entries,items,dependencies)
console.log('Layouts',variants.valid,variants.reference.score,'->',variants.chosen.score)
const bytes=stringifyTemplate(t),decoded=parseTemplate(bytes)
assert.deepEqual(decoded,t)
assert.deepEqual(checkTemplate(t,new Set(Object.keys(cat.classes))),{errors:[],warnings:[]})
const project={arkArchitect:1,ref:-1,locked:[],templateText:bytes,survey:{site:null,layers}}
const a=await evaluateBuild(cat,decoded.entries)
const counts=values=>Object.fromEntries([...new Set(values)].map(k=>[k,values.filter(v=>v===k).length]))
const main=await scanQueries(cat,entries,entries,a,a,{added:[]},undefined,undefined,true)
const file=await scanQueries(cat,entries,entries,{plan:a.file,file:a.file},{plan:a.file,file:a.file},{added:[]},undefined,undefined,true)
const snaps=a.snaps.slice(0,structural)
const describe=i=>i+' '+label(entries[i].structure)
const allDiagnostics=entries.map((e,i)=>inspectPlacement(cat,entries,e,{index:i,auditRow:a.snaps[i]}))
const diagnostic=allDiagnostics.map(p=>p.state)
const summarize=q=>({hits:q.hits.length,tested:q.tested,unknown:q.unknown,missing:q.missing,truncated:q.limited})
const report={name:t.name,count:entries.length,structural,equipment:items.length,
 types:counts(entries.map(e=>label(e.structure))),snaps:counts(snaps.map(x=>x.state)),support:counts(a.support.map(v=>v.state)),
 static:a.collisions.issues.length,missing:a.collisions.unknown.length,diagnostic:counts(diagnostic),
 main:{batches:a.plan.batches.length,pending:a.plan.pending, ...summarize(main)},
 file:{batches:a.file.batches.length,pending:a.file.pending,...summarize(file)}}
console.log(JSON.stringify(report))
for(const [i,r] of a.snaps.entries())if((i<structural&&r.state!=='exact')||diagnostic[i]!== (i<structural?'matched':'free'))console.log('placement',describe(i),r.state,allDiagnostics[i].summary)
for(const i of a.plan.pending)console.log('wait',describe(i),a.plan.rows[i].reason)
for(const x of a.collisions.issues)console.log('overlap',describe(x.i),describe(x.j),x.depth)
for(const [k,v] of Object.entries({main,file}))for(const x of v.hits.slice(0,20))console.log(k,describe(x.first),'->',describe(x.last),x.points,x.sweeps)
for(const p of items)if(a.floor[p.i]!=null&&a.floor[p.i]!==p.floor)console.log('surface',p.title,p.floor,a.floor[p.i],a.plan.rows[p.i].reason)
const d={t:bytes,project,report,dependencies,items,variants}
fs.writeFileSync(cache+'candidate.json',JSON.stringify(d))
fs.writeFileSync(cache+'schedule.csv',asCSV(a.plan,entries,label))
