import {styles,design,partsFor,copy} from './styles.js'
import {setColor} from '../paint/paint.js'

export {copy}
const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b)
const skin=e=>[e.skinId,e.skinVariant,e.skin,e.skinData]
export const sourceStyle={id:'custom',title:'原件副本',description:'以原有皮肤和染料为起点，自由调整。',swatches:[]}

export function differences(base,t){
 let paint=0,looks=0,changed=0
 t.entries.forEach((e,i)=>{
  const a=base.entries[i],p=!same(e.colors,a.colors),s=!same(skin(e),skin(a))
  if(p)paint++
  if(s)looks++
  if(p||s)changed++
 })
 return {paint,looks,changed}
}

export class Draft{
 constructor(base,lib,style,locked){
  this.lib=lib
  this.style=style
  this.locked=locked
  this.base=base
  const custom=style===sourceStyle
  this.t=custom?copy(base):design(base,lib,style.id)
  if(custom)this.t.name=(base.name||'建筑')+' · 自定义'
  for(const i of locked)if(base.entries[i])this.t.entries[i]=copy(base.entries[i])
  this.initial=this.t.entries.slice()
  this.past=[];this.future=[]
  this.index()
 }
 index(){
  this.regions=this.t.entries.flatMap((e,i)=>this.locked.has(i)?[]:
    partsFor(e,this.lib).map(r=>({...r,i,dye:e.colors?.[r.slot]??0})))
  this.stats=differences(this.base,this.t)
  this.image=null
 }
 // Keep a snapshot of color membership while trying different replacements.
 // Otherwise merging red into blue and then trying gold also recolors all blue.
 groupDyes(){
  this.sourceDyes=new Map(this.regions.map(r=>[6*r.i+r.slot,r.dye]))
 }
 groupOf(r){return this.sourceDyes?.get(6*r.i+r.slot)??r.dye}
 targets(scope,selected,role,dye){
  return this.regions.filter(r=>scope==='dye'?this.groupOf(r)===dye:
    scope==='pick'?selected.has(r.i)&&(role==='*'||r.role===role||'slot'+r.slot===role):r.role===role)
 }
 modify(map){
  const patches=[]
  for(const [i,next] of map){
   const prev=this.t.entries[i]
   if(!this.locked.has(i)&&prev&&!same(next,prev))patches.push({i,prev,next})
  }
  if(!patches.length)return 0
  this.past.push(patches)
  if(this.past.length>50)this.past.shift()
  this.future=[]
  this.write(patches,'next')
  return patches.length
 }
 write(patches,key){
  for(const p of patches)this.t.entries[p.i]=p[key]
  this.index()
 }
 travel(redo){
  const a=redo?this.future:this.past,b=redo?this.past:this.future
  if(!a.length)return false
  const patches=a.pop()
  this.write(patches,redo?'next':'prev')
  b.push(patches)
  return true
 }
 reset(){return this.modify(this.initial.entries())}
 paint(regions,id){
  const map=new Map()
  for(const {i,slot} of regions){
   const e=this.t.entries[i]
   if(!map.has(i))map.set(i,{...e,colors:[...(e.colors||[])]})
   setColor(map.get(i),slot,id)
  }
  return this.modify(map)
 }
 changeLook(ids,a){
  const lib=this.lib,map=new Map()
  for(const i of ids){
   const e=this.t.entries[i]
   if(!lib.can(a,e)||a.partial||this.locked.has(i))continue
   // A theme change cannot safely translate another mod's custom parameters.
   const params=e.skinData||{}
   const extra=Object.entries(params).some(([key,x])=>key==='stringParams'?
     x.some(s=>!/^VRT\^\d+$/.test(s)):x?.length)
   if(extra&&lib.resolve(e)?.s!==a.s)continue
   const next=lib.apply(e,a)
   if(next===e)continue
   if(extra)next.skinData={...params,stringParams:next.skinData.stringParams}
   if(lib.resolve(next)===a)map.set(i,next)
  }
  return this.modify(map)
 }
}

export function drafts(base,lib,locked=new Set()){
 return new Map([...styles,sourceStyle].map(s=>[s.id,new Draft(base,lib,s,locked)]))
}
