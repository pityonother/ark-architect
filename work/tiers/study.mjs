import fs from 'node:fs'
import zlib from 'node:zlib'
import assert from 'node:assert/strict'
import {fileURLToPath} from 'node:url'
import {createHash} from 'node:crypto'
import {baseTemplate,hasSkin} from '../exchange/base.js'
import {parseTemplate,stringifyTemplate} from '../exchange/exchange.js'
import {makeCatalog,available,planUpgrade,plansFor,upgrade,verifyUpgrade,serialize,suffix,tiers,ids,archive,ALL} from './convert.js'
process.chdir(fileURLToPath(new URL('../',import.meta.url)))
const read=f=>JSON.parse(fs.readFileSync(f,'utf8')),dst='../outputs/Lookout-Materials/'
const lib=read('wikily/cache/library.json'),catalog=read('snap/catalog.json'),mesh=read('mesh/meshes.json'),db=catalog.classes
const work=lib.items.find(x=>x.id==='161'),f=work.files[0]
const raw=zlib.gunzipSync(fs.readFileSync('wikily/cache/gzip/'+f.hash+'.gz'))
assert.equal(createHash('sha256').update(raw).digest('hex'),f.hash)
const original=baseTemplate(parseTemplate(raw.toString('utf8'))),index=makeCatalog(catalog,mesh),plans=plansFor(original,index,{source:'石制'})
import {audit} from '../snap/audit.js'
import {analyze} from '../order/analyze.js'
import {unzipSync} from 'fflate'
catalog.collision=read('collision/shapes.json')
fs.mkdirSync(dst,{recursive:true})
const originalName='Lookout-original-161.json'
if(fs.existsSync(dst+originalName))assert.equal(Buffer.compare(fs.readFileSync(dst+originalName),raw),0)
else fs.writeFileSync(dst+originalName,raw)
fs.writeFileSync(dst+'Lookout-base.json',stringifyTemplate(original))
const cnt=a=>a.reduce((s,r)=>{s[r.state]=(s[r.state]||0)+1;return s},{})
async function evaluate(t){
 const snaps=await audit(catalog,t.entries),a=await analyze(catalog,t.entries,snaps)
 const c=a.collisions,p=a.plan
 const summary={snap:cnt(snaps),support:cnt(a.support),hits:cnt(c.issues),checked:c.checked,unknown:c.unknown.length,truncated:c.truncated,batches:p.batches.length,pending:p.pending.length}
 return {summary,snaps,support:a.support,links:a.links,parents:a.parents,collisions:c.issues,pending:p.pending,order:p.order,batches:p.batches}
}
const before=await evaluate(original)
console.log('Original',JSON.stringify(before.summary))
const stats={total:original.entries.length,green:plans['泰克'].green.size,scope:plans['泰克'].inspected}
const report={title:work.title,creator:work.by,id:work.id,sha256:f.hash,stats,before:before.summary,baseHits:before.collisions,materials:{}}
const variants={}
// No alternate cosmetic variants are emitted.
const diffs=(a,b,fn=x=>x)=>Array.from({length:Math.max(a.length,b.length)},(_,i)=>i).filter(i=>JSON.stringify(fn(a[i]))!==JSON.stringify(fn(b[i]))).length
const pair=o=>Math.min(o.i,o.j)+'_'+Math.max(o.i,o.j)+'_'+o.state
const additions=(a,b)=>{const prev=new Set(a.map(pair));return b.filter(x=>!prev.has(pair(x)))}
for(const tier of tiers){
 const pl=plans[tier]
 assert.equal(pl.green.size,166);assert.equal(pl.held,0)
 assert.equal(pl.swaps.size,tier==='石制'?0:963)
 {
  const p=pl
  const s=serialize(original,p,index),ret=parseTemplate(s)
  assert.equal(ret.entries.length,1129)
  assert.deepEqual(ret.snapOverrides,original.snapOverrides)
  assert.deepEqual(ret.entries.map(x=>[x.loc,x.rot,x.bIsFlipped,x.colors,x.variant]),original.entries.map(x=>[x.loc,x.rot,x.bIsFlipped,x.colors,x.variant]))
  for(const i of p.green)assert.deepEqual(ret.entries[i],original.entries[i])
  for(const [i,q] of p.swaps){
   const from=original.entries[i].structure
   assert.equal(db[from].snaps,db[q].snaps)
   assert.equal(db[from].base,db[q].base)
   assert.deepEqual({...ret.entries[i],structure:from},original.entries[i])
  }
  assert.ok(!ret.entries.some((e,i)=>!p.green.has(i)&&hasSkin(e)))
  const name='Lookout'+suffix(p)
  fs.writeFileSync(dst+name,s);variants[name]=s
 }
 const after=await evaluate(upgrade(original,pl))
 const changes={snapState:diffs(before.snaps,after.snaps,x=>x?.state),supportState:diffs(before.support,after.support,x=>x?.state),
   links:diffs(before.links,after.links),parents:diffs(before.parents,after.parents),order:diffs(before.order,after.order),
   batches:diffs(before.batches,after.batches),newPending:after.pending.filter(i=>!before.pending.includes(i)).length,resolved:before.pending.filter(i=>!after.pending.includes(i)).length}
 const added=additions(before.collisions,after.collisions),removed=additions(after.collisions,before.collisions)
 const depths=new Map(before.collisions.map(x=>[pair(x),x.depth]))
 const altered=after.collisions.filter(x=>depths.has(pair(x))&&depths.get(pair(x))!==x.depth)
 console.log(tier,pl.swaps.size,JSON.stringify(after.summary),'added',added.length,'removed',removed.length,'altered',altered.length,'changes',JSON.stringify(changes))
 report.materials[tier]={id:ids[tier],total:pl.swaps.size,skipped:pl.skipped,types:pl.types.size,replaced:pl.replaced,after:after.summary,changes,added,removed,altered,hits:after.collisions,pending:after.pending,mappings:[...pl.types.values()]}
}
{
 const bundle=archive(original,plans,index,'Lookout')
 const extracted=unzipSync(bundle.bytes)
 assert.equal(Object.keys(extracted).length,bundle.copies+2)
 assert.equal(Buffer.from(extracted['Lookout-base.json']).toString('utf8'),stringifyTemplate(original))
 for(const [name,buf]of Object.entries(extracted))if(name.endsWith('.json')&&name!=='Lookout-base.json')assert.equal(variants[name],Buffer.from(buf).toString('utf8'))
}
fs.writeFileSync('tiers/report.json',JSON.stringify(report,null,2))
console.log('Ready',Object.keys(variants).length,'variants and untouched original.')

