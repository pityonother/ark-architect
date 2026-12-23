import fs from 'node:fs'
import path from 'node:path'
import assert from 'node:assert/strict'
import {prepareJob} from '../desktop/plan.js'
import {readStages,stageFiles} from '../terrain/assembly.js'

const [base,...dirs]=process.argv.slice(2)
const read=file=>fs.readFileSync(path.join(base,file),'utf8')
const write=(file,data)=>fs.writeFileSync(path.join(base,file),data)
const data=JSON.parse(read('index.json'))
for(const [i,k]of ['rose','clock','original'].entries()){
 const body=read(k+'.arkwork')
 const p=await prepareJob(body)
 const req=JSON.parse(fs.readFileSync(path.join(dirs[i],'job.json'),'utf8'))
 assert.deepEqual(p.parts,req.parts)
 assert.equal(p.outside.length,0)
 if(req.fingerprint)assert.equal(req.fingerprint,p.fingerprint)
 data[k].fingerprint=p.fingerprint
 if(k==='clock')p.exportFile(text=>write('clock.json',text))
 if(k==='rose'){
  assert.ok(p.anchors)
  const doc=JSON.parse(body),t=JSON.parse(doc.templateText)
  const files=stageFiles(t,doc.survey.layers,new Set(),null)
  for(const [file,content]of Object.entries(files))write(file,content)
  p.exportFile(bytes=>{
   const loaded=readStages(bytes)
   assert.deepEqual(loaded.t,t)
   write('RoseWalk.zip',bytes)
  })
 }
 console.log(k,p.parts.map(s=>s.ids.length),p.fingerprint.slice(0,12))
}
write('index.json',JSON.stringify(data))
