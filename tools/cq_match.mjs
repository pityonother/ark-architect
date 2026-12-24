// Inference only. Transfers with verified poses are handled before these picks.
// Never use an earlier guessed choice as a donor when the caller patches in place.
import {hasSkin} from '../work/exchange/base.js'

const names=new Set(['++1','+1','00099','哨塔','BOOS台','boss台1356建筑',
 'boss fight platform','Aberration','the treehouse','小木屋','风车—1'])
const tagOf=(lib,e)=>lib.tag(e).toLowerCase()
const cache=new WeakMap()

function anchors(t,lib){
 const hit=cache.get(t)
 if(hit?.lib===lib)return hit
 const rows=[]
 for(const e of t.entries){
  const a=lib.resolve(e)
  if(a&&!a.readOnly&&!a.partial&&!a.decor&&!lib.protected(e))
   rows.push({a,e,tag:tagOf(lib,e)})
 }
 const state={lib,rows}
 cache.set(t,state)
 return state
}

function active(lib,e,a){
 return lib.can(a,e)&&!a.partial&&!a.decor&&lib.resolve(lib.apply(e,a))===a
}
function registered(lib,e,id,cid,n=0){
 const s=lib.proxySets.get(id+'|'+cid)
 if(s==null)return null
 const a=lib.keys.get(s+'|'+tagOf(lib,e)+'|'+n)
 return active(lib,e,a)?a:null
}
function squared(e,v){
 return (e.loc.x-v.loc.x)**2+(e.loc.y-v.loc.y)**2+(e.loc.z-v.loc.z)**2
}

// Keep both tower copies consistent. The 16 beams per tower have no saved
// looks. Two counterparts in 00099 retain the series number 6. The vertical
// half-thin gap is on the central alabaster shaft, not on the outer rail.
const tower={
 pillar_thin:[1176885,1008],pillar_half_thin:[1176885,1008],
 pillar_half:[1176885,1008],pillar_flat_half:[1376200,6],
 ceiling_quarter:[1376200,6],roof_tri_inverted:[1376200,6],
 ceiling_triangle:[1376200,5],door_window:[1376200,5]
}

function special(lib,e,name,k){
 if((name==='++1'||name==='+1')&&k==='pillar_flat_thin')
  return [1263098,3331,'推配，沿用灯架半柱的东方系列 3331，改选同系列细梁']
 if(name==='哨塔'||name==='00099'){
  const pair=tower[k]
  if(pair){
   const why=k==='ceiling_quarter'?'参照 00099 两根梁残留的系列 6':
    pair[1]===1008?'沿塔身雪花石膏柱延伸至同轴支撑与半柱':
    pair[1]===6?'沿用塔檐的精灵木构系列 6':'沿用塔身三角天花与窗框的精灵系列 5'
   return [...pair,'推配，'+why]
  }
 }
 if(name==='风车—1'&&k==='ladder')return [1062233,212,'推配，楼梯沿用工程中的 ArkitectsParadise 模组，选木质系列搭配木梁']
 if(name==='the treehouse'&&k==='platform_tree')return [1062233,212,'推配，原内置套件无树平台款，新增 ArkitectsParadise 木质平台依赖']
 if(name==='boss fight platform'&&k==='transmitter')return [1336891,101,'推配，原内置套件无发射器款，新增 FACTORYHANGAR 工业发射器依赖']
 return null
}

// Strictly prefer an existing host on the same storey before falling back
// to another floor. Reuse the registered variant, not its instance transforms.
function nearby(e,k,state){
 const {lib,rows}=state
 let best=null
 for(const row of rows){
  if(row.tag!==k||!active(lib,e,row.a))continue
  const v=row.e
  const sameLevel=Math.abs(v.loc.z-e.loc.z)<=1
  const tier=(v.structure===e.structure?0:2)+(sameLevel?0:1)
  const distance=squared(e,v)
  if(!best||tier<best.tier||tier===best.tier&&distance<best.distance)
   best={tier,distance,a:row.a,sameLevel}
 }
 if(best)return {a:best.a,reason:best.sameLevel?'推配，取同层最近同类构件的皮肤与变体':'推配，取邻层同类构件的皮肤与变体'}
 // Stock doors and gates often have no own exemplar. Use the tile set
 // attached to the matching frame rather than an unrelated automatic door.
 const mate={door_double:'wall_doorway_double',gate:'gateframe',
  railing_sloped_left_inverted:'railing_sloped_left'}[k]
 if(!mate)return null
 for(const row of rows){
  if(row.tag!==mate)continue
  const a=lib.keys.get(row.a.s+'|'+k+'|0')
  if(!active(lib,e,a))continue
  const distance=squared(e,row.e)
  if(!best||distance<best.distance)best={distance,a}
 }
 return best?{a:best.a,reason:'推配，沿用最近配套门框或相邻斜栏杆的建筑套件'}:null
}

export function pick(e,i,t,lib,context){
 if(!names.has(t.name)||hasSkin(e)||lib.protected(e)||lib.box(e))return null
 const state=anchors(t,lib),k=tagOf(lib,e),choice=special(lib,e,t.name,k)
 return (choice&&registered(lib,e,choice[0],choice[1]))||nearby(e,k,state)?.a||null
}

export function evidence(e,i,t,lib,a){
 const k=tagOf(lib,e),choice=special(lib,e,t.name,k)
 if(choice&&registered(lib,e,choice[0],choice[1])===a)return choice[2]
 return nearby(e,k,anchors(t,lib))?.reason||'外观推配'
}
