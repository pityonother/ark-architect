// Reproducible, derivative-only color studies for the 16 local source files.
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {existsSync,mkdirSync,readFileSync,renameSync,writeFileSync} from 'node:fs'
import {join} from 'node:path'
import {fileURLToPath} from 'node:url'
import {setColor,palette} from '../work/paint/paint.js'
import {partsFor} from '../work/atelier/styles.js'
import {Library} from '../work/skins/library.js'
import {parseBinary} from '../work/exchange/native.js'
import {encodeNative} from '../work/exchange/writer.js'
import {stringifyTemplate} from '../work/exchange/exchange.js'
import {encodeGroupNative} from './group_native.mjs'
import * as ancient from './cq_video_ancient.mjs'
import * as towers from './cq_video_towers.mjs'
import * as frontier from './cq_video_frontier.mjs'
import * as sea from './cq_video_sea.mjs'
import * as villa from './cq_video_villa.mjs'

const root=fileURLToPath(new URL('../',import.meta.url))
const src=join(root,'local-data/collections/changqing'),full=src+'-completed',dest=src+'-video'
const sha=x=>createHash('sha256').update(x).digest('hex')
const read=f=>JSON.parse(readFileSync(join(root,f)))
const lib=new Library(read('work/output/skins/index/all-catalog.json'),{
 ...read('work/snap/catalog.json').classes,...read('work/output/skins/snap/catalog.json').classes})
