// Offline verification for material copies of the selected design.
import assert from 'node:assert/strict'
import fs from 'node:fs'
import {gunzipSync} from 'node:zlib'
import {cat,lib,unique,material,hash} from '../tiers/fleet.mjs'
import {tiers,ids} from '../tiers/convert.js'
import {compareBuild,scanQueries} from '../tiers/buildability.js'
import {samePose,pose,sameSide} from '../tiers/relative.js'
import {hasSkin} from '../exchange/base.js'
import {initialSite,simulated} from '../terrain/field.js'
import {profile,inspect,groundOptions} from '../terrain/probe.js'
import {passages} from './access.mjs'
globalThis.scheduler={yield:async()=>{}}
const read=f=>JSON.parse(fs.readFileSync(f))
const dir='../outputs/Tideworks/',file=read('output/design/candidate.json'),t=read(dir+'Tideworks.json'),models=read('mesh/meshes.json')
const rows=[],versions={},pairs=[],s=initialSite()
for(const tier of tiers){
 const {plan,copy,text}=material(t,tier),es=copy.entries
 assert.equal(plan.green.size,45);assert.equal(plan.skipped,0)
 assert.equal(plan.replaced,tier==='泰克'?0:218)
 const q=inspect(profile(cat,es),simulated(s),s)
 assert.equal(q.valid.length,63);assert.equal(q.terrainHits.length+q.failures.length+q.split.length,0)
 const check=await compareBuild(cat,t.entries,es,groundOptions(q))
 const a=check.after
 assert.ok(!check.limited&&!a.collisions.truncated)
 assert.equal(a.snaps.filter(x=>x.state==='exact').length,263)
 assert.equal(a.collisions.unknown.length,0)
 assert.equal(check.changes.degraded.length,0)
 assert.equal(check.pairs.length,a.collisions.issues.length)
 const routes=passages(cat,models,es,file.items,60,210)
 assert.equal(routes.run.reduce((u,f)=>u+f.reached.length,0),12)
 for(const p of [a.plan,a.file]){
  assert.equal(p.pending.length,0)
  for(const {i,floor} of file.items)assert.ok(p.rows[i].phase>p.rows[floor].phase)
  const r=await scanQueries(cat,es,es,{plan:p},{plan:p},{added:[]},undefined,undefined,true)
  assert.equal(r.hits.length+r.unknown+r.missing+Number(r.limited),0)
 }
 for(const pair of check.pairs){
  assert.ok([pair.test,pair.rawTest].every(p=>['filtered','clear'].includes(p.state)))
  const {i,j}=pair,x=es[i],y=es[j]
  let ref=pairs.find(p=>p.a.structure===x.structure&&p.b.structure===y.structure&&sameSide(p.a,x)&&sameSide(p.b,y)&&samePose(p.pose,pose(x,y)))
  if(!ref){ref={a:x,b:y,pose:pose(x,y),matches:[],count:0,bare:0,examples:[]};pairs.push(ref)}
  ref.matches.push({i,j,sat:pair.state,depth:pair.depth,probe:pair.test.state,fileProbe:pair.rawTest.state})
 }
 rows.push({tier,id:ids[tier],changed:plan.replaced,protected:plan.green.size,sha256:hash(text),snaps:263,accessible:12,flatGround:63,
  static:a.collisions.issues.length,placementHits:0,pending:0,plannedBatches:a.plan.batches.length,fileBatches:a.file.batches.length})
 versions[ids[tier]]=text
}
const byHash=new Map(lib.items.flatMap(w=>w.files.map(f=>[f.hash,{id:w.id,part:f.order}])))
const wanted=new Set(pairs.flatMap(p=>[p.a.structure,p.b.structure]))
for(const f of unique){
 const bytes=gunzipSync(fs.readFileSync('wikily/cache/gzip/'+f.hash+'.gz'))
 assert.equal(hash(bytes),f.hash)
 const es=JSON.parse(bytes).entries
 const ids=[]
 for(let i=0;i<es.length;i++)if(wanted.has(es[i].structure))ids.push(i)
 if(ids.length<2)continue
 ids.sort((i,j)=>es[i].loc.x-es[j].loc.x)
 const seen=new Map()
 for(let u=0;u<ids.length;u++){
  const i=ids[u],a=es[i]
  for(let v=u+1;v<ids.length;v++){
   const j=ids[v],b=es[j]
   if(b.loc.x-a.loc.x>310)break
   if(Math.abs(a.loc.y-b.loc.y)>310||Math.abs(a.loc.z-b.loc.z)>310)continue
   for(const p of pairs){
    if(seen.get(p)?.bare)continue
    for(const [l,r] of [[i,j],[j,i]]){
     const x=es[l],y=es[r]
     if(x.structure!==p.a.structure||y.structure!==p.b.structure||!sameSide(p.a,x)||!sameSide(p.b,y)||!samePose(p.pose,pose(x,y)))continue
     seen.set(p,{...byHash.get(f.hash),i:l,j:r,bare:!hasSkin(x)&&!hasSkin(y)})
    }
   }
  }
 }
 for(const [p,example] of seen){
  p.count++
  if(example.bare)p.bare++
  if(p.examples.length<4)p.examples.push(example)
 }
}
const evidence=pairs.map(p=>({a:cat.classes[p.a.structure].zh,b:cat.classes[p.b.structure].zh,relativeTransform:p.pose,
 matches:p.matches,files:p.count,withoutSkin:p.bare,examples:p.examples}))
const report={scope:'模拟平地，模板预排与文件原序，均为离线检查。使用相同构件、朝向、相对位姿核对历史共存。共存记录不含建造顺序或服务器设置。',files:unique.length,rows,evidence}
const dir2='output/design/materials/'
fs.mkdirSync(dir2,{recursive:true})
for(const [id,text] of Object.entries(versions))fs.writeFileSync(dir2+'Tideworks-'+id+'.json',text)
fs.writeFileSync(dir+'Materials-check.json',JSON.stringify(report,null,2))
console.log(rows.map(r=>[r.tier,r.changed,r.static,r.placementHits,r.pending]))
console.log(unique.length,evidence.map(p=>[p.a,p.b,p.matches.length,p.files,p.withoutSkin]))
