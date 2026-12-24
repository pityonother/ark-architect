import test from 'node:test'
import assert from 'node:assert/strict'
import {frame,areaStats} from './lens.js'

test('full frame and bounded measurement on every edge',()=>{
 const {width,height,left,top}=frame()
 assert.deepEqual([width,height,left,top],[2228,1213,0,0])
 for(const x of [-200,0,46,1114,2228,2900])
  for(const y of [-40,0,381,1213,1810])
   for(const z of [1,2,4,8,10]){
    const r=frame([x,y],z)
    assert.ok(r.left>=0&&r.top>=0)
    assert.ok(r.left+r.width<=2228&&r.top+r.height<=1213)
    assert.ok(r.x>=r.left&&r.x+r.w<=r.left+r.width)
    assert.ok(r.y>=r.top&&r.y+r.h<=r.top+r.height)
    assert.equal(r.w*r.h,96*96)
   }
 assert.throws(()=>frame([NaN,32]))
 assert.throws(()=>frame([0,0],2,[0,80]))
})

test('named samples use original integer rectangles even with odd dimensions',()=>{
 for(const [x,y,w,h]of [[583,784,166,75],[906,117,145,136],[934,761,414,112]]){
  const r=frame([x+w/2,y+h/2],4,[w,h])
  assert.deepEqual([r.x,r.y,r.w,r.h],[x,y,w,h])
 }
})

test('pixel statistics use encoded RGB, a strict low threshold, and both central ranks',()=>{
 const rgba=(...v)=>new Uint8ClampedArray(v.flatMap(k=>[k,k,k,255]))
 assert.deepEqual(areaStats(rgba(63,64,255)),{median:64,dark:33.3})
 assert.deepEqual(areaStats(rgba(0,30,110,129)),{median:70,dark:50})
 assert.deepEqual(areaStats(rgba(0,255)),{median:128,dark:50})
 assert.deepEqual(areaStats(new Uint8ClampedArray([0,255,0,255])),{median:182,dark:0})
 assert.throws(()=>areaStats([]))
 assert.throws(()=>areaStats([0,0,0]))
})
