import {makeEntry,newTemplate} from '../exchange/exchange.js'
import {boxTags} from './library.js'

// Original demonstration. Each decoration is one ordinary editable ARK record.
// Select by registration title, not by a build-dependent array index.
export const gardenName='翼影庭院 · 装饰样板'
export function garden(lib){
 const floor=lib.hosts.get('floor_square')?.find(k=>k.endsWith('/Floor_Tek.Floor_Tek_C'))
 if(!floor)return null
 const demo=newTemplate(gardenName)
 demo.creator='ARK Architect'
 demo.description='独立试摆工程。单击装饰后可更换变体，按 B 继续摆放同款，按 K 打开皮肤库。包含本机模组外观，未在游戏中验证。'
 const entries=demo.entries
 const finishes=new Map()
 for(const g of lib.structures){
  const a=g.first
  if(a.tag==='Floor_Square'&&lib.sets[a.s].title==='Garden'&&lib.matches(a))finishes.set(lib.meta(g).name,a)
 }
 for(let y=-2;y<=3;y++)for(let x=-3;x<=3;x++){
  if((y===-2||y===2)&&Math.abs(x)===3||y===3&&Math.abs(x)>1)continue
  const e=makeEntry(floor,{x:x*300,y:y*300})
  const style=Math.abs(x)===3||y===-2||y===2&&Math.abs(x)===2?'Garden Grass':x===0?'Garden':
   y===3||Math.abs(x)===2?'Coral Stone Floor':'Garden Cobblestone'
  const a=finishes.get(style)
  entries.push(a?lib.apply(e,a):e)
 }
 const first=entries.length
 const choices=new Map()
 for(const group of lib.boxes){
  const meta=lib.meta(group)
  const title=lib.sets[group.first.s].title
  choices.set(title+'/'+meta.name,group)
 }
 function put(label,x,y,yaw=0,size=0,pack='Garden'){
  const g=choices.get(pack+'/'+label)
  if(!g)return
  const a=g.choices.find(a=>a.tag===boxTags[size])||g.first
  // Top of the local Tek foundation's walkable plate, in UE centimetres.
  entries.push(lib.makeBox(a,{x,y,z:59.5},{pitch:90,yaw}))
 }
 put('Griffin Sculpture',0,-152,0,2)
 for(const sign of [-1,1]){
  put('Hedge Plant 7',sign*324,-566,0,1)
  put('Flowers - Rose Wall 1',sign*272,-397,sign*8)
  put('Planter - Madagascar Dragon Tree',sign*650,-538,sign*20,1)
  put('Hedge Plant 6',sign*892,-278,0,1)
  put('Lights - Harp Lamp Post',sign*897,0,90,1)
  put('Hedge Plant 1',sign*882,277,0,1)
  put('Flowers - Rose Bush 1',sign*679,344,sign*35)
  put('Flowers - Rose Wall 2',sign*462,567,0)
  put('Hedge Plant 3',sign*310,647)
  put('Flowers - Rose Cluster',sign*294,747)
 }
 put('Furniture - Garden Sofa',-483,18,0,1)
 put('Furniture - Glass Garden Table',-232,107)
 put('Furniture - Garden Chair',-474,289,-36)
 put('Dodo Sculpture',492,142,8,1)
 put('Planter - Fan Palm',470,-420,52,1)
 put('Wolf Pup',-216,897,18,0,'Statues')
 put('Gargoyle 02',216,897,-22,0,'Decor Skins')
 return entries.length===first?null:demo
}
