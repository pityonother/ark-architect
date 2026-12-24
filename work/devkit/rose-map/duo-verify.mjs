// Node validation step for the private study. Never ship installed mod content.
import fs from 'node:fs'
import path from 'node:path'
import assert from 'node:assert/strict'
import {verifyGroups,verifySample,loadGroup,loadSample,simulate} from './duo-core.js'
import {parseBinary} from '../../exchange/native.js'

const [dest,trial]=process.argv.slice(2)
const read=(root,file)=>fs.readFileSync(path.join(root,file))
const parse=(root,file)=>JSON.parse(read(root,file).toString('utf8').replace(/^\uFEFF/,''))
const data=parse(dest,'实测记录/核对页数据.json')
const clean=s=>JSON.parse(JSON.stringify(s)) // JSON serializes -0 as 0.
for(const stem of ['00-MenuTest18','01-Palace','02-Roof']){
  const file=read(dest,'模板锤/'+stem+'.template')
  assert.deepEqual(clean(parseBinary(file)),clean(parse(dest,'原生JSON/'+stem+'.json')))
}
const small=loadSample(read(dest,'实测记录/18件_仅选模板皮肤_实测回存.template'),'sample.template')
assert.equal(verifySample(data.mini,small).hits,1)
const groups=[1,2].map(i=>{
  const stem='native-return-0'+i
  const name=stem+'.template'
  const bytes=read(dest,'实测记录/'+name)
  assert.deepEqual(clean(parseBinary(bytes)),clean(parse(trial,stem+'.json')))
  return {name,entries:loadGroup(bytes,name)}
})
const actual=verifyGroups(data.design,groups)
assert.deepEqual([actual.rows.length,actual.overlaps,actual.missing.length,actual.wrong.length,actual.correct,
  actual.dressed,actual.untouched,actual.bare],[2148,3,0,1563,384,1947,201,201])
const rec=parse(trial,'readback-native.json')
const indexed=new Map(data.rows.map(r=>[r.id,r]))
for(const row of actual.rows){
  const a=rec.items[row.id],e=row.actor
  const record=indexed.get(row.id)
  assert.equal(record.seen,e.skinVariant)
  assert.equal(record.actual,e.skinData.stringParams.join(' '))
  assert.deepEqual([a.s,a.mod,a.family,a.params,a.floats,a.extra,a.objects,a.colors.length?a.colors:Array(6).fill(0),a.variant,a.flip],
    [e.skin,e.skinId,e.skinVariant,e.skinData.stringParams,e.skinData.floatParams,e.skinData.nameParams,e.skinData.objectParams,e.colors.length?e.colors:Array(6).fill(0),e.variant,e.bIsFlipped])
}
const menus=[]
for(const k of [1,2]){
  let checked=0,exact=0
  const records=data.rows.filter(r=>r.stage===k)
  const choices=['T',48115,48117,48119,48121]
  const combos=(prefix=[])=>{
    for(const item of choices.filter(i=>!prefix.includes(i))){
      const way=[...prefix,item]
      const out=simulate(records,way)
      checked++
      if(out.correct===out.skinned&&!out.bareChanged)exact++
      combos(way)
    }
  }
  combos()
  assert.equal(checked,325)
  assert.equal(exact,k===1?16:2)
  assert.equal(simulate(records,['T']).detail.filter(r=>r.seen!==r.picked).length,0)
  menus.push({stage:k,checked,exact})
}
console.log(JSON.stringify({groups:actual.groups,overlap:actual.overlaps,total:actual.rows.length,
  recorded:actual.rows.length,matched:actual.correct,dressed:actual.dressed,bare:actual.untouched,menus}))
