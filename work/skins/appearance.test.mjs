import test from 'node:test'
import assert from 'node:assert/strict'
import {drawParts} from './render.js'

const cat={
 schema:2,
 sets:[{plugin:'DollhouseDeluxe',version:'9404233',id:'1375642',cid:48119}],
 models:{fixture:{name:'DoorDouble6',bounds:[-10,0,-100,10,110,100]}}
}

test('the hidden small box cannot stretch the applied skin',()=>{
 const z=1.0244791850140318
 const p=[0,0,z,-10*z,0,1,0,0,-1,0,0,0]
 const look={tag:'DecorBox_Small',s:0,n:42,parts:[['fixture',p,[]]]}
 const out=drawParts(cat,look)
 assert.equal(out[0][1][2],1)
 assert.equal(out[0][1][3],-10)
 assert.equal(p[2],z)
 assert.deepEqual(drawParts(cat,look),out)
 for(const unrelated of ['DecorBox_Medium','Pillar','Wall'])
  assert.equal(drawParts(cat,{...look,tag:unrelated}),look.parts)
 for(const opt of [{version:1},{id:1},{cid:48115},{plugin:'different'}])
  assert.equal(drawParts({...cat,sets:[{...cat.sets[0],...opt}]},look),look.parts)
})

test('measured closed door mirrors a single leaf about its centre line',()=>{
 const fixture={...cat,sets:[{...cat.sets[0],cid:48115}]}
 const p=[-1,0,0,0,0,-1,0,110,0,0,.96,4.5]
 const look={s:0,tag:'Door_Double',n:20,parts:[['fixture',p,[]]]}
 const out=drawParts(fixture,look)
 assert.equal(out.length,2)
 assert.deepEqual(out.map(([,m])=>m[5]),[-1,1])
 for(const [,m] of out)assert.equal(Math.abs(m[7]),0)
 assert.equal(drawParts(fixture,{...look,n:10})[0][1][7],110)
 assert.equal(drawParts(fixture,{...look,parts:out}),out)
 assert.equal(p[7],110)
})

test('Astraeos closed door and gate each keep one source record and two visual leaves',()=>{
 for(const [tag,cid,offset,extent,name] of [
  ['Door_Double',2,50,55,'GREEK DOORS SM GREEK DoorWall V2'],
  ['Gate',1,100,103.5,'GREEK GATE SMALL SM GREEK GATE']
 ]){
  const set={plugin:'AstraeosStructures_CustomCosmetic',version:'9416108',id:1183089,cid}
  const fixture={sets:[set],models:{model:{name,bounds:[-13,-extent,-100,13,extent,100]}}}
  const look={s:0,tag,n:0,parts:[['model',[1,0,0,-15,0,-1.04,0,offset,0,0,1,-5],['wood']]]}
  const both=drawParts(fixture,look)
  assert.deepEqual(both.map(([,m])=>[m[3],m[7],m[11]]),[[-15,offset,-5],[-15,-offset,-5]])
  assert.equal(look.parts.length,1)
  assert.equal(drawParts(fixture,{...look,parts:both}),both)
  assert.equal(drawParts({...fixture,sets:[{...set,version:'other'}]},look),look.parts)
 }
})
