// Material changes operate on actual ASA structure classes, never string substitution.
// Original greenhouse entries are protected even if the active scope is "all".
import {solve} from '../snap/solve.js'
import {parseTemplate,stringifyTemplate} from '../exchange/exchange.js'
import {baseEntry,baseTemplate,isProtected} from '../exchange/base.js'
export {hasSkin,isProtected} from '../exchange/base.js'
import {strToU8,zipSync} from 'fflate'
export const ids={'茅草':'Thatch','木制':'Wood','黏土':'Adobe','石制':'Stone','金属':'Metal','泰克':'TEK'}
export const tiers=Object.keys(ids)
export const ALL='全部'
const shape=['tag','base','snaps','flags','extra','rotate','rotateTags']
const eq=(a,b)=>a===b||JSON.stringify(a)===JSON.stringify(b)
const family=p=>/_(Inverted|Alt)(?:_|\.|$)/i.exec(p)?.[1]?.toLowerCase()||''
const ordinary=(p,d)=>p.startsWith('/Game/')&&!isProtected(p,d)&&tiers.includes(d?.material)&&d?.item&&!!d.base&&
 !/SecretDoorways|Scaffolding|Door_Secret/i.test(p)&&
 /^(Floor|Ceiling|Fence|Wall|Railing|Pillar|Roof|Ramp|Stairs|Ladder|GateFrame|Door|Gate|GarageDoor)(_|$)/.test(d.tag)
function match(a,b){
 // The excluded field only controls in-world replacement of a preexisting actor.
 // Geometry, attachment points and placement rules for new structures must agree.
 const keys=new Set([...Object.keys(a.rules||{}),...Object.keys(b.rules||{})])
 return shape.every(k=>eq(a[k],b[k]))&&[...keys].every(k=>k==='PreventReplacementOfStructureClassTypes'||eq(a.rules?.[k],b.rules?.[k]))
}
// Tek door leaves have their own parent class. Only these known sockets may
// cross that boundary. Verify both leaves on the same actual frame below.
const frameTag=new Map([['Door_Short','Wall_Doorway_Short'],['Door_Window','Wall_Window'],
 ['Door_Ceiling','Ceiling_Doorway'],['Door_Single','Wall_Doorway'],['Door_Double','Wall_Doorway_Double'],
 ['Gate_Large','GateFrame_Large'],['Gate','GateFrame']])
