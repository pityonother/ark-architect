// node tools/restore_group_skins.mjs
// Reads only the local author's collection. Produces two independent copies.
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {existsSync,mkdirSync,readFileSync,writeFileSync} from 'node:fs'
import {join,resolve} from 'node:path'
import {fileURLToPath} from 'node:url'
import {ueMatrix} from '../work/collision/collision.js'
import {parseBinary} from '../work/exchange/native.js'
import {parseTemplate,stringifyTemplate} from '../work/exchange/exchange.js'
import {hasSkin} from '../work/exchange/base.js'
import {encodeGroupNative} from './group_native.mjs'

const sha=v=>createHash('sha256').update(v).digest('hex')
const dir=fileURLToPath(new URL('../',import.meta.url))
const originals=join(dir,'local-data','collections','changqing')
const archive=originals+'-restored'
const output=join(dir,'outputs','方舟工坊实测','长情群分享','皮肤补全')
const fields=['skin','skinId','skinVariant','skinData']
const limitCm=.3

// Input alignment is in UE cm, from the smaller component into the larger one.
// Require one unique exact class per position. Check the full 3D orientation
// for every transfer (a yaw comparison alone fails on the vertical lamps).
function match(part,whole,yaw,[x,y,z]){
 const s=yaw===180?-1:1
 const {x:u,y:v,z:w}=part.loc
 const candidates=[]
 whole.forEach((e,i)=>{
  if(e.structure!==part.structure)return
  const d=Math.hypot(e.loc.x-x-s*u,e.loc.y-y-s*v,e.loc.z-z-w)
  if(d<=limitCm)candidates.push({index:i,errorCm:d})
 })
 assert.equal(candidates.length,1,'构件缺失或存在多个候选，未发布补全件')
 const {index,errorCm}=candidates[0],e=whole[index]
 assert.equal(e.bIsFlipped,part.bIsFlipped)
 assert.equal(e.variant,part.variant)
 const basis=(r,angle)=>ueMatrix(r.pitch,r.yaw+angle,r.roll)
 const a=basis(part.rot,yaw),b=basis(e.rot,0)
 const dot=a.reduce((v,n,i)=>v+n*b[i],0)
 const angle=Math.acos(Math.min(1,Math.max(-1,(dot-1)/2)))*180/Math.PI
 assert(angle<=.1,'朝向相差超过 0.1 度')
 return {index,errorCm,angle}
}

const recipes=[
 {name:'灯笼廊桥-灯架补全版',base:'++1',donor:'+1',n:64,expect:24,
  yaw:180,offsets:[[-600,0,0],[0,0,0],[600,0,0]],
  note:'按 +1 的灯位补上 24 盏灯笼，变体 3，大小 1.5 倍。仅含顶部灯架。'},
 {name:'哨塔-皮肤补全版',base:'哨塔',donor:'00099',n:183,expect:133,
  yaw:0,offsets:[[1191.49,23.45,4537.5]],
  note:'对齐 00099 中央塔，补上 133 件皮肤，另外 50 件沿用基础外观。'}
]

