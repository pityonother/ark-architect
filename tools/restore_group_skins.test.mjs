// node --test tools/restore_group_skins.test.mjs
import test from 'node:test'
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {existsSync,readFileSync} from 'node:fs'
import {join} from 'node:path'
import {fileURLToPath} from 'node:url'
import {makeEntry,newTemplate,parseTemplate,stringifyTemplate} from '../work/exchange/exchange.js'
import {parseBinary} from '../work/exchange/native.js'
import {encodeGroupNative} from './group_native.mjs'
import {restore} from './restore_group_skins.mjs'

const root=fileURLToPath(new URL('../',import.meta.url))
const src=join(root,'local-data/collections/changqing')
const exportsDir=join(root,'outputs/方舟工坊实测/长情群分享/皮肤补全')
const sha=b=>createHash('sha256').update(b).digest('hex')
const fixture=existsSync(join(src,'index.json'))
const records=fixture?JSON.parse(readFileSync(join(src,'index.json'))).items:[]
const docs=new Map()
for(const item of records){
 const raw=readFileSync(join(src,item.native+'.template'))
 const json=readFileSync(join(src,item.native+'.json'))
 assert.equal(sha(raw),item.native)
 assert.equal(sha(json),item.hash)
 docs.set(item.title,parseBinary(raw))
}
const skip=!['++1','+1','00099','哨塔'].every(k=>docs.has(k))

test('v1 round trip preserves UE strings, vectors, colors, parameters and snap indices',()=>{
 const t=newTemplate('副本 · 🏮')
 const e=makeEntry('/Game/Example/Wall.Wall_C',{x:-0,y:-8.5,z:13.25},{pitch:90,yaw:45})
 e.skin='/Sample/Example/Light.Light_C'
 e.skinId=4200000000;e.skinVariant=115
 e.skinData={floatParams:[.5,-1],nameParams:['示例','n1'],stringParams:['VRT^3','BSE^0|0|0|1.5'],objectParams:[]}
 e.colors=[92,92,92,92,92,92]
 t.entries=[e,makeEntry(e.structure)]
 t.snapOverrides=[0,1]
 assert.deepEqual(parseBinary(encodeGroupNative(t)),t)
 e.skinData.objectParams.push('unsupported')
 assert.throws(()=>encodeGroupNative(t))
})

test('all local originals re-encode to their exact UE payloads',{skip:!fixture},()=>{
 for(const {native,title} of records){
  const raw=readFileSync(join(src,native+'.template'))
  encodeGroupNative(parseBinary(raw),raw)
  assert.equal(sha(stringifyTemplate(docs.get(title))),records.find(v=>v.native===native).hash)
 }
})

for(const [target,source,n] of [['++1','+1',24],['哨塔','00099',133]]){
 test(target+' copies appearances without editing the source or the other pieces',{skip},()=>{
  const base=docs.get(target),donor=docs.get(source)
  const original=structuredClone([base,donor])
  const {t,transfers}=restore(base,donor)
  assert.deepEqual([base,donor],original)
  assert.equal(transfers.length,n)
  assert.equal(new Set(transfers.map(r=>r.to)).size,n)
  const expected=structuredClone(base)
  expected.name=t.name
  for(const {to,from} of transfers){
   const a=donor.entries[from-1],b=expected.entries[to-1]
   assert.equal(a.structure,b.structure)
   assert.equal(b.skin,'None')
   for(const k of ['skin','skinId','skinVariant','skinData'])b[k]=a[k]
  }
  assert.deepEqual(t,expected)
  const active=t.entries.filter(e=>e.skin!=='None')
  assert.equal(active.length,target==='++1'?30:133)
  assert.equal(active.filter(e=>e.skinData.stringParams.includes(target==='++1'?'VRT^3':'VRT^1')).length,target==='++1'?24:6)
  if(target==='++1')assert.equal(active.filter(e=>e.skinData.stringParams.includes('BSE^0|0|0|1.5')).length,24)
  if(existsSync(join(src+'-restored','index.json'))){
   const copy=JSON.parse(readFileSync(join(src+'-restored','index.json'))).items.find(v=>v.title===t.name)
   const raw=readFileSync(join(exportsDir,t.name+'.template'))
   const json=readFileSync(join(exportsDir,t.name+'.json'))
   assert.equal(sha(raw),copy.native);assert.equal(sha(json),copy.hash)
   assert.deepEqual(parseBinary(raw),expected)
   assert.deepEqual(parseTemplate(json.toString()),JSON.parse(stringifyTemplate(expected)))
  }
 })
}

test('reject duplicate, displaced, flipped and pre-skinned target records',{skip},()=>{
 const t=docs.get('哨塔'),s=docs.get('00099')
 const {from,to}=restore(t,s).transfers[0]
 const dupe=structuredClone(s)
 dupe.entries.push(dupe.entries[from-1])
 assert.throws(()=>restore(t,dupe))
 for(const change of [e=>e.loc.x+=1,e=>e.bIsFlipped=!e.bIsFlipped,e=>e.rot.yaw+=1,e=>e.skinVariant=2]){
  const changed=structuredClone(t)
  change(changed.entries[to-1])
  assert.throws(()=>restore(changed,s))
 }
})
