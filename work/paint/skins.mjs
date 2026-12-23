// Build presets only from non-empty skin records actually found in fixtures.
import {readFileSync,writeFileSync} from 'node:fs'
import {parseTemplate} from '../exchange/exchange.js'
const presets = new Map()
const labels = {
  StructureSkin_Tileset_Frontier_C:'边疆',
  StructureSkin_Tileset_FrontierGlass_C:'边疆玻璃',
  StructureSkin_ClearGlass_C:'Arkitects 透明玻璃',
  StructureSkin_Tileset_Nova_1_Astral_C:'星界 · Nova',
  StructureSkin_Tileset_Astral_Full_2_C:'星界 · 2',
  StructureSkin_Tileset_Astral_Full_3_C:'星界 · 3',
  StructureSkin_Tileset_Astral_Full_5_C:'星界 · 5',
  StructureSkin_Tileset_Astral_Full_6_White_C:'星界 · 白色',
  StructureSkin_Tileset_Astral_Full_7_Glass_C:'星界 · 玻璃',
  SS_PlasterWall_C:'灰泥墙面',
  StructureSkinCustomBP_C:'模组 1183089'
}
for(const [sample,part] of [[405,0],[2054,0],[1459,0],[452,0],[452,1]]){
  const data=parseTemplate(readFileSync(new URL(`../template-${sample}-building-${part}.json`,import.meta.url),'utf8'))
  for(const e of data.entries) {
    const {skin,skinId,skinVariant,skinData}=e
    if (skin==='None') continue
    const key=JSON.stringify([skin,skinId,skinVariant,skinData])
    if(!presets.has(key)) {
      const cls=skin.split('.').at(-1)
      const column=cls==='StructureSkin_Tileset_Frontier_C'?1:cls==='StructureSkin_Tileset_FrontierGlass_C'?2:0
      const stem=column?cls.slice(22,-2):skinId+'-'+skinVariant
      const serial=[...presets.values()].filter(o=>o.skin===skin&&o.skinVariant===skinVariant).length+1
      const name=(labels[cls]||cls)+(skinVariant?' · '+skinVariant:'')+(serial>1?' / 参数 '+serial:'')
      presets.set(key,{id:stem+'-'+serial,name,skin,skinId,skinVariant,skinData,column,sample,count:0,structures:[]})
    }
    const row=presets.get(key)
    ++row.count
    if(!row.structures.includes(e.structure))row.structures.push(e.structure)
  }
}
const all=[...presets.values()]
// A local holdout also had this exact public glass preset on double Tek doors.
// Keep only the target class, not the source file, building or its metadata.
all.find(s=>s.skinId===1062233 && s.skinVariant===210).structures.push(
  '/Game/PrimalEarth/StructuresPlus/Doors/Doors_Double/Tek/BP_DoubleDoor_Tek.BP_DoubleDoor_Tek_C'
)
if(new Set(all.map(x=>x.id)).size!==all.length)throw Error('non-unique skin IDs')
writeFileSync(new URL('./skins.json',import.meta.url),JSON.stringify(all))
console.log(all.map(s=>[s.id,s.name,s.count,s.structures.length]))
