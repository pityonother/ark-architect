import test from 'node:test'
import assert from 'node:assert/strict'
import * as T from 'three'
import {configureFlowerMask,SkinEffects} from './effects.js'

const assets={lib:{cat:{}},texture:()=>new T.Texture()}
const parts=[['fixture',[.5,0,0,0,0,.5,0,0,0,0,.5,0],[]]]
const leaves={kind:'leaves',part:0,color:[.458333,.136068,.416354],brightness:4,size:[5,5,5]}
const lamp={kind:'lamp',part:0,color:[12,4,.8],intensity:1.1,radius:1200,distance:3000,fade:400}
const camera=()=>new T.PerspectiveCamera(36,1.44,.5,250000)
const create=()=>new SkinEffects(assets,new T.Scene())

test('rose mask retains depth testing and dithered partial mip coverage',()=>{
 const mat=new T.MeshStandardMaterial({alphaTest:.32})
 configureFlowerMask(mat)
 assert.ok(mat.alphaHash)
 assert.ok(mat.depthWrite)
 assert.equal(mat.transparent,false)
 assert.equal(mat.alphaTest,.32)
})

test('Botanist 15 scales the spawn volume with the relative effect scale and BSE, not static mesh scale',()=>{
 const fx=create()
 for(const fxScale of [undefined,5])fx.add({parts,fx:[leaves],fxScale},new T.Matrix4())
 for(const [i,radius] of [1500,7500].entries()){
  const o=fx.group.children[i]
  const shader={uniforms:{},vertexShader:T.ShaderLib.basic.vertexShader,fragmentShader:T.ShaderLib.basic.fragmentShader}
  o.material.onBeforeCompile(shader)
  assert.deepEqual(shader.uniforms.leafSpawnRadius.value.toArray(),[radius,radius,radius])
  assert.ok(shader.vertexShader.includes('leafSpawnRadius*pow('))
  assert.equal(o.geometry.boundingSphere.radius,radius+520)
  assert.equal(o.geometry.instanceCount,640)
  assert.deepEqual(o.scale.toArray(),[1,1,1])
 }
 fx.clear()
})

test('pink grove overview keeps its three emitters visible and throttles redraws, then clears its timer',t=>{
 const fx=create(),cam=camera()
 for(const [x,z] of [[-2785,30],[-22,-3026],[3879,-24]]){
  fx.add({parts,fx:[leaves],fxScale:5},new T.Matrix4().makeTranslation(x,254,z))
 }
 const oldDoc=globalThis.document,oldMatch=globalThis.matchMedia
 t.after(()=>{
  if(oldDoc===undefined)delete globalThis.document
  else globalThis.document=oldDoc
  if(oldMatch===undefined)delete globalThis.matchMedia
  else globalThis.matchMedia=oldMatch
  fx.clear()
 })
 globalThis.document={hidden:false};globalThis.matchMedia=()=>({matches:false})
 const timers=new Set()
 t.mock.method(globalThis,'setTimeout',(_,delay)=>{timers.add(delay);return delay})
 t.mock.method(globalThis,'clearTimeout',timer=>timers.delete(timer))
 cam.position.set(23010,20308,37572);cam.lookAt(113,2817,46)
 fx.update(cam,()=>{})
 assert.ok(fx.group.children.every(o=>o.visible&&o.userData.timer.value>0))
 assert.deepEqual([...timers],[200])
 const previous=fx.group.children.map(o=>o.userData.timer.value)
 fx.update(cam,()=>{},false)
 assert.deepEqual(fx.group.children.map(o=>o.userData.timer.value),previous)
 assert.equal(timers.size,0)
 cam.position.set(3500,555,600);cam.lookAt(3880,400,-24)
 fx.update(cam,()=>{})
 assert.ok(fx.group.children.every(o=>o.visible))
 assert.deepEqual([...timers],[50])
 cam.position.set(0,0,50000);cam.lookAt(0,0,80000)
 fx.update(cam,()=>{})
 assert.ok(fx.group.children.every(o=>!o.visible))
 assert.equal(timers.size,0)
 cam.lookAt(0,0,0)
 fx.update(cam,()=>{})
 assert.equal(timers.size,1)
 fx.clear()
 assert.equal(fx.group.children.length,0)
 assert.equal(timers.size,0)
})

test('three lantern frames share eight spatially distributed lights without dropping two frames',()=>{
 const fx=create(),cam=camera()
 function addFrame(x){
  for(const u of [x+150,x-150])for(const w of [-450,-150,150,450])
   fx.add({parts,fx:[lamp]},new T.Matrix4().makeTranslation(u,0,w))
 }
 addFrame(600)
 fx.update(cam,()=>{})
 const lights=fx.group.children
 assert.equal(lights.length,8)
 assert.ok(lights.every(o=>o.position.x>0&&o.intensity===lamp.intensity*9000))
 addFrame(0);addFrame(-600)
 fx.update(cam,()=>{})
 assert.equal(lights.length,8)
 assert.ok(lights.some(o=>o.position.x<0)&&lights.some(o=>o.position.x>0))
 assert.ok(lights.every(o=>o.intensity===lamp.intensity*9000*3))
 assert.ok(fx.lamps.every(p=>lights.some(o=>o.position.distanceTo(p)<=450)))
 cam.position.z=6000;fx.update(cam,()=>{})
 assert.ok(lights.every(o=>o.intensity===0))
 fx.clear()
 assert.equal(fx.lamps.length,0)
})
