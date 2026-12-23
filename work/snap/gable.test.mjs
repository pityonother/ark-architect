import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
import {solve} from './solve.js'
import {gableAlignment} from './gable.js'
const read=f=>JSON.parse(readFileSync(new URL(f,import.meta.url)))
const c=read('catalog.json'),m=read('../mesh/meshes.json'),es=read('showcase.json').entries
let cases=0
for(const e of es.filter(k=>c.classes[k.structure].tag?.startsWith('Wall_Sloped'))){
 const wall=es.find(q=>c.classes[q.structure].tag==='Wall'&&q.loc.z===e.loc.z-300&&q.loc.y===e.loc.y&&Math.abs(q.loc.x-e.loc.x)<=76)
 const hits=solve(c,wall,e.structure).filter(h=>h.loc.z===e.loc.z&&h.rot.yaw===e.rot.yaw)
 const checks=hits.map(x=>gableAlignment(c,m,wall,{...e,...x}))
 assert.equal(checks.filter(x=>x.centered).length,1)
 assert.ok(checks.some(x=>x.ratio>.46&&x.ratio<.54))
 assert.ok(gableAlignment(c,m,wall,e).centered)
 cases++
}
assert.equal(cases,4)
console.log('Four sloping end panels each choose the centered candidate among two legal geometric offsets.')
