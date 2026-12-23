import fs from 'node:fs'
import zlib from 'node:zlib'
import assert from 'node:assert/strict'
import {fileURLToPath} from 'node:url'
import {createHash} from 'node:crypto'
import {baseTemplate,hasSkin} from '../exchange/base.js'
import {parseTemplate,stringifyTemplate} from '../exchange/exchange.js'
import {makeCatalog,isProtected,profile,unifiedTier,plansFor,upgrade,verifyUpgrade,tiers} from './convert.js'
process.chdir(fileURLToPath(new URL('../',import.meta.url)))
const read=f=>JSON.parse(fs.readFileSync(f,'utf8'))
const lib=read('wikily/cache/library.json'),catalog=read('snap/catalog.json'),mesh=read('mesh/meshes.json')
const index=makeCatalog(catalog,mesh)
// Verify conservation against every file in the local Wikily archive.
// Keep protected-only and facility-only files accessible for a base export.
const files={},items=[],stats={read:0,usable:0,works:0,templates:0,tests:0,entries:0,protected:0,
 mixed:0,complete:0,partial:0,skins:0,protectedSkins:0,skinnedFiles:0,fixed:0,eligible:0,converted:0,byTier:{}}
const dir='wikily/cache/unified/'
fs.mkdirSync(dir,{recursive:true})
for(const t of tiers)stats.byTier[t]={files:0,swaps:0,unmatched:0}
for(const w of lib.items){
 const choices=[]
 for(const f of w.files){
  const h=f.hash
  if(!files[h]){
   const buf=zlib.gunzipSync(fs.readFileSync('wikily/cache/gzip/'+h+'.gz'))
   assert.equal(createHash('sha256').update(buf).digest('hex'),h)
   const raw=parseTemplate(buf.toString('utf8')),t=baseTemplate(raw)
   const {sources,count,green,other}=profile(t,index)
   const skins=raw.entries.filter(hasSkin).length
   assert.equal(t.entries.length,f.n)
   assert.equal(count+green+other,f.n)
   const protectedSkins=t.entries.filter(hasSkin).length
   stats.protectedSkins+=protectedSkins
   for(const [i,e] of t.entries.entries()){
    if(isProtected(e.structure,index.db[e.structure]))assert.equal(e,raw.entries[i])
    else assert.ok(!hasSkin(e))
   }
   const plans=plansFor(t,index),level=unifiedTier(sources,plans),choice=level?plans[level]:null
   let best=0
   for(const pl of Object.values(plans)){
    assert.equal(pl.swaps.size+pl.skipped,pl.inspected)
    assert.equal(pl.inspected+pl.same,count)
    assert.equal(pl.green.size,green)
    const stat=stats.byTier[pl.target]
    stat.unmatched+=pl.skipped
    if(pl.swaps.size){stat.files++;stat.swaps+=pl.swaps.size}
    best=Math.max(pl.swaps.size,best)
    verifyUpgrade(t,upgrade(t,pl),pl,index);stats.tests++
   }
   const output=choice?upgrade(t,choice):t
   const content=stringifyTemplate(output),out=parseTemplate(content)
   if(choice)verifyUpgrade(t,out,choice,index)
   else assert.ok(stringifyTemplate(out)===stringifyTemplate(t),h) // JSON serializes -0 as 0
   const from=choice?.replaced||0,left=choice?.skipped||0
   if(sources.length>1){stats.mixed++;if(left)stats.partial++;else stats.complete++}
   if(best)stats.usable++
   if(skins)stats.skinnedFiles++
   stats.read++;stats.entries+=f.n;stats.protected+=green;stats.skins+=skins
   stats.fixed+=other;stats.eligible+=count;stats.converted+=from
   if(stats.read%300===0)console.log('Tested',stats.read)
   const digest=createHash('sha256').update(content).digest('hex')
   fs.writeFileSync(dir+h+'.json',content)
   files[h]={count,sources,green,other,level,from,left,skins,protectedSkins,digest,best}
  }
  const d=files[h]
  choices.push({hash:h,order:f.order,n:f.n,name:f.name,...d})
  stats.templates++
 }
 if(choices.length)items.push({title:w.title,id:w.id,by:w.by,mode:w.mode,photo:w.photo,files:choices})
}
assert.equal(stats.read,lib.totals.distinct)
stats.works=items.length
assert.equal(stats.works,lib.totals.works)
assert.equal(stats.templates,lib.totals.parts)
console.log(stats)
fs.writeFileSync('tiers/eligible.json',JSON.stringify({date:lib.date,items,stats}))
