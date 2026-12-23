// Aggregate observed cosmetic payloads only. Never include file names or authored geometry.
import fs from 'node:fs'
import path from 'node:path'
import {gunzipSync} from 'node:zlib'
import {parseTemplate} from '../exchange/exchange.js'
import {parseBinary} from '../exchange/native.js'
import {hasSkin,isProtected} from '../exchange/base.js'
import {identify,payload} from './presets.js'
const game=process.env.ASA_STUDIO_GAME||'C:/Program Files (x86)/Steam/steamapps/common/ARK Survival Ascended/ShooterGame'
const dest=process.env.ASA_STUDIO_CACHE||'output/skins/index'
const seen=new Set(), rows=new Map()
let checked=0,missing=0
const known=new Set(JSON.parse(fs.readFileSync(path.join(dest,'registrations.json'))).map(t=>JSON.stringify([t.skin,t.id,t.cid])))
const builtin=path.join(dest,'builtin.json')
if(fs.existsSync(builtin))for(const t of JSON.parse(fs.readFileSync(builtin)))known.add(JSON.stringify([t.skin,0,0]))
function visit(t){
 checked++
 for(const e of t.entries){
  if(!hasSkin(e)||isProtected(e.structure)||!known.has(JSON.stringify([e.skin,e.skinId,e.skinVariant])))continue
  const key=identify(e)
  if(!key||e.skinData.stringParams.some(k=>!/^VRT\^\d+$/.test(k)))continue
  if(!rows.has(key))rows.set(key,{structure:e.structure,variant:e.variant,...payload(e),uses:0})
  rows.get(key).uses++
 }
}
if(fs.existsSync('tiers/eligible.json')){
 for(const w of JSON.parse(fs.readFileSync('tiers/eligible.json')).items)for(const f of w.files)if(!seen.has(f.hash)){
  seen.add(f.hash)
  const gz='wikily/cache/gzip/'+f.hash+'.gz'
  if(!fs.existsSync(gz)){missing++;continue}
  visit(parseTemplate(gunzipSync(fs.readFileSync(gz)).toString()))
 }
}
const saved=path.join(game,'Saved/StructureTemplates')
if(fs.existsSync(saved))for(const name of fs.readdirSync(saved).filter(f=>f.endsWith('.template'))){
 try{visit(parseBinary(new Uint8Array(fs.readFileSync(path.join(saved,name)))))}catch{missing++}
}
const file=path.join(dest,'evidence.json')
fs.writeFileSync(file+'.part',JSON.stringify([...rows.values()]))
fs.renameSync(file+'.part',file)
console.log({checked,missing,recognized:rows.size})
