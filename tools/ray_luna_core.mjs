// Coordinates are global foundation units on X and Y, centimetres on Z.
import assert from 'node:assert/strict'
import {mkdirSync,readFileSync,writeFileSync} from 'node:fs'
import {Library} from '../work/skins/library.js'
import {makeEntry,newTemplate} from '../work/exchange/exchange.js'
const work=new URL('../work/',import.meta.url)
export const root=new URL('output/ray-luna/',work)
mkdirSync(root,{recursive:true})
const read=f=>JSON.parse(readFileSync(new URL(f,work)))
export const save=(f,obj)=>writeFileSync(new URL(f,root),JSON.stringify(obj))
const db={...read('snap/catalog.json').classes,...read('output/skins/snap/catalog.json').classes}
const cat=read('output/skins/index/all-catalog.json')
const lib=new Library(cat,db)
const modIds={2:1308587,3:1376200,6:1376200,9:1247925,10:1247925,210:1062233,212:1062233,1012:1176885,1013:1176885,3337:1263098,3338:1263098,48115:1375642,48119:1375642,48121:1375642,4120:1375642}
const round=x=>Number(x.toFixed(4))||0
export function blank(name){
  return {template:newTemplate(name),zones:[],offset:[0,0,0]}
}
export function addTo(part){
  return ({x,y,z,tag='DecorBox_Small',cid=48119,mod=modIds[cid],n=0,scale=1,yaw=0,pitch=tag.startsWith('DecorBox')?90:0,roll=0,dye=0,zone,entry=null})=>{
    const ix=lib.proxySets.get(mod+'|'+cid), look=lib.keys.get([ix,tag.toLowerCase(),n].join('|'))
    const loc=Object.fromEntries([x*300,y*300,z].map((v,i)=>['xyz'[i],round(v-part.offset[i])]))
    const rot={yaw:round(yaw),pitch:round(pitch),roll:round(roll)}
    let e
    if(entry)e={...structuredClone(entry),loc,rot}
    else {
      assert(look&&!look.partial&&!look.readOnly,'Cosmetic not available '+JSON.stringify({mod,cid,tag,n}))
      const hosts=lib.paths(look),host=hosts.find(p=>db[p].material==='泰克')??hosts[0]
      e=lib.apply(makeEntry(host,loc,rot),look)
      if(scale!==1){
        const src=cat.sets[ix]
        const [low,high]=src.extents||[0,0]
        assert(src.scale&&scale>=low&&scale<=high,'BSE out of range '+JSON.stringify({cid,n,scale}))
        e.skinData.stringParams.push('BSE^0|0|0|'+round(scale))
      }
      assert(lib.resolve(e)===look)
    }
    if(dye)e.colors=Array.isArray(dye)?Array.from({length:6},(_,i)=>dye[i]||0):Array(6).fill(dye)
    assert(zone && Object.values(loc).every(Number.isFinite))
    part.template.entries.push(e)
    part.zones.push(zone)
    return e
  }
}
export function baseline(){
  const src=read('output/manta-pie/rayDock1/full2/source.json')
  return Object.fromEntries(['hub','left','right','tail'].map((k,i)=>[k,src[i]]))
}
export function emit(parts,lights=[],sample=false){
 const dest=sample?new URL('coupon/',root):root
 mkdirSync(dest,{recursive:true})
 const write=(file,obj)=>writeFileSync(new URL(file,dest),JSON.stringify(obj))
 const all=Object.values(parts).flatMap(p=>p.template.entries)
 write('pieces.json',parts)
 write('master.json',{...newTemplate('白鳐 · 霁月试样'),entries:all})
 write('lights.json',lights)
 console.log('pieces',Object.values(parts).map(p=>p.template.entries.length),all.length,'lamps',lights.length)
}
