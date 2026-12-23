// Exact cross-file witnesses for *all* new pairs, not just the pilot house.
// Query translated placement pairs, never count a repeat of the same raw file.
import assert from 'node:assert/strict'
import {gzipSync,gunzipSync} from 'node:zlib'
import fs from 'node:fs'
import {hash,unique,loadSource,material,lib,cat} from './fleet.mjs'
import {hasSkin} from '../exchange/base.js'
import {pose,samePose} from './relative.js'
import {ids} from './convert.js'
const path='output/fleet/',groups=new Map(),records=[],table=new Map(),entries=new Map()
const read=f=>JSON.parse(gunzipSync(fs.readFileSync(f)))
const id=e=>{
 const k=JSON.stringify([e.structure,!!e.bIsFlipped,e.variant||'None'])
 if(!table.has(k))table.set(k,table.size)
 return table.get(k)
}
const byName=Object.fromEntries(Object.entries(ids).map(([k,v])=>[v,k]))
let max=0,signature
for(const item of lib.items)for(const f of item.files)if(!entries.has(f.hash))entries.set(f.hash,{id:item.id,part:f.order})
const cell=(x,y,z)=>x+','+y+','+z
const parts=[]
for(const f of unique){
 const info=read(path+'evidence/'+f.hash+'.gz')
 assert.equal(f.hash,info.hash);signature??=info.sig;assert.equal(info.sig,signature)
 let t
 for(const [tier,r] of Object.entries(info.rows)){
  if(!r.pairs.length)continue
  const e=material(t??=loadSource(f),byName[tier]).copy.entries
  for(const row of r.pairs){
   const a=e[row.i],b=e[row.j],d=pose(a,b),i=id(a),j=id(b)
   if(!groups.has(i))groups.set(i,new Map())
   const type=groups.get(i)
   if(!type.has(j))type.set(j,new Map())
   const cells=type.get(j),index=cell(...d.slice(0,3).map(x=>Math.floor(x*2)))
   if(!cells.has(index))cells.set(index,new Map())
   const bucket=cells.get(index),key=JSON.stringify(d)
   if(!bucket.has(key))bucket.set(key,{pose:d,files:new Map()})
   records.push({h:f.hash,tier,row,ref:bucket.get(key),name:[a,b].map(x=>cat.classes[x.structure]?.zh||x.structure.split('.').pop())})
   max=Math.max(max,Math.hypot(...d.slice(0,3))+.11)
  }
 }
}
console.log('Pair queries',records.length,'class groups',groups.size,'max radius',max)
let candidates=0
function check(f,es,i,j,m,n){
 const ids=groups.get(m)?.get(n)
 if(!ids)return
 const a=es[i],b=es[j],d=pose(a,b)
 const low=d.slice(0,3).map(x=>Math.floor((x-.101)*2)),high=d.slice(0,3).map(x=>Math.floor((x+.101)*2))
 for(let x=low[0];x<=high[0];x++)for(let y=low[1];y<=high[1];y++)for(let z=low[2];z<=high[2];z++){
  const list=ids.get(cell(x,y,z));if(!list)continue
  for(const ref of list.values()){
   const prev=ref.files.get(f.hash)
   if(prev?.bare||!samePose(ref.pose,d))continue
   const bare=!hasSkin(a)&&!hasSkin(b)
   if(!prev||bare)ref.files.set(f.hash,{...entries.get(f.hash),i,j,bare})
  }
 }
}
const relevant=new Set([...groups.keys(),...[...groups.values()].flatMap(g=>[...g.keys()])])
for(const f of unique){
 const buf=gunzipSync(fs.readFileSync('wikily/cache/gzip/'+f.hash+'.gz'))
 assert.equal(hash(buf),f.hash)
 const es=JSON.parse(buf).entries,k=es.map(id),indices=es.map((e,i)=>i).filter(i=>relevant.has(k[i])).sort((a,b)=>es[a].loc.x-es[b].loc.x)
 for(let a=0;a<indices.length;a++){
  const i=indices[a],p=es[i].loc
  for(let b=a+1;b<indices.length;b++){
   const j=indices[b],q=es[j].loc
   if(q.x-p.x>max)break
   if(Math.abs(q.y-p.y)>max||Math.abs(q.z-p.z)>max)continue
   candidates++
   check(f,es,i,j,k[i],k[j]);check(f,es,j,i,k[j],k[i])
  }
 }
}
const result={},stats={static:0,statWitness:0,fresh:0,freshWitness:0,possible:0,possibleWitness:0}
for(const {h,tier,row,ref,name} of records){
 const list=[...ref.files].filter(([key])=>key!==h).map(([,v])=>v).sort((a,b)=>Number(b.bare)-Number(a.bare)||Number(a.id)-Number(b.id))
 const detail={...row,name,files:list.length,bare:list.filter(x=>x.bare).length,examples:list.slice(0,3)}
 if(row.static){stats.static++;if(list.length)stats.statWitness++}
 if(row.fresh){stats.fresh++;if(list.length)stats.freshWitness++}
 if(row.potential){stats.possible++;if(list.length)stats.possibleWitness++}
 const v=result[h]??={}
 ;(v[tier]??=[]).push(detail)
}
const sample=result[lib.items.find(w=>w.id==='212').files[0].hash]
assert.equal(sample.Metal.filter(x=>x.static&&x.files).length,16)
assert.equal(sample.TEK.filter(x=>x.static&&x.files).length,0)
fs.writeFileSync(path+'corroborated.gz',gzipSync(JSON.stringify(result)))
console.log('Candidates',candidates,'unique sources',unique.length,stats)
