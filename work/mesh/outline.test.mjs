import test from 'node:test'
import assert from 'node:assert/strict'
import {MeshoptSimplifier as S} from 'meshoptimizer'
import {keepOutline} from './outline.mjs'
await S.ready
function sample(vertices, source, retained) {
 const pos=new Float32Array(vertices.flat())
 const before=pos.slice()
 const triangles=new Uint32Array(source.flat())
 const reduced=new Uint32Array(retained.flat())
 const result=keepOutline(pos,triangles,reduced,S.generatePositionRemap(pos,3))
 assert.deepEqual(pos,before)
 assert.deepEqual([...triangles],source.flat())
 assert.deepEqual([...reduced],retained.flat())
 return [...result]
}
const base=[[0,0,0],[2,0,0],[2,2,0],[1,1,0],[1.25,1,0],[1.25,1.5,0]]
test('restore a whole missing arch cap, keeping its indices and leaving internal detail simplified',()=>{
 const points=[...base,[0,1,0],[0,2,0],[1,3,0],[1.25,1.5,1]]
 const ix=[[0,1,2],[3,4,5],[6,7,8],[9,7,6]]
 assert.deepEqual(sample(points,ix,[ix[0]]),[0,1,2,6,7,8,9,7,6])
})
test('do not duplicate a surviving component split across UV seams',()=>{
 const points=[...base,[2,2,0],[3,3,0],[4,2,0]]
 assert.deepEqual(sample(points,[[0,1,2],[6,7,8]],[[0,1,2]]),[0,1,2])
})
test('respect the budget without half an island',()=>{
 const vertices=[...base,[0,3,0],[1,4,0]]
 const extra=Array.from({length:1201},(_,i)=>[6,7,vertices.push([i+3,5,0])-1])
 assert.deepEqual(sample(vertices,[[0,1,2],...extra],[[0,1,2]]),[0,1,2])
})
