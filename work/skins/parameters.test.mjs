import test from 'node:test'
import assert from 'node:assert/strict'
import {Library} from './library.js'
import {parameters,baseSettings,proxy} from './parameters.js'
import {Appearances,transformParts} from './render.js'
import {makeEntry} from '../exchange/exchange.js'

const part=['mesh',[1,0,0,4,0,1,0,5,0,0,1,6],['mat']]
function sample(sets=[{skin:'/Local/A.A_C',id:1176885,cid:1005}]){
 const lib=new Library({known:[],sets,models:{mesh:{name:'fixture',groups:[[0,3,0]]}},
  materials:{mat:{name:'MIC_ClearGlass',kind:'plain',alpha:.32,rough:.1,metal:0}},
  looks:[0,1,2].map(n=>({s:0,n,tag:'GateFrame',parts:[part]}))},
  {gate:{item:true,tag:'GateFrame'},wall:{item:true,tag:'Wall'}})
 const render=new Appearances({surfaces:{quality:true,glow:1}})
 render.index=lib
 const entry=(...strings)=>{
  const e=makeEntry('gate')
  e.skinData.stringParams=strings
  return {...e,skin:proxy,skinId:sets[0].id,skinVariant:sets[0].cid}
 }
 return {lib,entry,render}
}
test('generic cosmetics require a unique registered pair and compatible host',()=>{
 const {entry,lib}=sample(),e=entry('|hyperrocks|T|||','11768850','VRT^1')
 assert.equal(lib.resolve(e).n,1)
 assert.equal(lib.resolve({...e,skin:'/Wrong/A.A_C'}),undefined)
 assert.equal(lib.resolve({...e,structure:'wall'}),undefined)
 assert.equal(lib.resolve({...e,skinVariant:1009}),undefined)
 assert.equal(lib.resolve({...e,skin:'None'}),undefined)
 assert.equal(lib.summary([e,{...e,skin:'None'}]).total,1)
 assert.equal(lib.resolve(entry('VRT^2','VRT^1')),undefined)
 assert.equal(lib.resolve(entry('VRT^2','unknown')),undefined)
 assert.equal(lib.resolve(entry('|hyperrocks|T|||')),undefined)
 const amb=sample([lib.sets[0],{...lib.sets[0],skin:'/Local/B.B_C'}])
 assert.equal(amb.lib.resolve(e),undefined)
 assert.equal(amb.lib.resolve({...e,skin:lib.sets[0].skin}).n,1)
})
test('VRT and BSE order, wire representation, and untouched siblings',()=>{
 const {entry,lib,render}=sample(),b='BSE^0|0|0|0|1|0|1',e=entry(b,'VRT^2')
 const original=structuredClone(e)
 const alias=render.model(e)
 assert.equal(alias,render.model(entry('VRT^2',b)))
 const a=lib.resolve(e)
 assert.equal(a.n,2)
 assert.equal(lib.apply(e,a),e)
 assert.deepEqual(lib.apply(e,lib.looks[1]).skinData.stringParams,[b,'VRT^1'])
 assert.deepEqual(e,original)
 const xf=render.item(alias).parts[0][1]
 assert.deepEqual([xf[0],xf[5],xf[10],xf[3],xf[7],xf[11]],[-1,1,-1,-4,5,-6])
 assert.deepEqual(render.item(render.model(entry('VRT^2'))).parts,[part])
 assert.deepEqual(lib.export({entries:[e]},'all').entries,[original])
 render.enabled=false
 assert.equal(render.model(e),'gate')
})
test('rotation uses root space, box correction, and does not move the pivot',()=>{
 const b=baseSettings('0|0|90|8',{extents:[.1,5]})
 assert.equal(b.scale,5)
 const mat=transformParts([part],{pivot:[4,5,6,0,0,0]},b)[0][1]
 assert.deepEqual([mat[3],mat[7],mat[11]],[4,5,6])
 assert(Math.abs(mat[4]-5)<1e-8)
 const flipped=transformParts([part],{decor:true},baseSettings('0|0|0|1|1'))[0][1]
 assert(Math.abs(flipped[10]+1)<1e-8&&Math.abs(flipped[0]-1)<1e-8)
 for(const s of ['0|0|0|-1','0|nan','1e400','0||2','0|0|0|Infinity','0|0|0|0|0|0|0|0|0|0'])
  assert.equal(baseSettings(s),undefined)
})
test('glass override is per instance and does not leak to other panels',()=>{
 const {entry,render,lib}=sample([{skin:'/Local/Glass.Glass_C',id:1062233,cid:210,opacity:.59}])
 const changed=entry('-0.5'),other=entry()
 assert.notEqual(render.model(changed),render.model(other))
 const opacity=e=>render.mats(render.model(e),false,false,e)[0].opacity
 assert(Math.abs(opacity(changed)-.09)<1e-6)
 assert.equal(opacity(other),.59)
 assert.equal(parameters(entry('-0.5','0.2'),lib.sets[0]).opacity,.2)
})
