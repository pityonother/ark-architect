// node --test work/devkit/rose-map/duo.test.mjs
// Synthetic fixtures, no DevKit or private captures required.
import test from 'node:test'
import assert from 'node:assert/strict'
import {makeEntry,newTemplate} from '../../exchange/exchange.js'
import {loadSample,verifySample,simulate,verifyGroups} from './duo-core.js'

const bytes=x=>new TextEncoder().encode(JSON.stringify(x))
function sample(){
  const t=newTemplate('saved')
  for(let i=0;i<18;i++){
    const k=i<6||i===17?'Floor':i<12?'Wall':i<15?'Ceiling':'Box'
    const r=makeEntry('/Game/Test/'+k+'.'+k+'_C',
      {x:i*300,y:i%3*600,z:30*i},{pitch:k==='Box'?-90:0,yaw:k==='Wall'?0:90})
    r.skin='/Pack/Test.Facet_C'
    r.skinId=23
    r.skinVariant=1
    r.skinData.stringParams.push('VRT^'+(i+1))
    t.entries.push(r)
  }
  return t
}

test('relative pose is stable under translation, yaw, reorder and Euler wrap',()=>{
  const src=sample()
  for(const yaw of [0,-180,179.999,-1,91.6]){
    const t=structuredClone(src)
    const a=yaw*Math.PI/180, c=Math.cos(a), s=Math.sin(a)
    t.entries.forEach((r,i)=>{
      const {x,y,z}=r.loc
      r.loc={x:280+c*x-s*y,y:-77+s*x+c*y,z:z+640}
      r.rot.yaw+=yaw+(i%2?360:-360)
      r.colors=Array(6).fill(0)
    })
    t.entries.reverse()
    const got=verifySample(src.entries,loadSample(bytes(t),'check.JSON'))
    assert.equal(got.hits,18)
  }
})

test('payload, identity, pose and dye have independent verdicts',()=>{
  const w=sample().entries, a=structuredClone(w)
  a[0].skinVariant++
  a[1].skinData.stringParams[0]='VRT^99'
  a[2].skinId++
  a[3].rot.roll+=.2
  a[4].bIsFlipped=true
  a[5].colors=[1,0,0,0,0,0]
  a[12].skinData.floatParams=[.25]
  a[13].skinData.nameParams=['Other']
  a[14].skinData.objectParams=['/Game/Other']
  const r=verifySample(w,a)
  assert.equal(r.hits,9)
  assert.deepEqual(r.rows.flatMap(i=>i.faults),['系列','变体','系列','朝向','建筑','染色','变体','变体','变体'])
  a[17].loc.x+=1
  assert.throws(()=>verifySample(w,a),/唯一对位/)
})

test('foreign files, construction inputs and incomplete furniture are rejected',()=>{
  const t=sample()
  assert.throws(()=>loadSample(new Uint8Array(0),'empty.template'))
  assert.throws(()=>loadSample(new Uint8Array(4194305),'large.json'))
  assert.throws(()=>loadSample(bytes(t),'fake.template'))
  t.entries[17].structure='/Game/Test/Floor_Wood.Floor_Wood_C'
  for(const e of t.entries.slice(0,17)){e.skin='None';e.skinId=e.skinVariant=0}
  assert.throws(()=>loadSample(bytes(t),'input.json'),/施工输入/)
  delete t.entries[2].skinData
  assert.throws(()=>loadSample(bytes(t),'incomplete.json'),/缺少必要字段/)
  t.entries.splice(15,2)
  assert.throws(()=>loadSample(bytes(t),'missing.json'),/18/)
})

test('an unbound slot survives ten successes and later blanks cannot clear a bound slot',()=>{
  const row=(id,wire,target,allow=[1,2])=>({id,wire,target,allow})
  const prefix=Array.from({length:11},(_,i)=>row(i,0,1))
  const delayed=simulate([...prefix,row(11,2,2),row(12,0,2),row(13,1,2)],['T',1])
  assert.deepEqual(delayed.bind,{index:11,id:11,series:2})
  assert.equal(delayed.correct,14)
  assert.throws(()=>simulate(prefix,['T','T']),/重复/)
  const earlier=simulate([row(0,2,1),row(1,1,1)], [1,'T'])
  assert.equal(earlier.bind,null)
  // Binding precedes the compatibility check for the same entry.
  const ineligible=simulate([row(0,1,2,[2]),row(1,2,1)], ['T',2])
  assert.equal(ineligible.correct,2)
  assert.equal(ineligible.bind.index,0)
})

test('bare pieces count independently from successful skin matches',()=>{
  const list=[{id:0,wire:0,allow:[1,2],target:0},{id:1,wire:1,allow:[1,2],target:1}]
  assert.equal(simulate(list,['T']).bareChanged,0)
  const r=simulate(list,['T',2])
  assert.equal(r.bareChanged,1)
  assert.equal(r.correct,1)
  assert.equal(simulate(list,[]).correct,0)
})

test('separately saved areas merge overlaps without using variant data to fit geometry',()=>{
  const want=sample().entries
  const slice=(a,b,yaw,name)=>{
    const entries=structuredClone(want.slice(a,b)).reverse()
    const c=Math.cos(yaw*Math.PI/180),s=Math.sin(yaw*Math.PI/180)
    entries.forEach(e=>{
      const {x,y,z}=e.loc
      e.loc={x:c*x-s*y-181,y:s*x+c*y+212,z:z+97}
      e.rot.yaw+=yaw
    })
    return {entries,name}
  }
  const a=slice(0,13,90,'first'),b=slice(8,18,-31.2,'second')
  const report=verifyGroups(want,[a,b])
  assert.equal(report.overlaps,5)
  assert.equal(report.wrong.length,0)
  assert.equal(report.correct,18)
  assert.deepEqual(verifyGroups(want,[a]).missing,[13,14,15,16,17])
  b.entries[0].skinData.stringParams=['VRT^777']
  assert.equal(verifyGroups(want,[a,b]).wrong[0].id,17)
  b.entries.at(-1).skinVariant++
  assert.throws(()=>verifyGroups(want,[a,b]),/状态不一致/)
  const ambiguous={name:'same',entries:want.slice(0,1)}
  assert.throws(()=>verifyGroups(want,[ambiguous]),/不唯一/)
  b.entries.at(-1).loc.x+=8
  assert.throws(()=>verifyGroups(want,[a,b]),/无法对位/)
})