const regionDir='work/output/skins/index/'
const regions=read(regionDir+'frontier-colors/index.json')
assert.equal(regions.catalogHash,sha(readFileSync(join(root,regionDir,'all-catalog.json'))))
for(const k of Object.keys(regions.models))lib.cat.models[k].dyeUV=1
for(const [k,m] of Object.entries(regions.materials))lib.cat.materials[k].regions=m
const index=readFileSync(join(src,'index.json')),parent=readFileSync(join(full,'index.json'))
const prev=JSON.parse(parent),raw=JSON.parse(index).items
const cues=read('work/output/video-check/surface-cues.json')
assert.equal(prev.source,sha(index))
assert.equal(prev.items.length,16)
assert.equal(raw.length,16)
const notes=[
 ['以短架原件的八盏灯为依据，沿用补回的 24 盏红穗灯和 1.5 倍比例。横梁取金棕。','从梁底核对悬挂方向。原档未含后加的完整桥面、树木与侧灯。'],
 ['保留原件 8 盏灯的 VRT 3 与 1.5 倍缩放，金棕色横梁与长架相接。','半柱沿用作者的 92 号。六边青灯是其他装饰，不替换这组吊灯。'],
 ['三塔、双亭和连廊能对上。紫色是定位投影，沿用精灵系列，圆顶与廊架用浅灰白。','阶梯和低层连廊用象牙木色，塔内楼板用浅灰及银灰收边，色号推定。'],
 ['只作粉树庭院试配。巨树教程的放射结构和单干特征均不足以对应。','保留粉树和藤蔓参数，树下楼板、楼梯按浅木搭配，未把树冠粉色涂满内墙。'],
 ['候选的洞穴栈桥没有同时出现双圆台和大锥顶，保留蒸汽、边境与海洋系列。','双圆台以古铜、烟灰木分开屋面和内部楼板，保留蒸汽柱廊及海洋三角拼板。'],
 ['按翼片、金环及中轴核对，压暗护栏，垂饰用深金和琥珀色。','平台内缘改钢灰，玻璃、铬面、白色翼片保留。与 1356 版重合部分同色。'],
 ['观星台有盘龙和圆形中心，不能确认是这座星纹平台。独立于两份中文 BOSS 台。','木铺板采用炭灰和深木色，衬托原金属星纹。围挡内缘与侧桥接续同色。'],
 ['沿用 1263 版中轴和翼片的配色，顶部高冠没有清楚的成品镜头。','共同平台内缘为钢灰，玻璃与铬面保留；额外结构按原材质处理。'],
 ['候选世界树的树冠与圆形基座不足以确认环廊树屋。保留现有系列。','深青屋面配树皮褐立柱，螺旋梯和楼板用浅木调，保留金属外圈和 33 件温室。'],
 ['与天花版共享正面，教程没有单独拍清地基版。沿用中式皮肤，按木构、浅墙与深檐推配。','首层地面用深木，上层楼板和踏步偏暖，保留门扇玻璃。室内未获原片确认。'],
 ['正面轮廓和定位步骤对应。教程的泰克施工面及皮肤菜单不足以确认成品套系。','沿用中式皮肤，首层深木、楼上暖木、浅墙深框，按两份同源结构对齐。'],
 ['单塔定位与三塔中心塔相符。沿用精灵白木和石膏，投影紫光未作为染料。','以同高度的中心塔核对塔内楼板、门洞和横梁，明暗层次为推配。'],
 ['对照 34 秒木色小屋，保留边境木构皮肤。57 秒的灰白版本是旁边的另一栋。','从 DevKit 读取边境木构分区，压暗屋面与梁架，楼板和脚踏面配暖木色。'],
 ['原件未存皮肤，海岛候选建筑布局不同。按海边木屋主题选浅木、海蓝屋面和奶油色廊柱。','栈道和露台区分收边，室内及阁楼选暖木。海洋平台底座保持原样。'],
 ['按成品把橙金腰线收至右侧双窗和入口左侧，入口与最右侧配木饰板。','外场与入口首排铺浅砖，深灰花岗岩近似内侧地毯，深色玻璃沿用原件。'],
 ['成品两层白色尖桩用同系列 VRT 0 替代原档平顶 VRT 7。保留鱼鳞瓦造型，调为深酒红。','按俯拍以精灵石材近似 99 块暖白铺砖，其中 85 块原有深砖。环廊蜜色，室内暖木，外庭树木和家具未新增。']
]
function optionalGrove(e,t){
 if(t.name!=='aaaaaaaaa111222333'||e.skinId!==1376200||e.skinVariant!==5)return
 const k=lib.tag(e)
 if(!/^(Ceiling_|Stairs)/i.test(k))return
 const dyes={}
 for(const {slot} of partsFor(e,lib))dyes[slot]=slot===0?114:slot===1?115:105
 return {zone:k.startsWith('Stairs')?'树下楼梯':'树下楼板',reason:'候选未确认，按粉树下浅木内饰试配',dyes}
}
const add=(m,k)=>m[k]=(m[k]||0)+1
const property=e=>[e.skinId,e.skinVariant,lib.resolve(e)?.n??null]
const extra=e=>({...e.skinData,stringParams:e.skinData.stringParams.filter(x=>!x.startsWith('VRT^'))})
function load(folder,row){
 const bytes=readFileSync(join(folder,row.native+'.template')),json=readFileSync(join(folder,row.native+'.json'))
 assert.equal(sha(bytes),row.native)
 assert.equal(sha(json),row.hash)
 const t=parseBinary(bytes)
 assert.equal(sha(stringifyTemplate(t)),row.hash)
 return t
}
function build(row,p){
 const id=p+1,original=load(src,raw[p]),base=load(full,row),t=structuredClone(base)
 const cue=cues.find(x=>x.id===id)
 assert.equal(row.from.original,raw[p].native)
 assert.equal(row.from.base,original.name)
 assert.equal(original.entries.length,base.entries.length)
 t.name=original.name
 const changes=[],zones={},colors={},styles={},models={},slabs={}
 let colorCount=0,lookCount=0,slots=0,resolved=0,keepDyes=0
 const ctx={original},[outside,inside]=notes[p]
 for(let i=0;i<t.entries.length;i++){
  let e=t.entries[i]
  const a=lib.resolve(e),tag=lib.tag(e),was=base.entries[i]
  if(a)resolved++
  const slab=/^(Floor_|Ceiling_|Beam_)/i.test(tag)
  if(slab)add(slabs,'total')
  if(e.colors.some(Boolean))keepDyes++
  const plan=a&&!lib.protected(e)&&!e.colors.some(Boolean)?
    ancient.plan(e,i,t,lib,ctx)||villa.plan(e,i,t,lib,ctx)||sea.plan(e,i,t,lib,ctx)||frontier.plan(e,i,t,lib)||towers.plan(e,i,t,lib,ctx)||optionalGrove(e,t):null
  if(plan){
   const {look,dyes,zone,reason}=plan
   if(look){
    assert(lib.can(look,e)&&!look.partial)
    assert(([14,15].includes(id)&&original.entries[i].skin==='None')||
      (id===16&&tag==='Floor_Square'&&e.skinVariant===1015&&lib.sets[look.s].cid===1)||
      (id===16&&/^Railing/i.test(tag)&&e.skinVariant===48115&&a.n===7&&look.n===0&&look.s===a.s))
    e=t.entries[i]=lib.apply(e,look)
    assert.equal(lib.resolve(e),look)
    if(id===16&&tag==='Floor_Square'&&was.skinData.stringParams.length){
     assert.deepEqual(was.skinData.stringParams,['|hyperrocks|T|||','11768850'])
     assert.deepEqual(extra(e),{...extra(was),stringParams:[]})
    }else assert.deepEqual(extra(e),extra(was))
    assert.notDeepEqual(property(e),property(was))
    lookCount++
   }
   const eligible=partsFor(e,lib).map(r=>r.slot)
   for(const [index,dye] of Object.entries(dyes)){
    const slot=Number(index)
    assert(eligible.includes(slot)&&!e.colors[slot]&&palette[dye]&&dye>0)
    assert(setColor(e,slot,dye))
    add(colors,dye);slots++
   }
   if(Object.keys(dyes).length)colorCount++
   if(slab)add(slabs,'changed')
   add(zones,zone)
   changes.push({part:i+1,tag,zone,reason,from:property(was),to:property(e),dyes})
  }
  if(lib.protected(was)||!a||was.colors.some(Boolean))assert.deepEqual(e,was)
  const source=original.entries[i]
  const bse=x=>x.skinData.stringParams.filter(v=>v.startsWith('BSE^'))
  assert.deepEqual(bse(e),bse(was))
  if(bse(source).length)assert.deepEqual(bse(e),bse(source))
  if(source.colors.some(Boolean))assert.deepEqual(source.colors,e.colors)
  for(const field of ['structure','loc','rot','bIsFlipped','variant','containerName','miscEntryData'])
   assert.deepEqual(source[field],e[field])
  const final=lib.resolve(e)
  if(final){
   add(styles,lib.sets[final.s].plugin+' / '+e.skinVariant+' / VRT '+final.n)
   for(const [key] of final.parts)add(models,lib.cat.models[key].name)
  }
 }
 const reverse=structuredClone(t)
 reverse.name=base.name
 for(const {part} of changes)for(const k of ['skin','skinId','skinVariant','skinData','colors'])
  reverse.entries[part-1][k]=base.entries[part-1][k]
 assert.deepEqual(reverse,base)
 assert.equal(resolved,row.from.originalCount+row.from.count)
 const title=t.name=row.title.replace(/补肤$/,cue.status==='待确认'?'参考配色':'原片配色')
 const bytes=encodeGroupNative(t)
 assert.deepEqual(parseBinary(bytes),t)
 assert.deepEqual(parseBinary(encodeNative(t)),t)
 const json=stringifyTemplate(t),native=sha(bytes),hash=sha(json)
 const status=cue.status,note=outside+' '+inside.replaceAll('；','。')
 const from={...row.from,parent:row.native,colorCount,lookCount,status,note}
 const item={title,creator:t.creator,n:t.entries.length,native,hash,aliases:[title+'.template'],from}
 const audit={id,...item,clips:[...(id===16?[['BV167EJ6MEZJ',16,'尖桩与红瓦'],['BV167EJ6MEZJ',25,'环廊和楼梯']]:id===15?[['BV1JgEP6oEHq',11,'入口地面与腰线']]:[]),...cue.clips],film:cue.film,outside,inside,slabs,styles,models,changes,colors,slots,zones,keepDyes}
 console.log(id,title,'调色',colorCount,'外观',lookCount,'槽',slots,'楼板梁',slabs)
 return {item,audit,bytes,json}
}