const frameTypes=new Set(frameTag.values())
function conditionalDoor(a,b){
 if(!frameTag.has(a.tag))return false
 // The thatch single door overrides unsnapped placement. Only a confirmed
 // same-position frame snap admits a change to or from that class.
 const thatch=a.tag==='Door_Single'&&(a.material==='茅草'||b.material==='茅草')
 if(!thatch&&a.material!=='泰克'&&b.material!=='泰克')return false
 if(!['tag','flags','snaps','rotate','rotateTags'].every(k=>eq(a[k],b[k])))return false
 return (eq(a.extra,b.extra)||['Door_Double','Gate'].includes(a.tag))&&
   a.snaps.endsWith('/Door_Base_SM')&&a.rules?.bRequiresSnapping&&b.rules?.bRequiresSnapping
}
function exact(catalog,parent,p,e){
 return solve(catalog,parent,p,e.loc,e.rot.yaw).some(o=>
  Math.hypot(o.loc.x-e.loc.x,o.loc.y-e.loc.y,o.loc.z-e.loc.z)<=1&&
  ['pitch','yaw','roll'].every(k=>Math.abs((((o.rot[k]-e.rot[k])%360)+540)%360-180)<.25))
}
function checkDoors(template,index,swaps,doors,skip){
 if(!doors.size)return
 const {catalog,db}=index,frames=new Map()
 for(const [i,e]of template.entries.entries()){
  const tag=db[e.structure]?.tag
  if(!frameTypes.has(tag))continue
  if(!frames.has(tag))frames.set(tag,[])
  frames.get(tag).push([i,e])
 }
 for(const i of doors){
  const e=template.entries[i],p=e.structure,q=swaps.get(i),tag=frameTag.get(db[p].tag)
  if(e.bIsFlipped&&!db[q].rules?.bIsFlippable){skip(i,'目标不支持翻面');continue}
  if(e.variant&&e.variant!=='None'){skip(i,'特殊变体');continue}
  const match=(frames.get(tag)||[]).some(([j,frame])=>{
   if(!exact(catalog,frame,p,e))return false
   const converted=swaps.has(j)?{...frame,structure:swaps.get(j)}:frame
   return exact(catalog,converted,q,e)
  })
  if(!match)skip(i,'框体吸附未核实')
 }
}
export function makeCatalog(catalog,meshes){
 const db=catalog.classes, candidates=Object.keys(db).filter(p=>ordinary(p,db[p])&&catalog.snaps[db[p].snaps]?.length)
 const targets=new Map(tiers.map(name=>[name,new Map()])),sources=new Map()
 for(const p of candidates){
  const d=db[p]
  if(isProtected(p,d)||!meshes[p])continue
  const m=new Map()
  for(const q of candidates){
   const b=db[q]
   // Separate reversed wooden small walls and inverted roofs from the standard models.
   if(d.tag!==b.tag||d.material===b.material||family(p)!==family(q)||!(match(d,b)||conditionalDoor(d,b)))continue
   m.set(b.material,m.has(b.material)?null:q)
  }
  let found=false
  for(const [tier,q] of m)if(q&&meshes[q]){
   targets.get(tier).set(p,q)
   found=true
  }
  if(found){
   sources.set(p,d.material)
  }
 }
 return {catalog,db,sources,targets}
}
export function profile(t,index,locked=new Set()){
 const counts=new Map(),fixed=new Map()
 let green=0,held=0,count=0
 t.entries.forEach((e,i)=>{
  const p=e.structure,d=index.db[p],m=index.sources.get(p)
  if(isProtected(p,d)){green++;return}
  if(locked.has(i)){held++;return}
  if(!m){fixed.set(p,(fixed.get(p)||0)+1);return}
  counts.set(m,(counts.get(m)||0)+1);count++
 })
 const sources=[...counts].sort((a,b)=>b[1]-a[1])
 return {sources,green,held,count,fixed,other:t.entries.length-count-green-held}
}
export const available=(t,index,locked)=>profile(t,index,locked).sources
// A material with many small pieces must not silently mask the foundations.
export const defaultSource=options=>options.length===1?options[0][0]:ALL
export function planUpgrade(template,index,{source=ALL,target='泰克',locked=new Set(),enabled=null}={}){
 const {db,targets}=index,mapping=targets.get(target)
 if(!mapping||source!=='全部'&&!tiers.includes(source))throw Error('未知的材质类别')
 const doors=new Set(),reasons=new Map()
 const types=new Map(),protectedTypes=new Map(),unmatched=new Map(),swaps=new Map(),green=new Set()
 let inspected=0,held=0,skipped=0,same=0,filtered=0
 template.entries.forEach((e,i)=>{
  const p=e.structure,d=db[p]
  if(isProtected(p,d)){green.add(i);protectedTypes.set(p,(protectedTypes.get(p)||0)+1);return}
  if(!index.sources.has(p)||source!==ALL&&d.material!==source)return
  if(locked.has(i)){held++;return}
  if(d.material===target){same++;return}
  inspected++
  const q=mapping.get(p)
  if(!q){
   if(!enabled||enabled.has(p)){skipped++;unmatched.set(p,(unmatched.get(p)||0)+1);reasons.set(i,'无同型构件')}else filtered++
   return
  }
  let pair=types.get(p)
  if(!pair){pair={p,q,count:0,enabled:!enabled||enabled.has(p)};types.set(p,pair)}
  pair.count++
  if(!pair.enabled){filtered++;return}
  swaps.set(i,q)
  if(conditionalDoor(d,db[q]))doors.add(i)
 })
 checkDoors(template,index,swaps,doors,(i,reason)=>{
  const p=template.entries[i].structure
  swaps.delete(i);skipped++;reasons.set(i,reason)
  unmatched.set(p,(unmatched.get(p)||0)+1)
  if(!--types.get(p).count)types.delete(p)
 })
 return {source,target,reasons,inspected,swaps,green,held,same,filtered,types,protectedTypes,unmatched,skipped,replaced:swaps.size}
}
export function plansFor(t,index,options={}){
 return Object.fromEntries(tiers.map(target=>[target,planUpgrade(t,index,{...options,target})]))
}
// Prefer complete coverage. On a tie keep the highest tier already present,
// so a mixed thatch/wood/stone project does not unexpectedly cost Tek.
export function unifiedTier(options,plans){
 if(!options.length)return null
 if(options.length===1)return options[0][0]
 const existing=new Set(options.map(([m])=>m))
 const covered=k=>plans[k].replaced+plans[k].same
 return [...tiers].sort((a,b)=>covered(b)-covered(a)||Number(existing.has(b))-Number(existing.has(a))||tiers.indexOf(b)-tiers.indexOf(a))[0]
}
export function unify(template,index,locked=new Set()){
 const base=baseTemplate(template),info=profile(base,index,locked)
 if(info.sources.length<2)return {t:base,info,level:info.sources[0]?.[0]||null,plan:null}
 const plans=plansFor(base,index,{locked}),level=unifiedTier(info.sources,plans),plan=plans[level]
 const t=upgrade(base,plan)
 verifyUpgrade(base,t,plan,index)
 return {t,info,level,plan}
}
export function upgrade(template,plan){
 const entries=template.entries.map((e,i)=>{
  const target=plan.swaps.get(i)
  const base=baseEntry(e)
  return plan.green.has(i)?e:!target?base:{...base,structure:target}
 })
 return {...template,entries}
}
export function verifyUpgrade(source,copy,plan,index){
 const fail=s=>{throw new Error('副本核对失败 · '+s)}
 if(!eq({...source,entries:null},{...copy,entries:null})||source.entries.length!==copy.entries.length)fail('模板资料或总数变化')
 const {db,targets}=index
 for(const [i,e] of source.entries.entries()){
  const next=copy.entries[i],q=plan.swaps.get(i),d=db[e.structure],base=baseEntry(e)
  if(!next||baseEntry(next)!==next)fail('构件 #'+i+' 未恢复基础外观')
  if(!q||plan.green.has(i)||isProtected(e.structure,d)){
   if(!eq(isProtected(e.structure,d)?e:base,next))fail('未选中的构件 #'+i+' 发生变化')
   continue
  }
  if((plan.source!==ALL&&d?.material!==plan.source)||targets.get(plan.target)?.get(e.structure)!==q||db[q]?.material!==plan.target||next.structure!==q)fail('构件类别 #'+i)
  for(const k of new Set([...Object.keys(base),...Object.keys(next)])){
   if(k==='structure')continue
   if(!eq(base[k],next[k]))fail('构件 #'+i+' 字段 '+k)
  }
 }
 return true
}
export function serialize(template,plan,index){
 const s=stringifyTemplate(upgrade(template,plan))
 verifyUpgrade(template,parseTemplate(s),plan,index)
 return s
}
export function suffix(plan){
 return '-'+ids[plan.target]+'.json'
}
export function archive(template,plans,index,prefix){
 const files={}
 // No path separators, parent segments, or drive prefixes in user-provided names.
 const safe=prefix.replace(/[\\/:*?"<>|\x00-\x1f]/g,'-').replace(/^\.+/,'').slice(0,75)||'ARK'
 files[safe+'-base.json']=strToU8(stringifyTemplate(baseTemplate(template)))
 const notes=['方舟建筑工坊 · 材质副本','base 为换材前的基础建筑。普通构件使用基础外观，保留染色、变体、坐标及朝向。','温室整条记录按原样保留。工程锁定件、无对应形态的建筑保留原构件类型。','']
 let copies=0
 for(const pl of Object.values(plans)){
  if(!pl.swaps.size)continue
  const f=safe+suffix(pl)
  files[f]=strToU8(serialize(template,pl,index))
  notes.push(f+'　'+pl.source+' → '+pl.target+'　换类 '+pl.replaced+' 件，未通过同型匹配 '+pl.skipped+' 件，温室保护 '+pl.green.size+' 件。')
  copies++
 }
 if(!copies)throw Error('当前范围没有可导出的换材副本。')
 if(template.entries.length>2000)notes.push('超过 2,000 件，建议在工坊内分段导出。')
 notes.push('各份文件沿用原模板名称，请按文件名区分。未进行游戏内测试。')
 files['说明.txt']=strToU8('\ufeff'+notes.join('\r\n'))
 return {bytes:zipSync(files,{level:4}),copies}
}
