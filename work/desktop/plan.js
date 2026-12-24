// The file sent to PIE and the file exported from this panel use the same splitter.
import {parseTemplate,stringifyTemplate} from '../exchange/exchange.js'
import {stageFiles,stageZip} from '../terrain/assembly.js'

// Only observations of built actors can be counted as skin matches. A partial
// test can omit whole stages, or include extra skins on otherwise plain rows.
export function skinTally(plan,report){
 const wanted=new Set()
 for(const {ids,template} of plan.parts)template.entries.forEach((e,i)=>{
  if(e.skin && e.skin!=='None')wanted.add(ids[i])
 })
 const missing=new Set(report.issues.map(q=>q.index))
 if(report.roseSequence){
  const observed=new Set(report.observedIndices)
  for(const id of wanted)if(!observed.has(id))missing.add(id)
 }else{
  for(const {ids} of plan.parts.slice(report.stages.length))for(const id of ids)missing.add(id)
 }
 const changed=new Set(report.skinDifferences)
 let matched=0,unbuilt=0
 for(const id of wanted){
  if(missing.has(id))unbuilt++
  else if(!changed.has(id))matched++
 }
 return {matched,unbuilt,wanted:wanted.size}
}

export async function fingerprint(parts){
 const canonical=JSON.stringify(parts,(_,v)=>v!==null&&typeof v==='object'&&!Array.isArray(v)?
  Object.fromEntries(Object.keys(v).sort().map(k=>[k,v[k]])):v)
 const bytes=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(canonical))
 return Array.from(new Uint8Array(bytes),b=>b.toString(16).padStart(2,'0')).join('')
}

export async function prepareJob(body){
 const p=JSON.parse(body), t=parseTemplate(p.templateText)
 const n=t.entries.length,locked=p.locked?.length??0
 const layers=p.survey?.layers??[],site=p.survey?.site??null
 const options=[t,layers,new Set(),site]
 let parts=[],link=null
 if(n>2000){
  const files=stageFiles(...options)
  const stages=JSON.parse(files['alignment.json']).stages
  parts=stages.map(s=>({template:parseTemplate(files[s.filename]),ids:s.ids}))
  link=stages[1]?.link
 }else if(n)parts.push({template:t,ids:t.entries.map((_,i)=>i)})
 const outside=[]
 for(const {template,ids} of parts)template.entries.forEach(({loc:{x,y,z}},i)=>{
  if(Math.abs(x)>4500||Math.abs(y)>4500||Math.abs(z)>6000)outside.push(ids[i])
 })
 const anchors=parts.length===2 && link?.method==='anchor'
 // IDs are part of the signature. Moving a piece between stages invalidates a prior result.
 const hash=await fingerprint(parts)
 return {parts,fingerprint:hash,n,outside,locked,link,anchors,
  exportFile(download){
   if(!n)throw Error('请先添加构件。')
   if(parts.length>1)download(stageZip(...options),' · 分段施工.zip','application/zip')
   else download(stringifyTemplate(t),' · 实测输入.json')
  }}
}
