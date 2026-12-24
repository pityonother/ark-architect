// Local-only completion. The 16 originals and two previously recovered designs stay immutable.
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {existsSync,mkdirSync,readFileSync,renameSync,writeFileSync} from 'node:fs'
import {join,resolve} from 'node:path'
import {fileURLToPath} from 'node:url'
import {ueMatrix} from '../work/collision/collision.js'
import {setColor} from '../work/paint/paint.js'
import {Library} from '../work/skins/library.js'
import {parseBinary} from '../work/exchange/native.js'
import {encodeNative} from '../work/exchange/writer.js'
import {stringifyTemplate} from '../work/exchange/exchange.js'
import {encodeGroupNative} from './group_native.mjs'
import {restore} from './restore_group_skins.mjs'
import * as ancient from './cq_ancient.mjs'
import * as coastal from './cq_coastal.mjs'
import * as match from './cq_match.mjs'

const root=fileURLToPath(new URL('../',import.meta.url))
const src=join(root,'local-data/collections/changqing')
const sha=x=>createHash('sha256').update(x).digest('hex')
const read=f=>JSON.parse(readFileSync(join(root,f)))
const lib=new Library(read('work/output/skins/index/all-catalog.json'),{
 ...read('work/snap/catalog.json').classes,...read('work/output/skins/snap/catalog.json').classes})
const index=readFileSync(join(src,'index.json'))
const rows=JSON.parse(index).items
const originals=new Map(),results=new Map(),actual=new Map()
const fields=['skin','skinId','skinVariant','skinData']
const has=e=>e.skin&&e.skin!=='None'
const primary=t=>t.startsWith('古风')?ancient:['海洋小木屋','简约现代风-1','aaaaaaaaa111222333'].includes(t)?coastal:match
const input=(row,extension)=>readFileSync(join(src,row.native+extension))
for(const row of rows){
 assert.match(row.native,/^[a-f0-9]{64}$/)
 const bytes=input(row,'.template'),json=input(row,'.json')
 assert.equal(sha(bytes),row.native)
 assert.equal(sha(json),row.hash)
 const t=parseBinary(bytes)
 assert.equal(stringifyTemplate(t),json.toString())
 assert.equal(t.name,row.title)
 originals.set(t.name,t)
 actual.set(t.name,row)
}
assert.equal(originals.size,16)

const identity=e=>[e.structure,e.bIsFlipped,e.variant]
const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b)
const position=(a,b,dx,dy,dz)=>Math.hypot(a.loc.x+dx-b.loc.x,a.loc.y+dy-b.loc.y,a.loc.z+dz-b.loc.z)
function rotation(a,b){
 const basis=({pitch,yaw,roll})=>ueMatrix(pitch,yaw,roll)
 const r=basis(a.rot),s=basis(b.rot),dot=r.reduce((v,x,i)=>v+x*s[i],0)
 return Math.acos(Math.min(1,Math.max(-1,(dot-1)/2)))*180/Math.PI
}
// Only one-to-one, same class, same pose. Do not combine two project revisions.
function paired(src,dst,delta){
 const out=new Map(),used=new Set()
 const pool=new Map()
 for(const [j,e] of dst.entries.entries()){
  const key=e.structure
  if(!pool.has(key))pool.set(key,[])
  pool.get(key).push(j)
 }
 for(const [i,e] of src.entries.entries()){
  const ids=pool.get(e.structure)||[]
  const js=ids.filter(j=>{
   const b=dst.entries[j]
   return position(e,b,...delta)<=2&&same(identity(e),identity(b))&&rotation(e,b)<.12
  })
  if(js.length!==1)continue
  const j=js[0]
  if(used.has(j))continue
  used.add(j);out.set(i,j)
 }
 return out
}