function write(name,bytes){
 const file=join(dest,name)
 if(existsSync(file)){
  const old=readFileSync(file)
  if(sha(old)===sha(bytes))return
  assert(['index.json','audit.json'].includes(name))
  const dir=join(dest,'history',sha(old))
  mkdirSync(dir,{recursive:true})
  writeFileSync(join(dir,name),old)
 }
 writeFileSync(file+'.part',bytes)
 renameSync(file+'.part',file)
}
const built=prev.items.map(build),items=built.map(x=>x.item),audit=built.map(x=>x.audit)
const sum=f=>audit.reduce((s,a)=>s+f(a),0)
const totals={pieces:sum(a=>a.n),adjusted:sum(a=>a.changes.length),dye:sum(a=>a.from.colorCount),
 looks:sum(a=>a.from.lookCount),slots:sum(a=>a.slots),preserved:sum(a=>a.keepDyes),
 slabs:sum(a=>a.slabs.total||0),adjustedSlabs:sum(a=>a.slabs.changed||0)}
console.log(totals)
assert.equal(totals.pieces,17994)
assert.equal(totals.preserved,10)
assert.equal(totals.slabs,6542)
assert.equal(sum(a=>a.from.originalCount+a.from.count),17960)
assert.equal(sum(a=>a.from.protected),33)
assert.equal(sum(a=>a.id===16?a.changes.filter(x=>x.zone==='白色尖桩栏杆').length:0),47)
assert.equal(audit[15].from.lookCount,146)
assert.equal(audit[14].from.lookCount,171)
assert.equal(sha(readFileSync(join(src,'index.json'))),sha(index))
assert.equal(sha(readFileSync(join(full,'index.json'))),sha(parent))
if(process.argv.includes('--publish')){
 mkdirSync(dest,{recursive:true})
 for(const {item,bytes,json} of built){
  write(item.native+'.template',bytes)
  write(item.native+'.json',json)
 }
 const legend=palette.filter(p=>p&&audit.some(a=>a.colors[p.id])).map(({id,zh,hex})=>({id,zh,hex}))
 write('audit.json',JSON.stringify({totals,legend,audit},null,1))
 write('index.json',JSON.stringify({source:sha(index),parent:sha(parent),items},null,1))
}
