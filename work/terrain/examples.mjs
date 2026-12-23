// Capture the same short instructions and object references as the editor.
import {catalog as c,world,cases,combine,HERE} from './fixtures.mjs'
import {initialSite} from './field.js'
import {profile,inspect} from './probe.js'
import {recommend,constructionLines} from './verdict.js'
import {checklist} from './site-ui.js'
import {obBrief,direction,records} from './obstacles.js'
import fs from 'node:fs'
import path from 'node:path'
import assert from 'node:assert/strict'
const dir=path.resolve(HERE,'../../outputs/GTP-Genesis')
const {t,layers}=combine(),p=profile(c,t.entries,layers[1].ids),f=world('Bog')
const cards={}
for(const id of ['clear','west','rough']){
 const r=inspect(p,f,{...initialSite(),...cases[id]})
 const v=recommend(r,f,{catalog:c,t},layers)
 const file='GTP-'+id+'-check.txt'
 const readings=records(r).filter(w=>w.kind==='real').map(e=>({name:e.label,dir:direction(r.site,e.pos),ids:e.ids}))
 const sheet=checklist(r,v)
 fs.writeFileSync(path.join(dir,file),sheet)
 assert.equal(fs.readFileSync(path.join(dir,file),'utf8'),sheet)
 const fixed=v.fix
 if(fixed){
  assert.equal(v.kind,'structure')
  assert.deepEqual(v.check.site,r.site)
  assert.equal(v.check.failures.length,0)
  const name=id==='west'?'03-West-supported':'05-Slope-supported'
  const other=JSON.parse(fs.readFileSync(path.join(dir,name+'.arkwork'),'utf8'))
  assert.deepEqual(JSON.parse(other.templateText).entries,JSON.parse(JSON.stringify(fixed.t)).entries)
  assert.deepEqual(other.survey.layers,fixed.layers)
 }
 cards[id]={file,title:v.title,action:v.action,reason:v.reason,items:readings,summary:obBrief(r),fixes:fixed?constructionLines(fixed):[]}
 console.log(id,v.title,v.kind,readings.length, fixed?.t.entries.length||t.entries.length)
}
fs.writeFileSync(path.join(HERE,'examples.json'),JSON.stringify(cards,null,2)+'\n')