const pairs=new Map([
 ['BOOS台',['boss台1356建筑',[0,0,-487.5]]],
 ['古风-1973建筑（地基版）',['古风！',[82,-23,-1552.5]]],
 ['哨塔',['00099',[1191.49,23.45,4537.5]]]
])
const direct=new Map([['++1','+1'],['哨塔','00099']])
const names=new Map([
 ['++1','灯笼廊桥 · 长灯架'],['+1','灯笼廊桥 · 短灯架'],['00099','精灵三塔'],
 ['aaaaaaaaa111222333','粉树庭院'],['BOOS台','BOSS 台 · 1263'],['boss台1356建筑','BOSS 台 · 1356'],
 ['风车—1','风车木屋'],['古风！','古风 · 天花版'],['古风-1973建筑（地基版）','古风 · 地基版']
])
// Isolated CIDs without a path are hints only, not unique identifiers.
function partial(e,t){
 if(!e.skinVariant)return null
 const choices=lib.looks.filter(a=>lib.can(a,e)&&!a.partial&&lib.sets[a.s].cid===e.skinVariant)
 const found=choices.filter(a=>t.entries.some(other=>lib.resolve(other)?.s===a.s))
 return found.length===1?found[0]:null
}
const choices=new Map()
function valid(a,e){return !!a&&lib.can(a,e)&&!a.partial&&lib.resolve(lib.apply(e,a))===a}
function backup(e,t){
 const key=lib.tag(e)
 if(!choices.has(key))choices.set(key,lib.looks.filter(a=>valid(a,e)&&!a.decor&&lib.glass(a)==null))
 const counts=new Map()
 for(const v of t.entries){
  const a=lib.resolve(v)
  if(a)counts.set(a.s,(counts.get(a.s)||0)+1)
 }
 const score=a=>(counts.get(a.s)||0)*100+Number(a.n===0)*5+Number(lib.observedCount(lib.apply(e,a))>0)*2
 return choices.get(key).filter(a=>counts.has(a.s)).sort((a,b)=>score(b)-score(a))[0]
}

function build(name){
 if(results.has(name))return results.get(name)
 const base=originals.get(name),t=structuredClone(base),recipe=primary(name)
 const changes=[],kept=[],restored=new Map(),counts={original:0,exact:0,inferred:0,protected:0,unsupported:0}
 const pair=pairs.get(name),linked=pair&&build(pair[0]),relations=pair?paired(base,linked.t,pair[1]):new Map()
 const donor=direct.get(name)
 if(donor){
  const restoredBase=restore(base,originals.get(donor))
  for(const r of restoredBase.transfers){
   t.entries[r.to-1]=restoredBase.t.entries[r.to-1]
   restored.set(r.to-1,r.from-1)
  }
 }
 const seed=structuredClone(t)
 const mods=new Map()
 const context={originals,results}
 const detail=(i,e,source,why)=>{
  const a=lib.resolve(e)
  assert(a,'无法解析 '+name+' #'+(i+1))
  const set=lib.sets[a.s]
  const key=set.plugin+' · '+(set.id||'内置')
  mods.set(key,(mods.get(key)||0)+1)
  counts[source]++
  if(source==='original')return
  changes.push({part:i+1,host:e.structure.split('.').at(-1),source,why,
   plugin:set.plugin,skinId:e.skinId,series:e.skinVariant,variant:a.n,parameters:e.skinData.stringParams})
 }
 for(const [i,e] of base.entries.entries()){
  if(has(e)){detail(i,e,'original');continue}
  if(restored.has(i)){
   detail(i,t.entries[i],'exact',donor+' #'+(restored.get(i)+1)+' 同类同姿态')
   continue
  }
  if(lib.protected(e)){counts.protected++;kept.push([i+1,'保留温室']);continue}
  const j=relations.get(i)
  if(j!=null&&has(linked.t.entries[j])){
   const source=has(originals.get(pair[0]).entries[j])?'exact':'inferred'
   const from=linked.t.entries[j]
   for(const k of fields)t.entries[i][k]=structuredClone(from[k])
   detail(i,t.entries[i],source,pair[0]+' #'+(j+1)+(source==='exact'?' 位置、类型与姿态对位':' 同位沿用推定搭配'))
   continue
  }
  let a=partial(e,base),why=a?'残留系列号与本建筑已有模组交叉匹配':''
  if(!a){
   a=recipe.pick(seed.entries[i],i,seed,lib,context)
   why=recipe.evidence?.(e,i,seed,lib,a)||(recipe===ancient?'参照古风！留存的东方建筑系列与构件形状':'参考同类构件、外形与本机变体')
  }
  if(!valid(a,e)){
   a=backup(e,seed);why='同建筑已有系列的同类构件'
  }
  if(!valid(a,e)){
   counts.unsupported++
   kept.push([i+1,'本机无适配外观 '+e.structure.split('.').at(-1)])
   continue
  }
  t.entries[i]=lib.apply(t.entries[i],a)
  detail(i,t.entries[i],'inferred',why)
 }
 const title=(names.get(name)||name)+' · 补肤'
 t.name=title
 const n=t.entries.length
 assert.equal(Object.values(counts).reduce((a,b)=>a+b),n)
 const reverse=structuredClone(t)
 reverse.name=base.name
 for(const {part} of changes){
  const i=part-1
  assert(!has(base.entries[i]))
  for(const k of fields)reverse.entries[i][k]=base.entries[i][k]
 }
 assert.deepEqual(reverse,base)
 const bytes=encodeGroupNative(t)
 assert.deepEqual(parseBinary(encodeNative(t)),t)
 assert.deepEqual(parseBinary(bytes),t)
 const json=stringifyTemplate(t),hash=sha(json),native=sha(bytes)
 const count=changes.length,from={base:name,...counts,originalCount:counts.original,original:actual.get(name).native,count,
  note:'原有 '+counts.original+' 件，其他原件对位找回 '+counts.exact+' 件，推定搭配 '+counts.inferred+' 件。'+
   (counts.protected?'温室 '+counts.protected+' 件保留。':'')+(counts.unsupported?'未匹配 '+counts.unsupported+' 件保留基础外观。':'')}
 const item={title,creator:t.creator,n,native,hash,aliases:[title+'.template'],from}
 const data={item,t,bytes,json,changes,kept,mods:Object.fromEntries(mods),overlap:relations.size}
 results.set(name,data)
 console.log(name,n,'原有',counts.original,'对位',counts.exact,'推定',counts.inferred,'保留',kept.length,'共位',relations.size)
 return data
}

