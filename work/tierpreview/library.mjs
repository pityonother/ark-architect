// Prepare the trial build and check how the conservative Stone -> Tek matcher
// behaves across the previously downloaded local archive. Nothing is updated in place.
import fs from 'node:fs'
import {gunzipSync}from 'node:zlib'
import assert from 'node:assert/strict'
import {fileURLToPath} from 'node:url'
import {stoneMap,planUpgrade,upgrade,verifyUpgrade} from './convert.js'
process.chdir(fileURLToPath(new URL('../',import.meta.url)))
const read=f=>JSON.parse(fs.readFileSync(f,'utf8')),lib=read('wikily/cache/library.json'),mesh=read('mesh/meshes.json')
const catalog=read('snap/catalog.json'),db=catalog.classes
const map=stoneMap(catalog,mesh),files={},items=[],stats={read:0,stoneFiles:0,eligible:0,partial:0,stone:0,changed:0,green:0},skips=new Map()
for(const w of lib.items){
 const choices=[]
 for(const f of w.files){
  const h=f.hash
  if(!files[h]){
   const t=JSON.parse(gunzipSync(fs.readFileSync('wikily/cache/gzip/'+h+'.gz')).toString('utf8'))
   const plan=planUpgrade(t,catalog,map)
   const change=plan.swaps.size,n=plan.stone
   assert.equal(t.entries.length,f.n)
   assert.equal(change+plan.skipped,n)
   if(change){
    assert.equal(verifyUpgrade(t,upgrade(t,plan,false),plan,db,false),true)
    assert.equal(verifyUpgrade(t,upgrade(t,plan,true),plan,db,true),true)
    stats.eligible++
   }
   if(n)stats.stoneFiles++
   if(n&&n>change)stats.partial++
   stats.stone+=n;stats.changed+=change;stats.read++;stats.green+=plan.green.size
   for(const [p,count] of plan.unmatched)skips.set(p,(skips.get(p)||0)+count)
   files[h]={n,change,skipped:plan.skipped}
  }
  if(files[h].change)choices.push({hash:h,order:f.order,n:f.n,name:f.name,change:files[h].change,skipped:files[h].skipped})
 }
 if(choices.length)items.push({title:w.title,id:w.id,by:w.by,mode:w.mode,photo:w.photo,files:choices})
}
assert.equal(stats.read,lib.totals.distinct)
stats.verifiedWorks=items.length
console.log(stats)
console.log('Most skipped shapes', [...skips].sort((a,b)=>b[1]-a[1]).slice(0,6).map(([p,n])=>db[p].zh+' '+n))
fs.writeFileSync('tierpreview/eligible.json',JSON.stringify({date:lib.date,items,stats}))

