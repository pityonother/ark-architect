import test from 'node:test'
import assert from 'node:assert/strict'
import * as T from 'three'
import {surfaceMaps} from './render.js'

test('ORM is shared and linear. Normals use UE handedness and their own UV scale',()=>{
 const calls=[]
 const assets={texture(...args){calls.push(args);return new T.Texture()}}
 const mat=new T.MeshStandardMaterial()
 surfaceMaps(assets,mat,{orm:'wood',ao:'wood',aoStrength:.6,surfaceXY:[4,2],surfaceTile:1.5,
  norm:'bump',normStrength:2,normTile:3})
 assert.deepEqual(calls,[['bump',undefined,true,3],['wood',[4,2],true,1.5]])
 assert.deepEqual(mat.normalScale.toArray(),[2,-2])
 assert.equal(mat.aoMap,mat.metalnessMap)
 assert.equal(mat.aoMap,mat.roughnessMap)
 assert.equal(mat.aoMapIntensity,.6)
})

test('individual roughness and AO never enable a metal map',()=>{
 const mat=new T.MeshStandardMaterial()
 surfaceMaps({texture:k=>k},mat,{roughMap:'r',ao:'ao',aoStrength:0})
 assert.equal(mat.roughnessMap,'r')
 assert.equal(mat.aoMap,'ao')
 assert.equal(mat.aoMapIntensity,0)
 assert.equal(mat.metalnessMap,null)
})