export function complete(folder){
 const all=rows.map(r=>build(r.title))
 const audit=all.map(({item,changes,kept,mods,overlap})=>({...item,mods,kept,overlap,changes}))
 const entries=all.map(x=>x.item)
 const sums=Object.fromEntries(['original','exact','inferred','protected','unsupported'].map(k=>[k,entries.reduce((s,row)=>s+row.from[k==='original'?'originalCount':k],0)]))
 console.log(sums)
 for(const x of audit)if(x.kept.length>x.from.protected)console.log('未匹配',x.title,x.kept.filter(a=>a[1]!=='保留温室').slice(0,5))
 assert.equal(sums.original,10787)
 assert.equal(sums.protected,33)
 assert.equal(sums.unsupported,1)
 assert.equal(sums.exact+sums.inferred,7173)
 assert.equal(sha(readFileSync(join(src,'index.json'))),sha(index))
 for(const row of rows)assert.equal(sha(input(row,'.template')),row.native)
 if(!folder)return
 mkdirSync(folder,{recursive:true})
 function write(name,data){
  const dest=join(folder,name)
  if(existsSync(dest)){
   if(sha(readFileSync(dest))===sha(data))return
   assert(!name.endsWith('.template')&&!/^[0-9a-f]{64}\.json$/.test(name))
   const previous=join(folder,'history',sha(readFileSync(dest)))
   mkdirSync(previous,{recursive:true})
   writeFileSync(join(previous,name),readFileSync(dest))
  }
  writeFileSync(dest+'.part',data)
  renameSync(dest+'.part',dest)
 }
 for(const {item,bytes,json} of all){
  write(item.native+'.template',bytes)
  write(item.native+'.json',json)
 }
 // Keep a separate, optional color study. The 16 paired files are skin-only.
 const villa=results.get('简约现代风-1')
 const variant=structuredClone(villa.t),changed=[]
 for(const [i,e] of variant.entries.entries()){
  const palette=coastal.colors(e,i,originals.get('简约现代风-1'),lib,lib.resolve(e))
  for(const [slot,id] of Object.entries(palette)){
   assert(setColor(e,Number(slot),id));changed.push(i+1)
  }
 }
 assert.equal(changed.length,86)
 variant.name='简约现代风 · 橙梁配色参考'
 const colored=encodeGroupNative(variant)
 assert.deepEqual(parseBinary(encodeNative(variant)),variant)
 const extra={title:variant.name,native:sha(colored),changed,dye:12}
 write(extra.native+'.template',colored)
 write('audit.json',JSON.stringify({sums,audit,extra},null,2))
 write('index.json',JSON.stringify({source:sha(index),items:entries},null,2))
}

if(process.argv[1]&&resolve(process.argv[1])===fileURLToPath(import.meta.url))
 complete(process.argv.includes('--publish')?src+'-completed':null)
