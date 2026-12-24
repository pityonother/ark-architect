// Generate independent, editable art-direction studies from the local color studies.
// node tools/cq_design.mjs [--publish] [--subset=1,2] (subsets are previews only)
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {existsSync,mkdirSync,readFileSync,renameSync,writeFileSync} from 'node:fs'
import {join} from 'node:path'
import {fileURLToPath} from 'node:url'
import {setColor,palette} from '../work/paint/paint.js'
import {partsFor} from '../work/atelier/styles.js'
import {Library} from '../work/skins/library.js'
import {parseBinary} from '../work/exchange/native.js'
import {encodeNative} from '../work/exchange/writer.js'
import {stringifyTemplate} from '../work/exchange/exchange.js'
import {encodeGroupNative} from './group_native.mjs'

const root=fileURLToPath(new URL('../',import.meta.url))
const src=join(root,'local-data/collections/changqing'),parent=src+'-video'
const publish=process.argv.includes('--publish')
const dest=publish?src+'-design':join(root,'work/output/cq-design/draft')
const ids=process.argv.find(x=>x.startsWith('--subset='))?.split('=')[1].split(',').map(Number)
if(publish)assert(!ids)
const sha=x=>createHash('sha256').update(x).digest('hex')
const read=f=>JSON.parse(readFileSync(join(root,f)))
const cache='work/output/skins/index/'
const lib=new Library(read(cache+'all-catalog.json'),{
 ...read('work/snap/catalog.json').classes,...read('work/output/skins/snap/catalog.json').classes})
