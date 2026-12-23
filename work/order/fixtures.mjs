import fs from 'node:fs'
import path from 'node:path'
import {parseBinary} from '../exchange/native.js'
import {parseTemplate} from '../exchange/exchange.js'
import {fileURLToPath} from 'node:url'
const root=fileURLToPath(new URL('../',import.meta.url))
const assets=process.env.ARK_STRUCTURE_DATA||'C:/ADK101/Projects/ShooterGame/Content/PrimalEarth/Structures/Templates'
export function bundled(){
 const all=[]
 for(const kind of ['Default','Featured']){
  const file=path.join(assets,kind+'StructureTemplateData.uasset')
  if(!fs.existsSync(file))continue
  const b=fs.readFileSync(file)
  for(let p=12;p<b.length;p++){
   if(b[p]!==0x78||b.readUInt32LE(p-8)!==1)continue
   const len=b.readUInt32LE(p-12)
   if(len<16||len>b.length-p+8)continue
   try{all.push(parseBinary(b.subarray(p-8,p-8+len)));p+=len-9}
   catch(e){console.warn(kind,p,e.message)}
  }
 }
 return all
}
export function sources(){
 const folder=process.env.ARK_TEMPLATE_DIR||'C:/Program Files (x86)/Steam/steamapps/common/ARK Survival Ascended/ShooterGame/Saved/StructureTemplates'
 const read=k=>parseTemplate(fs.readFileSync(path.join(root,k),'utf8'))
 const wikily=fs.readdirSync(root).filter(k=>/^template-.*\.json$/.test(k)).map(read)
 const local=[],seen=new Set()
 const shape=t=>JSON.stringify(t.entries.map(e=>[e.structure,...['x','y','z'].map(k=>e.loc[k].toFixed(2)),...['pitch','yaw','roll'].map(k=>e.rot[k].toFixed(2)),!!e.bIsFlipped]).sort())
 for(const t of wikily)seen.add(shape(t))
 if(fs.existsSync(folder))for(const k of fs.readdirSync(folder).filter(k=>/\.template$/i.test(k))){
  const t=parseBinary(fs.readFileSync(path.join(folder,k))),key=shape(t)
  if(seen.has(key))continue
  seen.add(key);local.push(t)
 }
 return {wikily,local,devkit:bundled(),demo:[read('snap/showcase.json'),read('snap/starter.json')]}
}
