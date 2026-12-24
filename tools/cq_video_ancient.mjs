// Both lamp templates record #92 on hanging posts. The eight lamps in
// +1 record VRT 3 / BSE 1.5, used to restore 24 bare Tek lights in ++1.
// Beam, interior wall and floor hues are visual estimates, not recovered IDs.
import {partsFor} from '../work/atelier/styles.js'

const ground='古风-1973建筑（地基版）'
const high='古风！'

export function plan(e,i,t,lib,ctx){
 const lamp=t.name==='++1'||t.name==='+1'
 if(!lamp&&t.name!==ground&&t.name!==high)return null
 if(lib.protected(e)||e.colors?.some(Boolean))return null
 const a=lib.resolve(e),set=lib.sets[a?.s]
 if(!a||set?.plugin!=='OrientalSanctum'||set.cid!==3331)return null
 const tag=lib.tag(e).toLowerCase()
 const h=Math.round(e.loc.z+(t.name===high?1552.5:0))
 // Above the entrance a ramp with the same structure tag uses a tile model.
 const steps=tag.startsWith('stairs')||tag==='ramp'&&a.n===8
 const eave=!steps&&/^(roof|ramp)/.test(tag)
 const floor=/^(ceiling_square|floor_square)$/.test(tag)
 const beam=tag==='ceiling_quarter'||tag==='pillar_flat_thin'
 const column=tag.startsWith('pillar')||tag.startsWith('railing')
 const dyes={}
 let zone,reason
 if(lamp){
  if(tag!=='pillar_flat_thin')return null
  zone='灯架横梁'
  reason='参考廊桥教程 1:34 的金棕色横梁和 3:21 的深木质感。保留半柱原色、灯笼变体及缩放'
 }else if(steps||floor){
  zone=steps?'踏步与楼梯':h<250?'首层地面':'室内楼面'
  reason=h<250?'地基和天花版的首层用同一深木色':'内层按木质踏步和楼面推配较浅暖木色'
 }else if(eave){
  zone='屋脊与檐边'
  reason='保留瓦片底色，只调节实际抹灰区'
 }else if(beam||column){
  zone=beam?'横梁':'立柱与栏杆'
  reason='按木质构架推定，同层檐廊和室内立柱保持一致'
 }else{
  zone='门窗与墙体'
  reason='按材质分开处理浅墙、深框与木格，不染玻璃'
 }
 for(const {slot,material} of partsFor(e,lib)){
  if(e.colors?.[slot])continue
  if(material==='MI_Wood1')dyes[slot]=lamp?111:floor||steps?(h<250?108:16):column?10:107
  if(material==='MI_Wood1_2')dyes[slot]=10
  if(material==='MI_Concrete1')dyes[slot]=115
 }
 return Object.keys(dyes).length?{look:null,dyes,reason,zone}:null
}