export function restore(base,donor){
 const recipe=recipes.find(r=>r.base===base.name&&r.donor===donor.name)
 assert(recipe,'未识别的补全来源')
 const {name,yaw,offsets,n,expect,note}=recipe
 assert.equal(base.entries.length,n)
 const t=structuredClone(base),transfers=[],used=new Set()
 t.name=name
 const lamps=base.name==='++1'
 for(const offset of offsets){
  const small=lamps?donor:base,large=lamps?base:donor
  for(const [idx,e] of small.entries.entries()){
   if(lamps&&!e.structure.endsWith('/TekLight.TekLight_C'))continue
   const {index,errorCm,angle}=match(e,large.entries,yaw,offset)
   const src=lamps?idx:index,dst=lamps?index:idx
   const a=donor.entries[src],b=t.entries[dst]
   assert(!used.has(index),'同一构件重复使用')
   used.add(index)
   assert(!hasSkin(b),'不覆盖目标原有的外观或参数')
   if(!hasSkin(a))continue
   assert(a.skin!=='None'&&a.skinId>0)
   if(lamps){
    assert.equal(a.skinId,1338202)
    assert.equal(a.skinVariant,115)
    assert.deepEqual(a.skinData.stringParams,['VRT^3','BSE^0|0|0|1.5'])
   }
   for(const k of fields)b[k]=structuredClone(a[k])
   transfers.push({from:src+1,to:dst+1,errorCm,angle,skinId:a.skinId,
    skinVariant:a.skinVariant,params:a.skinData.stringParams})
  }
 }
 assert.equal(used.size,lamps?24:183)
 assert.equal(transfers.length,expect)
 assert.equal(t.entries.filter(hasSkin).length,lamps?30:133)
 // Restore only the changed fields in a test copy; everything else (including
 // flipped flags, existing dyes, array order and signed zeros) must be untouched.
 const rollback=structuredClone(t)
 rollback.name=base.name
 for(const {to} of transfers)for(const k of fields)
  rollback.entries[to-1][k]=base.entries[to-1][k]
 assert.deepEqual(rollback,base)
 return {t,transfers,note,yaw,offsets}
}

function run(){
 const index=readFileSync(join(originals,'index.json'))
 const rows=JSON.parse(index).items
 const sources=new Map()
 for(const {native,hash,title} of rows){
  if(!recipes.some(r=>[r.base,r.donor].includes(title)))continue
  assert(!sources.has(title)&&/^[a-f0-9]{64}$/.test(native))
  const raw=readFileSync(join(originals,native+'.template'))
  const json=readFileSync(join(originals,native+'.json'))
  assert.equal(sha(raw),native);assert.equal(sha(json),hash)
  const t=parseBinary(raw)
  assert.equal(stringifyTemplate(t),json.toString('utf8'))
  assert.equal(t.name,title)
  encodeGroupNative(t,raw)
  sources.set(title,{t,native})
 }
 const files=new Map(),items=[],audit=[]
 for(const {base,donor} of recipes){
  const a=sources.get(base),b=sources.get(donor)
  const {t,transfers,note,yaw,offsets}=restore(a.t,b.t)
  const raw=encodeGroupNative(t),native=sha(raw)
  const json=stringifyTemplate(t),hash=sha(json)
  assert.deepEqual(parseTemplate(json),JSON.parse(stringifyTemplate(parseBinary(raw))))
  const title=t.name,creator=t.creator,n=t.entries.length
  const from={base,donor,original:a.native,source:b.native,note,count:transfers.length}
  items.push({title,creator,n,native,hash,aliases:[title+'.template'],from})
  audit.push({title,...from,yaw,offsets,transfers})
  for(const [ext,data] of [['.template',raw],['.json',json]]){
   files.set(join(archive,native+ext),data)
   files.set(join(output,title+ext),data)
  }
  console.log(title,n,'件，补全',transfers.length,'件，最大位置误差 (cm)',Math.max(...transfers.map(t=>t.errorCm)),native)
 }
 const source=sha(index)
 files.set(join(output,'补全明细.json'),JSON.stringify({source,items:audit},null,2))
 files.set(join(archive,'index.json'),JSON.stringify({source,items},null,2))
 // No output can replace a user's changed copy, including an edited export.
 for(const [path,data] of files)if(existsSync(path))
  assert.equal(sha(readFileSync(path)),sha(data),'已有不同内容，未覆盖 '+path)
 for(const folder of [archive,output])mkdirSync(folder,{recursive:true})
 for(const [path,data] of files){
  if(!existsSync(path))writeFileSync(path,data,{flag:'wx'})
  assert.equal(sha(readFileSync(path)),sha(data))
 }
 console.log(output)
}

if(process.argv[1]&&resolve(process.argv[1])===fileURLToPath(import.meta.url))run()