const regions=read(cache+'frontier-colors/index.json')
assert.equal(regions.catalogHash,sha(readFileSync(join(root,cache,'all-catalog.json'))))
for(const k of Object.keys(regions.models))lib.cat.models[k].dyeUV=1
for(const [k,m] of Object.entries(regions.materials))lib.cat.materials[k].regions=m
const input=readFileSync(join(parent,'index.json')),prev=JSON.parse(input)
assert.equal(prev.source,sha(readFileSync(join(src,'index.json'))))
assert.equal(prev.items.length,16)
const files={garden:[1,2,4,10,11,14],realms:[5,7,9],towers:[3,6,8,12],villa:[13,15,16]}
const series=new Map()
for(const [key,ns] of Object.entries(files)){
 if(ids&&!ids.some(id=>ns.includes(id)))continue
 const mod=await import('./cq_design_'+key+'.mjs')
 for(const n of ns)series.set(n,mod)
}
const inc=(c,k)=>c[k]=(c[k]||0)+1
const bse=e=>e.skinData.stringParams.filter(x=>x.startsWith('BSE^'))
const signature=e=>[e.skinId,e.skinVariant,lib.resolve(e)?.n??null]
const fields=['skin','skinId','skinVariant','skinData','colors']
const official=a=>!!(a&&lib.sets[a.s].builtin)
function build(row,id){
 const mod=series.get(id)
 const [theme,exterior,interior]=mod.themes[id]
 const bytes=readFileSync(join(parent,row.native+'.template'))
 assert.equal(sha(bytes),row.native)
 assert.equal(sha(readFileSync(join(parent,row.native+'.json'))),row.hash)
 const orig=parseBinary(bytes)
 assert.equal(sha(stringifyTemplate(orig)),row.hash)
 const t=structuredClone(orig),styles={},zones={},colors={},changes=[]
 let resolved=0,lookCount=0,colorCount=0,surface=0,builtin=0,left=0,transforms=0
 for(const [i,e] of orig.entries.entries()){
  const old=lib.resolve(e),tag=lib.tag(e)
  if(official(old))builtin++
  const plan=old&&!lib.protected(e)?mod.design(e,i,orig,lib,id):null
  let out=t.entries[i]
  if(plan){
   const {look,dyes,zone}=plan
   if(look&&look!==old){
    // These partial catalog entries were inspected in the rendered scenes.
    const target=lib.sets[look.s]
    const elvenTile=target.id===1376200&&target.cid===1&&look.n===0&&/^Ceiling_(Square|Triangle)$/.test(tag)
    const lantern=tag==='Light_Tek'&&look.s===old.s&&look.fx?.some(f=>f.kind==='lamp')
    assert(lib.can(look,e)&&(!look.partial||elvenTile||lantern),'unsupported '+[id,i,tag,look.s,look.n])
    out=lib.apply(out,look)
    const set=lib.sets[look.s]
    if(bse(e).length&&!bse(out).length){
     // Only reuse an existing decoration transform on compatible same-mod variants.
     assert(set.scale&&set.id===e.skinId&&lib.box(e))
     out.skinData.stringParams.push(...bse(e))
    }
    assert.equal(lib.resolve(out)?.id,look.id,'skin lookup '+[id,i,tag])
   }
   out.colors=[]
   const slots=partsFor(out,lib).map(p=>p.slot)
   for(const [k,c] of Object.entries(dyes||{})){
    assert(slots.includes(+k)&&c>0&&setColor(out,+k,c),'unpaintable '+[id,i,tag,k,c])
   }
   t.entries[i]=out
   const didLook=lib.resolve(out)!==old,didColor=out.colors.join()!==e.colors.join()
   if(didLook||didColor){
    assert(zone)
    if(didLook)lookCount++
    if(didColor)colorCount++
    if(/^(Floor|Ceiling|Beam)_/.test(tag))surface++
    inc(zones,zone)
    changes.push({part:i+1,tag,zone,before:signature(e),after:signature(out),colors:out.colors})
   }
  }
  assert.deepEqual(bse(out),bse(e))
  if(bse(e).length)transforms++
  if(lib.protected(e)||!old)assert.deepEqual(out,e)
  const a=lib.resolve(out)
  assert.equal(!!a,!!old)
  if(!a)continue
  resolved++
  if(official(a))left++
  inc(styles,lib.sets[a.s].plugin+' / '+out.skinVariant+' / VRT '+a.n)
  for(const color of out.colors)if(color)inc(colors,color)
 }
 assert(changes.length>0,'no redesign '+id)
 assert.equal(resolved,row.from.originalCount+row.from.count)
 assert.equal(sha(stringifyTemplate(orig)),row.hash,'recipe mutated its input')
 const base=row.title.split(' · ').slice(0,-1).join(' · ')
 const title=t.name=theme+' · '+base
 const back=structuredClone(t)
 back.name=orig.name
 for(const {part} of changes)for(const k of fields)back.entries[part-1][k]=orig.entries[part-1][k]
 assert.deepEqual(back,orig)
 const source=readFileSync(join(src,row.from.original+'.template'))
 assert.equal(sha(source),row.from.original)
 const group=parseBinary(source)
 const layout=entry=>Object.fromEntries(Object.entries(entry).filter(([k])=>!fields.includes(k)))
 assert.deepEqual(t.entries.map(layout),group.entries.map(layout))
 for(const [i,e] of group.entries.entries()){
  if(lib.protected(e)||!lib.resolve(t.entries[i]))assert.deepEqual(t.entries[i],e)
 }
 const data=encodeGroupNative(t)
 assert.deepEqual(parseBinary(encodeNative(t)),t)
 assert.deepEqual(parseBinary(data),t)
 const native=sha(data),json=stringifyTemplate(t),hash=sha(json)
 const from={...row.from,base:row.from.base,parent:row.native,theme,status:'工坊原创改造',
  note:exterior+' '+interior,colorCount,lookCount,changed:changes.length,builtin,left,surface}
 const item={title,creator:t.creator,n:t.entries.length,native,hash,aliases:[title+'.template',row.title],from}
 console.log(id,title,'changed',changes.length,'looks',lookCount,'dyes',colorCount,'stock',builtin,'->',left)
 return {item,data,json,audit:{id,...item,base,exterior,interior,styles,zones,colors,transforms,changes}}
}
const batch=prev.items.map((r,i)=>!ids||ids.includes(i+1)?build(r,i+1):null)
const audit=batch.filter(Boolean).map(r=>r.audit)
const sum=f=>audit.reduce((s,a)=>s+f(a),0)
const totals={pieces:sum(a=>a.n),changed:sum(a=>a.from.changed),looks:sum(a=>a.from.lookCount),
 color:sum(a=>a.from.colorCount),builtin:sum(a=>a.from.builtin),left:sum(a=>a.from.left),
 surfaces:sum(a=>a.from.surface),bse:sum(a=>a.transforms)}
console.log(totals)
if(!ids){
 assert.equal(totals.pieces,17994)
 assert.equal(totals.bse,157)
 assert.equal(sum(a=>a.from.protected),33)
}
mkdirSync(dest,{recursive:true})
function write(name,content){
 const file=join(dest,name)
 if(existsSync(file)){
  const old=readFileSync(file)
  if(sha(old)===sha(content))return
  assert(['index.json','audit.json'].includes(name))
  if(publish){
   const folder=join(dest,'history',sha(old))
   mkdirSync(folder,{recursive:true})
   writeFileSync(join(folder,name),old)
  }
 }
 writeFileSync(file+'.part',content)
 renameSync(file+'.part',file)
}
for(const {item,data,json} of batch.filter(Boolean)){
 write(item.native+'.template',data)
 write(item.native+'.json',json)
}
const legend=palette.filter(c=>c&&audit.some(a=>a.colors[c.id])).map(({id,zh,hex})=>({id,zh,hex}))
write('audit.json',JSON.stringify({totals,legend,audit},null,1))
write('index.json',JSON.stringify({source:prev.source,parent:sha(input),items:batch.map(x=>x?.item??null)},null,1))
