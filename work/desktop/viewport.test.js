import test from 'node:test'
import assert from 'node:assert/strict'
import {MeshStandardMaterial} from 'three'
import {motionScale} from '../src/motion.js'
import {bindDye} from '../src/dye.js'
import {useTekRegion,regionEmission} from '../src/tek-emission.js'

test('render scale preserves full mode and responds to resolution, DPR and slow frames',()=>{
 for(const [w,h,dpr] of [[640,420,1],[1141,1030,1],[2100,1280,1.5],[3301,1990,1],[8040,3800,2]]){
  const normal=motionScale('auto',w,h,dpr)
  const slow=motionScale('auto',w,h,dpr,true)
  const fast=motionScale('fast',w,h,dpr)
  assert.equal(motionScale('full',w,h,dpr,true),1)
  assert(normal>=.5&&normal<=1&&slow<=normal&&slow<=.7)
  assert(fast>=.43&&fast<=.67&&fast<=normal)
 }
 assert.equal(motionScale('auto',1000,900,1),1)
 assert.equal(motionScale('auto',3301,1990,1),.5)
 assert.equal(motionScale('auto',900,600,2),motionScale('auto',1800,1200,1))
})
const sample={kind:'tek',mask:'color',emit:'emission',sources:['/kit/T_Tek_RoofQuarter_Inv_A_CCOT']}
test('only the two broad Tek mask families with a usable replacement qualify',()=>{
 assert(useTekRegion(sample))
 assert(useTekRegion({...sample,sources:['other','T_Tek_WallWindowframe_A_CCOT']}))
 for(const invalid of [null,{},...['glass','metal','hex'].map(kind=>({...sample,kind})),
   {...sample,mask:null},{...sample,emit:undefined},{...sample,sources:['/kit/T_Tek_RoofSquare_A_CCOT']},
   {...sample,sources:['/kit/X_T_Tek_RoofQuarter_Inv_A_CCOT']}]){
   assert.equal(useTekRegion(invalid),false)
 }
})
test('Tek emissive correction composes with existing dye channels and their shader cache keys',()=>{
 const keys=new Set()
 for(const dye of [false,true]){
  const mat=new MeshStandardMaterial()
  mat.map={}
  if(dye)bindDye(mat,sample,{},[null,null,null,null,[.1,.4,.8],null],()=>({repeat:{x:1,y:1}}))
  const prior=mat.customProgramCacheKey()
  regionEmission(mat)
  assert.notEqual(mat.customProgramCacheKey(),prior)
  keys.add(mat.customProgramCacheKey())
  const shader={uniforms:{},vertexShader:'#include <uv_vertex>',fragmentShader:'#include <map_fragment>\n#include <emissivemap_fragment>'}
  mat.onBeforeCompile(shader,{})
  assert.match(shader.fragmentShader,/totalEmissiveRadiance \*= arkLit/)
  assert.match(shader.fragmentShader,/arkTekMask\.r \* arkTekMask\.b - arkTekMask\.g/)
  assert.equal(!!shader.uniforms.arkDyes,dye)
  if(dye)assert.equal(shader.uniforms.arkDyes.value[4].w,1)
  mat.dispose()
 }
 assert.equal(keys.size,2)
})
