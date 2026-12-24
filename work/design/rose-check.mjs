/** Check the stock Rose Palace with the local DevKit snap catalogue.
 * This test evaluates placement transforms. It cannot accept a game placement.
 * Usage: node work/design/rose-check.mjs <original-job> <prior-job> <candidate-job>
 */
import fs from 'node:fs'
import {solve} from '../snap/solve.js'

const read = file => JSON.parse(fs.readFileSync(file,'utf8').replace(/^\uFEFF/,''))
const [source, original, current] = process.argv.slice(2).map(read)
const catalog = read(new URL('../snap/catalog.json',import.meta.url))
const rows = []
for (const part of source.parts) part.ids.forEach((id,j)=>{rows[id]=part.template.entries[j]})
if (rows.filter(Boolean).length!==2148) throw Error('Expected the complete Rose Palace')
const radius=700, buckets=new Map()
function cell({x,y,z}, dx=0,dy=0,dz=0) {
  const key=[Math.floor(x/radius)+dx,Math.floor(y/radius)+dy,Math.floor(z/radius)+dz].join()
  if (!buckets.has(key)) buckets.set(key,[])
  return buckets.get(key)
}
rows.forEach((e,i)=>cell(e.loc).push(i))
const distance=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y,a.z-b.z)
const equalAngle=(a,b)=>Math.abs((a-b+540)%360-180)<.05

// These structures in this project all have ordinary level transforms.
// Exclude free decorations and furniture, whose support is checked separately in PIE.
const exact=new Map(), foundations=new Set(), positions=new Map()
for (const [id,row] of rows.entries()){
  if (row.loc.z===0 && row.structure.endsWith('.Floor_Stone_C')) {foundations.add(id); continue}
  if (row.skinVariant===48121 || row.structure.includes('/DecorBox/')) continue
  if (row.rot.pitch||row.rot.roll) throw Error('This check is for level ASA structures')
  const matched = new Set(), alternatives=[]
  for(let dx=-1;dx<=1;dx++)for(let dy=-1;dy<=1;dy++)for(let dz=-1;dz<=1;dz++){
    for(const i of cell(row.loc,dx,dy,dz)){
      const other=rows[i]
      if(i===id||distance(other.loc,row.loc)>radius)continue
      for(const hit of solve(catalog,other,row.structure,row.loc,row.rot.yaw)){
        if(distance(hit.loc,row.loc)>.1)continue
        const ok=['pitch','roll','yaw'].every(k=>equalAngle(hit.rot[k],row.rot[k]))
        if(ok)matched.add(i)
        alternatives.push({peer:i,yaw:hit.rot.yaw,from:hit.from,to:hit.to,aligned:ok})
      }
    }
  }
  exact.set(id,[...matched]);positions.set(id,alternatives)
}

function evaluate(job){
  const placed=new Set(), blocked=[], seen=new Set()
  const steps=job.parts.map(({ids},index)=>{
    for(const id of ids){
      if(seen.has(id)||!rows[id])throw Error('Missing or duplicate construction ID')
      seen.add(id)
      if(foundations.has(id))placed.add(id)
    }
    const pending=ids.filter(id=>exact.has(id))
    let last=-1
    while(last!==placed.size){
      last=placed.size
      for(const id of pending)if(!placed.has(id)&&exact.get(id).some(i=>placed.has(i)))placed.add(id)
    }
    for(const id of pending)if(!placed.has(id)){
      blocked.push({stage:index+1,id,required:rows[id].rot.yaw,matches:exact.get(id),
        choices:positions.get(id)})
    }
    return {count:pending.length,reachable:pending.filter(i=>placed.has(i)).length}
  })
  if(seen.size!==rows.length)throw Error('Incomplete test case')
  return {steps,blocked}
}
console.log(JSON.stringify({tested:exact.size,foundations:foundations.size,excluded:rows.length-exact.size-foundations.size,
  original:evaluate(original),candidate:evaluate(current)}))
