import fs from 'node:fs'
import path from 'node:path'
import {fileURLToPath} from 'node:url'
import {parseTemplate} from '../exchange/exchange.js'
import {assembleGTP} from './assembly.js'
import {unpack,landscape} from './field.js'
import {sceneModels,staticWorld} from './scenery.js'
import {readInstances} from './instances.js'
import {audit} from '../snap/audit.js'
import {analyze} from '../order/analyze.js'
import {groundOptions} from './probe.js'

export const HERE=path.dirname(fileURLToPath(import.meta.url))
export const read=f=>JSON.parse(fs.readFileSync(path.join(HERE,f),'utf8'))
export const original=i=>parseTemplate(fs.readFileSync(path.join(HERE,'../template-452-building-'+i+'.json'),'utf8'))
export const combine=(d=60)=>assembleGTP(original(0),original(1),d)
export const catalog=read('../snap/catalog.json')
catalog.collision=read('../collision/shapes.json')
export const atlas=read('atlas.json'),scene=read('hazards.json'),cases=read('cases.json')
scene.context=read('context.json')
const excess=read('clearing.json'),setPieces=read('foliage.json'),rocks=read('scenery.json')
const rockModels=sceneModels(rocks,fs.readFileSync(path.join(HERE,'scenery.gz')))
export function world(name){
 const m={...atlas.areas[name],clearSeeds:excess[name]}
 const field=landscape({...m,area:name},unpack(m,fs.readFileSync(path.join(HERE,name+'.gz'))),scene)
 field.instances=readInstances(setPieces.areas[name],fs.readFileSync(path.join(HERE,'foliage-'+name+'.gz')),setPieces.models)
 field.scenery=staticWorld(rocks.areas[name],fs.readFileSync(path.join(HERE,'scenery-'+name+'.gz')),rockModels)
 return field
}
export async function run(t,q,opts={}){
 const report=await audit(catalog,t.entries)
 return analyze(catalog,t.entries,report,{...groundOptions(q),...opts})
}
