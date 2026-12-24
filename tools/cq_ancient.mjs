// A visual reconstruction, not a list of variants recovered from the video.
// The suspended shell retained five OrientalSanctum 3331 records: the three
// ramps and both flanking corners of the entrance eave, all variant zero.
// The same pack's 3329 supplies its gates. Leave every original dye alone.
import {hasSkin} from '../work/exchange/base.js'

const pagoda=3331,gates=3329
const foundation='古风-1973建筑（地基版）',suspended='古风！'

function variant(tag,h){
 // Working in cm relative to the foundation version keeps different snaps
 // at the same physical level on both assemblies visually consistent.
 if(tag==='gateframe')return 2 // No roof: the entrance already has its own eave.
 if(tag==='gate')return 4
 if(tag==='ramp')return h<150?8:0 // Only the six lowest ramps are steps.
 if(tag.startsWith('ramp_corner'))return 0
 if(tag==='roof')return h===3090?3:0 // 3090 is the middle of a continuous slope.
 if(tag==='roof_quarter')return 1
 if(tag==='pillar_half'){
  // End posts on the high ridges and two wings. Other half posts carry beams.
  if(h===3615)return 7
  if(h===3165)return 8
 }
 if(tag==='wall_large')return h<1300?1:2
 if(tag==='wall'){
  if(h>=2790)return 1
  if(h<1200)return 3
  return h===1740||h===2490?4:2
 }
 if(tag==='wall_quarter')return 3
 if(tag.startsWith('wall_sloped'))return 0
 if(tag==='door_double')return h<1200?0:3
 if(tag==='wall_doorway_double')return 0
 if(tag==='railing')return h<500?0:1
 if(tag==='railing_half')return 1
 if(tag==='ceiling_square'||tag==='floor_square')return h<250?2:0
 return 0
}

export function pick(e,i,t,lib,context){
 if(t.name!==foundation&&t.name!==suspended)return null
 if(hasSkin(e)||lib.protected(e))return null
 const tag=lib.tag(e).toLowerCase()
 const cid=tag==='gateframe'||tag==='gate'?gates:pagoda
 const s=lib.proxySets.get('1263098|'+cid)
 if(s==null||lib.sets[s].plugin!=='OrientalSanctum')return null
 const h=Math.round(e.loc.z+(t.name===suspended?1552.5:0))
 const a=lib.keys.get(s+'|'+tag+'|'+variant(tag,h))
 return lib.can(a,e)&&!a.partial?a:null
}
