// Search untouched, hash-verified files. A saved placement is evidence of
// coexistence only. The files have no history of construction attempts.
import fs from 'node:fs'
import zlib from 'node:zlib'
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {fileURLToPath} from 'node:url'
import {checkCollisions} from '../collision/collision.js'
import {baseTemplate,hasSkin} from '../exchange/base.js'
import {makeCatalog,upgrade,planUpgrade,tiers} from './convert.js'
import {pose,samePose,sameSide} from './relative.js'
process.chdir(fileURLToPath(new URL('../',import.meta.url)))
const read=f=>JSON.parse(fs.readFileSync(f))
const cat=read('snap/catalog.json'),lib=read('wikily/cache/library.json'),idx=makeCatalog(cat,read('mesh/meshes.json'))
cat.collision=read('collision/shapes.json')
const files=new Map()
for(const w of lib.items)for(const f of w.files){
 if(!f.hash)continue
 if(!files.has(f.hash))files.set(f.hash,{id:w.id,title:w.title,hash:f.hash})
}
const raw=h=>{
 const data=zlib.gunzipSync(fs.readFileSync('wikily/cache/gzip/'+h+'.gz'))
 assert.equal(createHash('sha256').update(data).digest('hex'),h)
 return JSON.parse(data)
}
const excluded=new Set(lib.items.find(w=>w.id==='212').files.map(f=>f.hash))
const source=baseTemplate(raw([...excluded][0]))
const key=h=>h.i+'/'+h.j
const base=new Set(checkCollisions(cat,source.entries).issues.map(key))
const rows=[]
const short=e=>({structure:e.structure,bIsFlipped:!!e.bIsFlipped,variant:e.variant||'None'})
const type=e=>cat.classes[e.structure]?.tag
const family=(a,b)=>[type(a),type(b)].join('|')
const groups=new Map()
for(const target of tiers){
 const a=upgrade(source,planUpgrade(source,idx,{target})).entries
 for(const h of checkCollisions(cat,a).issues.filter(h=>!base.has(key(h)))){
  const x=a[h.i],y=a[h.j],d=pose(x,y)
  let row=rows.find(r=>r.a.structure===x.structure&&r.b.structure===y.structure&&sameSide(r.a,x)&&sameSide(r.b,y)&&samePose(d,r.pose))
  if(!row){
   row={a:short(x),b:short(y),pose:d,target,pairs:[],exact:new Map(),like:new Map()}
   rows.push(row)
   const k=family(x,y)
   if(!groups.has(k))groups.set(k,[])
   groups.get(k).push(row)
  }
  row.pairs.push([h.i,h.j])
 }
}
const relevant=new Set([...groups.keys()].flatMap(k=>k.split('|')))
const distance=Math.ceil(Math.max(...rows.map(t=>Math.hypot(...t.pose.slice(0,3))))+.2)
let checked=0,total=0,tested=0
function tryPair(a,b,i,j,f){
 const list=groups.get(family(a,b))
 if(!list)return
 const d=pose(a,b)
 for(const row of list){
  if(!sameSide(a,row.a)||!sameSide(b,row.b)||!samePose(row.pose,d))continue
  const bare=!hasSkin(a)&&!hasSkin(b)
  for(const map of [row.like,...(a.structure===row.a.structure&&b.structure===row.b.structure?[row.exact]:[])]){
   const prev=map.get(f.hash)
   if(!prev||(!prev.bare&&bare))map.set(f.hash,{...f,i,j,bare})
  }
 }
}
for(const f of files.values()){
 const es=raw(f.hash).entries
 checked++;total+=es.length
 if(excluded.has(f.hash))continue
 const ids=[]
 for(let i=0;i<es.length;i++)if(relevant.has(type(es[i])))ids.push(i)
 ids.sort((i,j)=>es[i].loc.x-es[j].loc.x)
 for(let u=0;u<ids.length;u++){
  const i=ids[u],a=es[i]
  for(let v=u+1;v<ids.length;v++){
   const j=ids[v],b=es[j]
   if(b.loc.x-a.loc.x>distance)break
   if(Math.abs(a.loc.y-b.loc.y)>distance||Math.abs(a.loc.z-b.loc.z)>distance)continue
   tested++
   tryPair(a,b,i,j,f);tryPair(b,a,j,i,f)
  }
 }
}
const pack=map=>{
 const a=[...map.values()].sort((x,y)=>Number(y.bare)-Number(x.bare)||Number(x.id)-Number(y.id))
 return {files:map.size,bare:a.filter(x=>x.bare).length,examples:a.slice(0,3).map(({id,i,j,bare})=>({id,i,j,bare}))}
}
const data={checked,total,excluded:excluded.size,tested,
 rows:rows.map(({a,b,pose,exact,like})=>({a,b,pose,evidence:{exact:pack(exact),family:pack(like)}}))}
console.log('Files / entries / excluded / candidates',checked,total,excluded.size,tested)
for(const {target,pairs,exact,like} of rows)console.log(target,pairs[0].join('/'),pairs.length,'pairs',exact.size,'same class',pack(exact).bare,'bare',like.size,'same tags')
fs.mkdirSync('output/compat',{recursive:true})
fs.writeFileSync('output/compat/witnesses-full.json',JSON.stringify(rows,(_,v)=>v instanceof Map?[...v.values()]:v))
fs.writeFileSync('tiers/witnesses.json',JSON.stringify(data))
