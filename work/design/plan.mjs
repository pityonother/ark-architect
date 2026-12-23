import fs from 'node:fs'
import assert from 'node:assert/strict'
const dir='../outputs/Tideworks/',read=f=>JSON.parse(fs.readFileSync(f))
const v=read('output/design/candidate.json'),t=JSON.parse(v.t),mm=read('mesh/meshes.json')
const refs=read('output/design/references.json')
const checks=read(dir+'Checks.json')
assert.equal(t.entries.length,checks.report.count)
assert.equal(fs.readFileSync(dir+'Tideworks.json','utf8'),v.t)
const get=file=>fs.readFileSync(dir+file)
const cams=[580,900].map((h,i)=>{
 // Reconstruct the workbench top-view framing from the same mesh bounds.
 const pic=get(i?'Upper.png':'Floor.png')
 const w=pic.readUInt32BE(16),height=pic.readUInt32BE(20)
 assert.equal(w,1470);assert.equal(height,1010)
 const X=[],Y=[]
 for(const e of t.entries.filter(a=>a.loc.z<=h)){
  const b=mm[e.structure].bounds,c=Math.cos(e.rot.yaw*Math.PI/180),s=Math.sin(e.rot.yaw*Math.PI/180)
  for(const x of [b[0],b[3]])for(const y of [b[1],b[4]]){
   X.push(e.loc.x+c*x-s*y);Y.push(e.loc.y+c*y+s*x)
  }
 }
 const scale=Math.min(w/(Math.max(...X)-Math.min(...X)),height/(Math.max(...Y)-Math.min(...Y)))/1.32
 return {origin:[w/2-scale*(Math.min(...X)+Math.max(...X))/2,height/2-scale*(Math.min(...Y)+Math.max(...Y))/2],scale}
})
const data={cams,routes:v.variants.routes,devices:v.items.map(p=>[p.title,t.entries[p.i].loc]),start:v.variants.reference.score,end:v.variants.chosen.score,stats:checks.sample}
assert.equal(data.stats.pveFiles,refs.pve)
let text=fs.readFileSync('design/plan.html','utf8')
for(const name of ['Floor.png','Upper.png','Preview.png','Night.png','Tideworks.arkwork','Tideworks.json']){
 text=text.replace('@@'+name+'@@',get(name).toString('base64'))
}
text=text.replace('@@DATA@@',JSON.stringify(data).replaceAll('<','\\u003c'))
assert.ok(!text.includes('@@'))
fs.writeFileSync(dir+'Tideworks-Plan.html',text)
console.log(text.length,cams)
