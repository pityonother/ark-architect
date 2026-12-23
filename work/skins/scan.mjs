// No network requests. Only recipe fields with a known model are added to the private catalog.
import fs from 'node:fs'
import path from 'node:path'
import {gunzipSync} from 'node:zlib'
import {parseTemplate,stringifyTemplate} from '../exchange/exchange.js'
import {parseBinary} from '../exchange/native.js'
import {hasSkin,isProtected} from '../exchange/base.js'
import {deco,identify,payload,registry} from './presets.js'
import assert from 'node:assert/strict'
const dir=process.env.ASA_STUDIO_GAME||'C:/Program Files (x86)/Steam/steamapps/common/ARK Survival Ascended/ShooterGame'
const bins=path.join(dir,'Saved/StructureTemplates')
const mods=path.join(dir,'Binaries/Win64/ShooterGame/Mods/83374')
const here='output/skins/'
const read=p=>JSON.parse(fs.readFileSync(p))
const db={...read('snap/catalog.json').classes,...read(here+'snap/catalog.json').classes}
const models={...read('mesh/meshes.json'),...read(here+'cosmetics.json').meshes}
const ap=read(here+'cooked/StructureSkin_ClearGlass.json').Package
const cc=read(here+'cooked/StructureSkin_Tileset_Decor.json').Package
const installed={}
for(const f of fs.readdirSync(mods).filter(f=>/^\d+_\d+$/.test(f))){
 const folder=path.join(mods,f)
 const plugs=fs.readdirSync(folder).filter(p=>fs.existsSync(path.join(folder,p,p+'.uplugin')))
 if(plugs.length)installed[Number(f.split('_')[0])]={version:f.split('_')[1],plugins:plugs}
}
const plugin=(id,name)=>installed[id]?.plugins.includes(name)
const library=read('tiers/eligible.json'),seen=new Set(),registryEntries=new Map()
const tally=()=>({files:0,entries:0,withSkin:0,filesWithSkin:0,boxes:0,withBox:0,boxFiles:0,clearGlass:0,glassFiles:0,protected:0,known:0,unknown:0,byModel:{},roundtrips:0})
const wikily=tally(),local=tally(),special={}
const locKey=(pack)=>pack+'.'+pack.split('/').at(-1)+'_C'
function resolve(e){
 const tag=db[e.structure]?.tag,params=e.skinData?.stringParams
 if(!tag||!identify(e)||isProtected(e.structure,db[e.structure]))return null
 const v=params[0]||''
 if(e.skin===locKey(ap)&&e.skinId===1062233&&e.skinVariant===210&&plugin(1062233,'ArkitectsParadise')&&
    (params.length===0||/^-?(?:0(?:\.\d{1,7})?|1)$/.test(v))&&models['ap/'+tag]){
  return {group:'glass',name:'通透玻璃',model:'ap/'+tag,option:v||'默认',offset:Number(v)||0}
 }
 if(deco(e)&&e.skin===locKey(cc)&&e.skinId===1179719&&e.skinVariant===25569&&plugin(1179719,'CastleCraftStructures')&&(!params.length||/^VRT\^[0-3]$/.test(v))){
  const n=Number(v.split('^')[1]||0),model='cc/'+tag+'/'+n
  if(models[model])return {group:'castle',name:'石像鬼',model,option:v||'默认'}
 }
 if(e.skinId===0&&e.skinVariant===0&&!params.length&&e.skin.startsWith('/Game/Packs/Frontier/')&&models[e.skin+'|'+tag]){
  const glass=e.skin.includes('FrontierGlass')
  return {group:glass?'frontierglass':'frontier',name:glass?'边境玻璃':'边境建筑',model:e.skin+'|'+tag,option:'默认'}
 }
 return null
}
function visit(t,label,z){
 z.files++
 z.entries+=t.entries.length
 let boxes=0,skins=0,glass=0
 for(const e of t.entries){
  if(deco(e))z.boxes++
  if(!hasSkin(e))continue
  z.withSkin++;skins++
  if(deco(e)&&e.skin!=='None'){z.withBox++;boxes++}
  if(e.skin===locKey(ap)){z.clearGlass++;glass++}
  if(isProtected(e.structure,db[e.structure])){z.protected++;continue}
  const r=resolve(e)
  if(!r){z.unknown++;continue}
  z.known++;z.byModel[r.group]=(z.byModel[r.group]||0)+1
  const k=identify(e)
  if(!registryEntries.has(k))registryEntries.set(k,{...r,structure:e.structure,variant:e.variant,...payload(e),uses:0,source:label})
  registryEntries.get(k).uses++
 }
 if(skins){
  z.filesWithSkin++
  const s=stringifyTemplate(t)
  assert.equal(stringifyTemplate(parseTemplate(s)),s)
  z.roundtrips++
 }
 if(boxes)z.boxFiles++
 if(glass)z.glassFiles++
 if(label==='GTP HQ' || ['#2281/1','#2330/1','#452/1','#212/1'].includes(label))special[label]={entries:t.entries.length,boxes,glass,skins}
}
for(const w of library.items)for(const f of w.files)if(!seen.has(f.hash)){
 seen.add(f.hash)
 visit(parseTemplate(gunzipSync(fs.readFileSync('wikily/cache/gzip/'+f.hash+'.gz')).toString()),'#'+w.id+'/'+f.order,wikily)
}
for(const f of fs.readdirSync(bins).filter(f=>f.endsWith('.template'))){
 visit(parseBinary(new Uint8Array(fs.readFileSync(path.join(bins,f)))),f.includes('GTP HQ')?'GTP HQ':'本机样本',local)
}
const recipes=[...registryEntries.values()].sort((a,b)=>b.uses-a.uses)
const stats={installed:Object.keys(installed).length,artistPack:!!installed[1714782],mods:[1062233,1179719].map(id=>({id,...installed[id]})),wikily,local,special,recipes:recipes.length}
const reg=registry(recipes,db)
for(const rec of recipes){
 const plain={structure:rec.structure,variant:rec.variant}
 const made=reg.apply(plain,rec)
 assert.equal(reg.match(made),rec)
 assert.equal(reg.match(reg.clear(made)),null)
}
fs.writeFileSync(here+'profiles.json',JSON.stringify({recipes,stats,installed}))
fs.writeFileSync(here+'Scan.json',JSON.stringify(stats,null,2))
console.log(stats)
