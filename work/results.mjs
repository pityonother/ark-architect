import fs from 'node:fs'
import {audit} from './snap/audit.js'
import {parseTemplate,stringifyTemplate} from './exchange/exchange.js'
import {strict as assert} from 'node:assert'
const cat=JSON.parse(fs.readFileSync('snap/catalog.json')), meshes=JSON.parse(fs.readFileSync('mesh/meshes.json'))
const results={}
for(const id of ['405','2054','1459','452','12','starter','showcase']){
 const file=id==='showcase'?'snap/showcase.json':id==='starter'?'snap/starter.json':id==='12'?'template-452-building-1.json':'template-'+id+'-building-0.json'
 const original=fs.readFileSync(file,'utf8'), t=parseTemplate(original),rows=await audit(cat,t.entries)
 const counts=Object.fromEntries(['exact','angle','none','unknown'].map(s=>[s,rows.filter(x=>x.state===s).length]))
 const skinned=t.entries.filter(e=>e.skin!=='None')
 results[id]={name:t.name,author:t.creator,pieces:t.entries.length,classes:new Set(t.entries.map(e=>e.structure)).size,mesh:t.entries.filter(e=>meshes[e.structure]).length,skin:skinned.length,skinModels:skinned.filter(e=>meshes[e.skin+'|'+cat.classes[e.structure].tag]).length,roundtrip:original===stringifyTemplate(t),...counts,inspect:rows.flatMap((r,i)=>r.state==='exact'?[]:[{index:i,name:cat.classes[t.entries[i].structure].zh,state:r.state}])}
 assert(results[id].roundtrip)
 console.log(id,results[id].pieces,counts)
}
fs.writeFileSync('results.json',JSON.stringify(results,null,2))
