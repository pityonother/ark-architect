import test from 'node:test'
import assert from 'node:assert/strict'
import {drafts,copy} from './session.js'
import {makeEntry,newTemplate} from '../exchange/exchange.js'
import {Library} from '../skins/library.js'
import {encodeNative} from '../exchange/writer.js'
import {parseBinary} from '../exchange/native.js'

function fixture(){
 const db={wood:{tag:'Pillar',item:'test'},glass:{tag:'Pillar',item:'test',material:'温室'}}
 const sets=[48115,48116].map(cid=>({plugin:'DollhouseDeluxe',cid,id:1375642,skin:'/test.Test'+cid+'_C'}))
 const models={tower:{groups:[[0,3,0],[3,3,1]],name:'Column'}}
 const materials={a:{name:'Wood',dyeSlot:0},b:{name:'Wood',dyeSlot:1}}
 const looks=[8,5,9,13].map((n,i)=>({tag:'Pillar',n,parts:[['tower',[],['a','b']]],s:i===3?1:0}))
 const lib=new Library({sets,materials,models,looks,known:[]},db)
 const entries=[1,2,3,4].map(id=>({...lib.apply(makeEntry('wood'),looks[0]),colors:[id,2,0,0,0,0]}))
 entries[3].structure='glass'
 const base={...newTemplate(),entries}
 const original=copy(base),sheets=drafts(base,lib,new Set([2]))
 return {base,original,sheets,d:sheets.get('custom'),looks,lib}
}

test('independent drafts, stable locks, grouped targets, native write and solo revert',()=>{
 const {base,original,d,sheets}=fixture()
 const tide=sheets.get('tide'),before=copy(tide.t)
 for(const draft of sheets.values()){
  assert.deepEqual(draft.t.entries.slice(2),original.entries.slice(2))
  assert.deepEqual(draft.regions.map(r=>r.i),[0,0,1,1])
 }
 const one=d.targets('pick',new Set([0,2]),'slot0')
 assert.equal(d.paint(one,33),1)
 assert.deepEqual(d.t.entries[0].colors,[33,2,0,0,0,0])
 assert.equal(d.paint(d.targets('role',null,'梁柱'),58),2)
 assert.deepEqual(d.t.entries[1].colors,[58,58,0,0,0,0])
 assert.equal(d.reset(),2)
 assert.deepEqual(d.t.entries,original.entries)
 assert.ok(d.travel(false))
 assert.deepEqual(d.t.entries[1].colors,[58,58,0,0,0,0])
 assert.deepEqual(parseBinary(encodeNative(d.t)).entries,d.t.entries)
 assert.deepEqual(tide.t,before)
 assert.deepEqual(base,original)
})

test('a dye trial merging two shades cannot accidentally recolor a pre-existing shade',()=>{
 const {d}=fixture()
 d.groupDyes()
 const rows=()=>d.targets('dye',null,null,1)
 assert.equal(d.paint(rows(),2),1)
 assert.equal(d.paint(rows(),47),1)
 assert.deepEqual(d.t.entries[0].colors,[47,2,0,0,0,0])
 assert.deepEqual(d.t.entries[1].colors,[2,2,0,0,0,0])
 d.travel(false);d.travel(true)
 assert.deepEqual(d.t.entries[0].colors,[47,2,0,0,0,0])
 assert.equal(d.paint(rows(),0),1)
 d.groupDyes()
 assert.equal(rows().length,0)
 assert.equal(d.targets('dye',null,null,2).length,3)
})

test('preserve BSE, colors, locks and protected entries when switching variants',()=>{
 const {d,looks}=fixture()
 d.t.entries[0].skinData.stringParams.unshift('BSE^0|0|0|1.5')
 const before=copy(d.t)
 assert.equal(d.changeLook([0],looks[3]),0)
 assert.equal(d.changeLook([0,2,3],looks[1]),1)
 assert.deepEqual(d.t.entries[0].skinData.stringParams,['BSE^0|0|0|1.5','VRT^5'])
 assert.deepEqual(d.t.entries[0].colors,before.entries[0].colors)
 assert.deepEqual(d.t.entries.slice(1),before.entries.slice(1))
 d.travel(false)
 assert.deepEqual(d.t,before)
})
