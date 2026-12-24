// node tools/cq_join_boss.mjs
// Combine the two Chinese files in the taller template's coordinate frame.
// The English arena is a distinct building and has no role here.
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {readFileSync,mkdirSync,writeFileSync} from 'node:fs'
import {fileURLToPath} from 'node:url'
import {parseBinary} from '../work/exchange/native.js'
import {stringifyTemplate} from '../work/exchange/exchange.js'
import {encodeGroupNative} from './group_native.mjs'

const root=fileURLToPath(new URL('../',import.meta.url))
const original=root+'local-data/collections/changqing/'
const designed=root+'local-data/collections/changqing-design/'
const output=root+'work/output/cq-pie/'
const digest=b=>createHash('sha256').update(b).digest('hex')
const manifest=JSON.parse(readFileSync(designed+'index.json'))
assert.equal(manifest.source,digest(readFileSync(original+'index.json')))

function read(folder,hash){
 const bytes=readFileSync(folder+hash+'.template')
 assert.equal(digest(bytes),hash)
 return parseBinary(bytes)
}
const fields=['structure','variant','bIsFlipped','containerName','miscEntryData']
function load(number,name,n){
 const row=manifest.items[number-1]
 const t=read(designed,row.native),src=read(original,row.from.original)
 assert.equal(digest(stringifyTemplate(t)),row.hash)
 assert.equal(src.name,name)
 assert.equal(t.entries.length,n)
 assert.equal(src.entries.length,n)
 for(const [i,e] of src.entries.entries())
  for(const k of [...fields,'loc','rot'])assert.deepEqual(t.entries[i][k],e[k])
 return {t,source:{number,name,count:n,original:row.from.original,design:row.native}}
}
const a=load(6,'BOOS台',1263),b=load(8,'boss台1356建筑',1356)
const axis=['x','y','z'],rot=['pitch','yaw','roll']
const offset=Object.fromEntries(axis.map(k=>[k,b.t.entries[0].loc[k]-a.t.entries[0].loc[k]]))
assert.deepEqual(offset,{x:0,y:0,z:-487.5})
const matches=new Map(),exceptions=[]
let maxCm=0,maxDegrees=0
for(const [i,e] of a.t.entries.entries()){
 const candidates=[]
 for(const [j,f] of b.t.entries.entries()){
  if(!fields.every(k=>e[k]===f[k]))continue
  const cm=Math.hypot(...axis.map(k=>f.loc[k]-e.loc[k]-offset[k]))
  const deg=Math.max(...rot.map(k=>Math.abs(f.rot[k]-e.rot[k])))
  if(cm<=1e-6&&deg<=1e-6)candidates.push({j,f,cm,deg})
 }
 assert.equal(candidates.length,1,'non-unique pose at #6 part '+(i+1))
 const [{j,f,cm,deg}]=candidates
 assert(!matches.has(j))
 matches.set(j,i)
 maxCm=Math.max(maxCm,cm)
 maxDegrees=Math.max(maxDegrees,deg)
 for(const k of ['skin','skinId','skinVariant','colors'])assert.deepEqual(e[k],f[k])
 if(i===0){
  assert.equal(j,0)
  assert.deepEqual(e.skinData.stringParams,[])
  assert.deepEqual(f.skinData,{...e.skinData,stringParams:['BSE^0|0|0|1']})
  exceptions.push({part:j+1,retained:f.skinData.stringParams})
 }else assert.deepEqual(e.skinData,f.skinData)
}
assert.equal(matches.size,1263)
const extras=[],types={}
const t={...b.t,name:'赤羽曜轮 · BOSS 台合一',entries:[]}
for(const [j,e] of b.t.entries.entries()){
 const i=matches.get(j)
 if(i===undefined){
  const type=e.structure.split('.').at(-1)
  types[type]=(types[type]||0)+1
  extras.push(j+1)
  t.entries.push(e)
 }else{
  // Retain #8's native order and full precision even for sub-picoradian differences.
  t.entries.push({...a.t.entries[i],loc:e.loc,rot:e.rot,skinData:e.skinData})
 }
}
assert.equal(extras.length,93)
assert.deepEqual(t.entries,b.t.entries)
const bytes=encodeGroupNative(t),json=stringifyTemplate(t)
assert.deepEqual(parseBinary(bytes),t)
const audit={sources:[a.source,b.source],offset6to8Cm:offset,maxCm,maxDegrees,
 common:matches.size,extra:extras.length,types,exceptions,count:t.entries.length,
 native:digest(bytes),json:digest(json),
 // Human-readable, one-based row references. Index 0 in these arrays means part 1.
 from6ToMerged:a.t.entries.map(()=>null),from8Only:extras}
for(const [j,i] of matches)audit.from6ToMerged[i]=j+1
mkdirSync(output,{recursive:true})
writeFileSync(output+'boss.json',json)
writeFileSync(output+'boss.template',bytes)
writeFileSync(output+'boss-audit.json',JSON.stringify(audit,null,2)+'\n')
console.log(t.name, {offset,maxCm,maxDegrees,common:matches.size,extras:extras.length,total:t.entries.length,native:audit.native})
