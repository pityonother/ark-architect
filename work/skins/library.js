// Pure data model. Visual recipes identify a registered cosmetic and a host
// tag. The actual ARK entry remains a single physical structure.
import {makeEntry} from '../exchange/exchange.js'
import {hasSkin,baseEntry,isProtected} from '../exchange/base.js'
import {identify,payload} from './presets.js'
import {parameters,proxy} from './parameters.js'

export const boxTags=['DecorBox_Small','DecorBox_Medium','DecorBox_Large']
export const sizes=['小型','中型','大型']
const tags=new Map(boxTags.map((v,i)=>[v,i]))
export const boxTag=tag=>tags.has(tag)
export const boxName=tag=>sizes[tags.get(tag)]||''
const norm=x=>(x||'').toLowerCase()
const quality=(cat,a)=>a.parts.some(p=>p[2].some(k=>cat.materials[k]?.kind==='plain'))?'简化材质':
 a.parts.some(p=>p[2].some(k=>cat.materials[k]?.map))?'本机贴图':'材质参数'
const regKey=e=>JSON.stringify([e.skin,e.skinId,e.skinVariant])
const labelRules=[
 [/chandelier|lantern|lamp|light|neon|candle|sconce|torch|glow|照明|灯/i,'灯光','吊灯 壁灯 霓虹 泰克 照明 蜡烛'],
 [/statue|statues|gargoyle|atlas |cupid|bust|sculpt|trophy|skull|animal|figurine/i,'雕塑','雕像 丘比特 石像鬼 艺术 摆件 动物'],
 [/tree|plant|palm|fern|vines?|ivy|bush|lily|hedge|wreath|leaves|flower|pot |bamboo|shrub|cacti|grass|bonsai/i,'绿植','树 枝 棕榈 藤蔓 盆栽 常春藤 花 植物'],
 [/fountain|water|pond|pool|well|garden|bench|outdoor|street|bridge|rock|stone /i,'庭院','花园 喷泉 水景 瀑布 室外'],
 [/chair|furni|funirture|stool|table|bench|sofa|bathroom|kitchen|bed|couch|cabinet|shelf|piano|desk|seat|wardrobe/i,'家具','桌子 座椅 床 沙发 家居'],
 [/letters?|elegant|alphabet|tiki words|signs|mural|curtain|wall deco|banner|poster|painting|frame|ornament/i,'墙饰','字母 文字 标识 壁画 窗帘 挂饰'],
 [/computer|monitor|mouse|keyboard|screen|clock|socket|switch|icon|power|machine|airconditioner|scifi|factory/i,'设备','电脑 鼠标 显示器 钟表 电器 科幻'],
 [/food|drink|candy|fruit|skewer|bread|cocktail|sushi|cake|wine|dinner|juice/i,'餐饮','食物 饮品 水果 餐桌'],
 [/vaults|resources|weapons|armor|blueprints/i,'标牌','箱子 图标 仓储 物品'],
 [/wall|door|window|railing|pillar|gate|fence/i,'墙柱','墙体 门窗 柱子 栏杆'],
 [/floor|ceiling|roof|ramp|stairs/i,'楼板','地基 屋顶 天花板 楼梯 斜坡']
]
export function describe(cat,a){
 const s=cat.sets[a.s],model=cat.models[a.parts[0][0]].name
 const title=a.label&&!/^\d+$/.test(a.label)?a.label:(a.n===0&&s.title&&s.title.length<=25&&(!a.decor||!/Garden|Deco[r ]|STRUCTURES|Alphabet|Crafting|Chinese_|Furniture|Astral|Vines?|Weiyi|Tiki|Skins|Accessories|Clock|Food|Statues|Obsidian/i.test(s.title))?s.title:model)
 let source=[title,model,s.title,s.plugin,a.tag].join(' ')
 const type=labelRules.find(x=>x[0].test(title+' '+model))||labelRules.find(x=>x[0].test(source))
 return {title:title||model||s.title,source,model,category:type?.[1]||'摆件',extra:type?.[2]||'装饰品'}
}
export class Library{
 constructor(cat,db){
  this.cat=cat;this.db=db;this.looks=cat.looks;this.sets=cat.sets
  this.observed=new Map(cat.known.map(r=>[identify(r),r.uses]))
  this.hosts=new Map()
  for(const [p,d]of Object.entries(db)){
   if(!d.tag||d.tag==='None'||!d.item||isProtected(p,d))continue
   const k=norm(d.tag)
   if(!this.hosts.has(k))this.hosts.set(k,[])
   this.hosts.get(k).push(p)
  }
  for(const paths of this.hosts.values()){
   const rank=p=>100*Number(/Scaffolding|Door_Secret|Trapdoor_Secret|Mods[/]|Temporary/.test(p))+Math.max(0,['其他','石制','泰克','金属','木制','黏土','茅草'].indexOf(db[p].material))
   paths.sort((a,b)=>rank(a)-rank(b))
  }
  this.skins=new Map(this.sets.map((s,i)=>[regKey({skin:s.skin,skinId:s.id,skinVariant:s.cid}),i]))
  this.proxySets=new Map()
  this.sets.forEach((s,i)=>{
   if(!s.id)return
   const k=s.id+'|'+s.cid
   this.proxySets.set(k,this.proxySets.has(k)?null:i)
  })
  this.keys=new Map()
  this.groups=new Map()
  this.byTag=new Map()
  this.boxes=[];this.structures=[]
  this.looks.forEach((a,i)=>{
   a.id=i
   a.decor=boxTag(a.tag)
   a.family=norm(a.tag)
   for(const n of [a.n,...a.aliases||[]])this.keys.set(a.s+'|'+a.family+'|'+n,a)
   // Size variants with different shapes or names are different choices.
   const code=a.decor?JSON.stringify([a.s,a.n,a.label,a.parts.map(p=>p[0])]):String(i)
   let g=this.groups.get(code)
   if(!g){
    g={first:a,choices:[]}
    this.groups.set(code,g)
    ;(a.decor?this.boxes:this.structures).push(g)
   }
   if(!this.byTag.has(a.family))this.byTag.set(a.family,[])
   this.byTag.get(a.family).push(g)
   g.choices.push(a)
   a.group=g
  })
  for(const g of this.boxes){
   g.choices.sort((a,b)=>tags.get(a.tag)-tags.get(b.tag))
   g.first=g.choices[0]
   this.meta(g)
  }
 }
 meta(g){
  if(g.description)return g.description
  const a=g.first,s=this.sets[a.s],info=describe(this.cat,a)
  const path=this.paths(a)[0]
  const host=a.readOnly?'分件预览':a.decor?'装饰箱':(this.db[path]?.zh?.replace(/^(石制|泰克|金属|茅草|木制|黏土)/,'')||a.tag)
  const name=info.title.replace(/^Statues - /,'')
  const search=norm([info.source,/tek/i.test(info.source)?"泰克 科技":"",info.category,info.extra,s.pack,s.id,s.cid,host,a.n,a.label,s.skin].join(' '))
  const uid=JSON.stringify([s.id,s.cid,s.skin,a.tag,a.n])
  return g.description={...info,name,search,uid,host}
 }
 matches(a){return !!a&&this.paths(a).length>0}
 paths(a){return a.readOnly?[]:this.hosts.get(a.family)||[]}
 tag(e){return this.db[e?.structure]?.tag||''}
 box(e){return boxTag(this.tag(e))}
 protected(e){return !e||isProtected(e.structure,this.db[e.structure])}
 can(a,e){return !!a&&!a.readOnly&&!this.protected(e)&&norm(this.tag(e))===a.family}
 observedCount(e){return this.observed.get(identify(e))||0}
 preview(e){
  if(!e?.skin||e.skin==='None'||this.protected(e))return
  const generic=e.skin===proxy&&e.skinId>0
  const s=generic?this.proxySets.get(e.skinId+'|'+e.skinVariant):this.skins.get(regKey(e))
  if(s==null)return
  const set=this.sets[s]
  let params=parameters(e,set)
  // The observed, zero-valued stock short door has a float payload.
  if(!params&&e.skinId===0&&e.skinData?.floatParams?.length&&identify(e)!=null)params={variant:0}
  if(!params)return
  const look=this.keys.get(s+'|'+norm(this.tag(e))+'|'+params.variant)
  if(look)return {look,set,generic,...params}
 }
 resolve(e){return this.preview(e)?.look}
 quality(a){return quality(this.cat,a)}
 glass(a){
  const cat=this.cat,s=this.sets[a.s]
  for(const [id,,keys] of a.parts){
   for(const [,,slot] of cat.models[id].groups){
    const d=cat.materials[keys[slot]]
    if(!d?.alpha||!/glass|clearwindow/i.test(d.name))continue
    const alpha=s.opacity==null?d.alpha:Math.max(.05,Math.min(1,s.opacity))
    if(alpha<1)return alpha
   }
  }
  return null
 }
 apply(e,a,changeBox=false){
  if(this.protected(e))throw Error('温室构件保持原样')
  if(!this.can(a,e)){
   if(!changeBox||!this.box(e)||!a.decor||!this.matches(a))throw Error('皮肤与当前建筑类型不匹配')
   e={...e,structure:this.paths(a)[0]}
  }
  const current=this.preview(e)
  if(current?.look===a)return e
  // Only switch the VRT field within a family. A BSE setting belongs to the
  // instance, not to the catalog card, and may precede the variant on disk.
  if(current?.look.s===a.s&&e.skinData.stringParams.some(x=>!x.startsWith('VRT^'))){
   const strings=e.skinData.stringParams.slice(),i=strings.findIndex(x=>x.startsWith('VRT^'))
   if(i>=0)strings[i]='VRT^'+a.n
   else if(a.n)strings.push('VRT^'+a.n)
   return {...e,skinData:{...e.skinData,stringParams:strings}}
  }
  const s=this.sets[a.s],next={...e,skin:s.skin,skinId:s.id,skinVariant:s.cid,
   skinData:{...makeEntry('').skinData,stringParams:a.n?['VRT^'+a.n]:[]}}
  // Prefer an observed wire representation (including explicit VRT^0).
  if(!this.observedCount(next))for(const n of [a.n,...a.aliases||[]]){
   const alt={...next,skinData:{...next.skinData,stringParams:['VRT^'+n]}}
   if(this.observedCount(alt))return alt
  }
  return next
 }
 makeBox(a,loc={},rot={pitch:90}){
  if(!a?.decor||!this.matches(a))throw Error('该外观没有匹配的装饰箱')
  return this.apply(makeEntry(this.paths(a)[0],loc,rot),a)
 }
 // Carry an intentional decoration through an editor operation which
 // rebuilds a working copy. Never infer an unrelated skin on another host.
 carry(before,after){
  if(before.entries.length!==after.entries.length)return after
  return {...after,entries:after.entries.map((e,i)=>{
   const prev=before.entries[i]
   if(!hasSkin(prev)||this.protected(prev)||this.protected(e))return e
   if(prev.structure===e.structure||this.can(this.resolve(prev),e))return {...e,...payload(prev)}
   return e
  })}
 }
 summary(entries){
  let total=0,resolved=0,known=0,boxes=0
  for(const e of entries){
   if(this.box(e))boxes++
   // A handful of records retain a series or settings after the player
   // removes the skin. Keep their bytes without counting an active look.
   if(!e.skin||e.skin==='None'||this.protected(e))continue
   total++
   if(this.resolve(e)){resolved++;if(this.observedCount(e))known++}
  }
  return {total,resolved,known,boxes}
 }
 export(t,mode){
  if(mode==='all')return t
  return {...t,entries:t.entries.map(e=>this.protected(e)||mode==='observed'&&this.resolve(e)&&this.observedCount(e)?e:baseEntry(e))}
 }
}
