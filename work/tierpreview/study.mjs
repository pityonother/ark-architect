import fs from 'node:fs'
import zlib from 'node:zlib'
import assert from 'node:assert/strict'
import {fileURLToPath} from 'node:url'
import {createHash} from 'node:crypto'
import {stoneMap,planUpgrade,upgrade,verifyUpgrade} from './convert.js'
import {parseTemplate,stringifyTemplate} from '../exchange/exchange.js'
import {audit} from '../snap/audit.js'
import {analyze} from '../order/analyze.js'
process.chdir(fileURLToPath(new URL('../',import.meta.url)))
const read=f=>JSON.parse(fs.readFileSync(f,'utf8')),dst='../outputs/Lookout-Tek/'
fs.mkdirSync(dst,{recursive:true})
const lib=read('wikily/cache/library.json'),catalog=read('snap/catalog.json'),mesh=read('mesh/meshes.json'),db=catalog.classes
catalog.collision=read('collision/shapes.json')
const work=lib.items.find(x=>x.id==='161'),f=work.files[0]
const raw=zlib.gunzipSync(fs.readFileSync('wikily/cache/gzip/'+f.hash+'.gz'))
assert.equal(createHash('sha256').update(raw).digest('hex'),f.hash)
const original=parseTemplate(raw.toString('utf8')),mapping=stoneMap(catalog,mesh),plan=planUpgrade(original,catalog,mapping)
console.log('Lookup',mapping.size,'stone',plan.stone,'green',plan.green.size,'chosen',plan.swaps.size,'skins',plan.skins,'types',plan.types.size)
console.log([...plan.unmatched].map(([p,n])=>[db[p]?.zh,n]))
assert.equal(plan.swaps.size,963)
assert.equal(plan.green.size,166)
assert.equal(plan.skins,906)
const outputs=[original]
for(const keep of [false,true]){
 const copy=upgrade(original,plan,keep)
 const out=stringifyTemplate(copy)
 const ret=parseTemplate(out)
 verifyUpgrade(original,ret,plan,db,keep)
 assert.deepEqual(ret.entries.map(x=>[x.loc,x.rot,x.bIsFlipped,x.colors,x.variant]),original.entries.map(x=>[x.loc,x.rot,x.bIsFlipped,x.colors,x.variant]))
 assert.deepEqual(original.snapOverrides,ret.snapOverrides)
 for(const i of plan.green)assert.deepEqual(ret.entries[i],original.entries[i])
 for(const [i,q] of plan.swaps){
   const p=original.entries[i].structure
   assert.equal(db[p].snaps,db[q].snaps)
   assert.equal(db[p].base,db[q].base)
   if(keep)assert.deepEqual({...ret.entries[i],structure:p},original.entries[i])
 }
 fs.writeFileSync(dst+(keep?'Lookout-TEK-keep-skins.json':'Lookout-TEK.json'),out)
 outputs.push(ret)
}
fs.writeFileSync(dst+'Lookout-original-161.json',raw)
const cnt=a=>a.reduce((s,r)=>{s[r.state]=(s[r.state]||0)+1;return s},{})
async function evaluate(t){
 const snaps=await audit(catalog,t.entries),a=await analyze(catalog,t.entries,snaps)
 const c=a.collisions,p=a.plan
 const summary={snap:cnt(snaps),support:cnt(a.support),hits:cnt(c.issues),checked:c.checked,unknown:c.unknown.length,truncated:c.truncated,batches:p.batches.length,pending:p.pending.length}
 console.log(t.entries[0].structure.split('.').pop(),summary)
 return {summary,snaps,support:a.support,links:a.links,parents:a.parents,collisions:c.issues,pending:p.pending,order:p.order,batches:p.batches}
}
const before=await evaluate(original),after=await evaluate(outputs[1])
const diffs=(a,b,fn=x=>x)=>a.reduce((out,x,i)=>{if(JSON.stringify(fn(x))!==JSON.stringify(fn(b[i])))out.push(i);return out},[])
const ch={snapState:diffs(before.snaps,after.snaps,x=>x.state),supportState:diffs(before.support,after.support,x=>x.state),
    links:diffs(before.links,after.links),parents:diffs(before.parents,after.parents),order:diffs(before.order,after.order),
    batches:diffs(before.batches,after.batches),newPending:after.pending.filter(i=>!before.pending.includes(i)),resolved:before.pending.filter(i=>!after.pending.includes(i))}
const pair=o=>o.i+'_'+o.j+'_'+o.state
const additions=(a,b)=>{const prev=new Set(a.map(pair));return b.filter(x=>!prev.has(pair(x)))}
const added=additions(before.collisions,after.collisions),removed=additions(after.collisions,before.collisions)
const changes=Object.fromEntries(Object.entries(ch).map(([k,r])=>[k,r.length]))
console.log('Changed',changes,'collision counts',cnt(added),cnt(removed))
console.log('examples',JSON.stringify(added.slice(0,2)).slice(0,430))
const metadata={title:work.title,creator:work.by,id:work.id,sha256:f.hash,stats:{total:original.entries.length,swaps:plan.swaps.size,green:plan.green.size,types:plan.types.size,skins:plan.skins},
  before:before.summary,after:after.summary,changes,added:cnt(added),removed:cnt(removed),mappings:[...plan.types.values()],protected:[...plan.protectedTypes]}
fs.writeFileSync('tierpreview/report.json',JSON.stringify(metadata,null,2))
fs.writeFileSync('tierpreview/delta.json',JSON.stringify({ch,added,removed,old:before.collisions,new:after.collisions,pending:after.pending}))

