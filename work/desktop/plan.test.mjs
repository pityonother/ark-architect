import {test} from 'node:test'
import assert from 'node:assert/strict'
import {makeEntry,newTemplate} from '../exchange/exchange.js'
import {readStages} from '../terrain/assembly.js'
import {prepareJob,skinTally} from './plan.js'

test('only actually built, requested skins can match across stages',()=>{
 const skin={skin:'/Game/Example/Skin.Skin_C'}
 const part=(ids,entries)=>({ids,template:{entries}})
 const plan={parts:[part([5,3],[skin,{skin:'None'}]),part([724,9],[skin,skin])]}
 const findings={issues:[{index:724}],skinDifferences:[3,9],stages:[{},{}]}
 assert.deepEqual(skinTally(plan,findings),{matched:1,unbuilt:1,wanted:3})
 const stopped={issues:[],skinDifferences:[],stages:[{}]}
 assert.deepEqual(skinTally(plan,stopped),{matched:1,unbuilt:2,wanted:3})
})

test('nine-stage partial results are counted by actor ID, not the original two layers',()=>{
 const slot={skin:'/Game/Example/Skin.Skin_C'}
 const plan={parts:[{ids:[0,1],template:{entries:[slot,slot]}},
  {ids:[2,3,4],template:{entries:[slot,slot,{skin:'None'}]}}]}
 const findings={roseSequence:true,observedIndices:[2,4,1],issues:[],skinDifferences:[4,1],stages:[{},{},{}]}
 assert.deepEqual(skinTally(plan,findings),{matched:1,unbuilt:2,wanted:4})
})

const make=x=>makeEntry('/Game/PrimalEarth/Structures/Stone/Floor_Stone.Floor_Stone_C',{x})
function documentOf(t,layers=[],locked=[]){
 return JSON.stringify({arkArchitect:1,ref:-1,locked,survey:{layers},templateText:JSON.stringify(t)})
}
test('include locked substrate when testing an isolated world',async()=>{
 const t=newTemplate('台基')
 t.entries=[make(50),make(-250)]
 const result=await prepareJob(documentOf(t,[],[0]))
 assert.equal(result.locked,1)
 assert.deepEqual(result.parts,[{ids:[0,1],template:t}])
 let copy
 result.exportFile(data=>copy=JSON.parse(data))
 assert.deepEqual(copy,t)
})
test('anchor markers win over nearest detail, zero reindexing, exact zip roundtrip',async()=>{
 const t=newTemplate('共边')
 t.entries=[make(150),...Array.from({length:1999},(_,i)=>make(2+i)),make(-150)]
 t.snapOverrides=[0,2000]
 const layers=[{name:'主楼',role:'base',ids:Array.from({length:2000},(_,i)=>i)},{name:'花廊',role:'part',ids:[2000]}]
 const plan=await prepareJob(documentOf(t,layers))
 assert.equal(plan.anchors,true)
 assert.deepEqual(plan.parts.map(p=>p.template.snapOverrides),[[0],[0]])
 assert.deepEqual(plan.link.delta,{x:-300,y:0,z:0,yaw:0})
 let saved
 plan.exportFile(data=>saved=readStages(data))
 assert.deepEqual(saved.t,t)
 assert.deepEqual(saved.survey.layers,layers)
 const other=await prepareJob(documentOf(t,[...layers].reverse()))
 assert.notEqual(other.fingerprint,plan.fingerprint)
 delete t.snapOverrides
 assert.equal((await prepareJob(documentOf(t,layers))).anchors,false)
})
test('canonical identity covers paint, skin parameters, snapping and transforms',async()=>{
 const t=newTemplate('测试')
 t.entries=[make(150)]
 const key=async()=> (await prepareJob(documentOf(t))).fingerprint
 const before=await key()
 t.entries[0]=Object.fromEntries(Object.entries(t.entries[0]).reverse())
 assert.equal(await key(),before)
 const changed=[before]
 t.entries[0].colors=[1,2,3,4,5,6];changed.push(await key())
 t.entries[0].skinData.stringParams=['VRT^3'];changed.push(await key())
 t.snapOverrides=[0];changed.push(await key())
 t.entries[0].rot.yaw=180;changed.push(await key())
 assert.equal(new Set(changed).size,5)
})
test('native read limits are inclusive on each axis',async()=>{
 const t=newTemplate()
 const e=make(4500)
 e.loc.y=-4500;e.loc.z=6000
 t.entries=[e,make(4501),make(-4500.01)]
 const bad=make(1);bad.loc.z=-6000.5;t.entries.push(bad)
 assert.deepEqual((await prepareJob(documentOf(t))).outside,[1,2,3])
})
