// Browser and batch publisher share the same lossless writer. A suggestion
// is an immutable download plan, never a mutation of the working model.
import {strToU8,strFromU8,zipSync,unzipSync} from 'fflate'
import {stringifyTemplate,parseTemplate} from '../exchange/exchange.js'
import {stageZip,readStages} from '../terrain/assembly.js'
import {expandOrder,orderedCopy,phaseArchive} from './order_copy.js'
const indices=n=>Array.from({length:n},(_,i)=>i)
export function labelFor(r){
 if(r.fix?.mode==='limit')return '超长分段'
 const state=r.fix?.mode==='full'?'整份调序':r.fix?.mode==='phase'?'分段施工':'保留顺序'
 if(r.fresh)return state+(r.left?' · 余 '+r.left+' 对':' · 常规新增已消除')
 if(r.ground)return state+' · 柱脚接地情景'
 if(!r.swaps)return '保持原件'
 if(r.potential)return '存在未排入构件'
 return '未见新增放置命中'
}
export const extraName=r=>(r.fix?.mode==='limit'?'-Split':r.fix?.mode==='phase'?'-Stages':r.fix?.mode==='full'?'-Ordered':'')+
 (r.ground&&!r.fresh?'-Ground':'')+(r.left||r.groundLeft?'-Residual':'')+(r.fix&&r.fix.mode!=='full'?'.zip':'.json')
export const describePlan=r=>[
 (r.fresh||r.ground||r.fix)?labelFor(r):'保持原顺序',
 r.fix?.mode==='full'?'重排 '+r.fix.moved+' 个索引，沿用原位置与朝向。':r.fix?.mode==='phase'?'先导入 01-base.json，再按同一原点与朝向导入 02-part.json，后装 '+r.fix.delay.length+' 件。':r.fix?.mode==='limit'?'超过单份 2,000 件，按已排与未排构件分组，第二组仍有前置条件。':'',
 r.fresh?'常规新增 '+r.fresh+' → '+r.left+' 对。':'',
 r.ground?'假设底柱接地时新增 '+r.ground+' → '+r.groundLeft+' 对，未判断具体地形。':'',
 r.pending?'常规推演原有未排入 '+r.pending+' 件，全部随版本保留。':'',
 r.fix?.mode==='phase'&&r.fix.delay.some(i=>r.fix.pending.includes(i))?'其中 '+r.fix.delay.filter(i=>r.fix.pending.includes(i)).length+' 件后装件依赖底柱接地假设。':'',
 r.potential?'未排入构件另有 '+r.potential+' 对方向性提示。':'',
 r.note||'',
 '仅离线推演，未在游戏中测试。'
].filter(Boolean).join(' ')
export function publishPlan(text,r){
 if(!r?.fix)return text
 const t=parseTemplate(text),fix=r.fix,n=t.entries.length
 if(fix.mode==='full'){
  const ids=expandOrder(n,fix.edits)
  return stringifyTemplate(orderedCopy(t,ids))
 }
 let bytes
 if(fix.mode==='phase')bytes=phaseArchive(t,fix.delay,fix.anchors,fix.pending,fix.frontEdits)
 else if(fix.mode==='limit'){
  const mask=new Set(fix.pending),groups=[{name:'可排入构件',ids:indices(n).filter(i=>!mask.has(i)),role:'base'},{name:'原有未排入构件',ids:fix.pending,role:'part'}]
  bytes=stageZip(t,groups,new Set(),null)
 }else throw Error('未知施工版本')
 const files=unzipSync(bytes)
 files['版本说明.txt']=strToU8('\uFEFF'+r.target+' · '+describePlan(r)+'\r\n仅将编号开头的 JSON 作为模板锤文件。alignment.json 供工坊重组时使用。\r\n')
 const result=zipSync(Object.fromEntries(Object.entries(files).map(([k,v])=>[k,[v,{mtime:new Date(2026,11,22)}]])),{level:5})
 if(stringifyTemplate(readStages(result).t)!==text)throw Error('分段导出回读不一致')
 return result
}
export async function checksum(text){
 const binary=await globalThis.crypto.subtle.digest('SHA-256',strToU8(text))
 return Array.from(new Uint8Array(binary),b=>b.toString(16).padStart(2,'0')).join('')
}
const lookups=new WeakMap()
function indexFor(fleet){
 if(!lookups.has(fleet)){
  const map=new Map()
  for(const f of Object.values(fleet.files))for(const r of f.rows)if(r.fix||r.fresh||r.ground)map.set(r.sha,r)
  lookups.set(fleet,map)
 }
 return lookups.get(fleet)
}
export async function matchedPlan(fleet,text,r=null){
 if(!fleet)return null
 if(!globalThis.crypto?.subtle){
  if(r)throw Error('浏览器未提供本地校验功能，请使用离线施工库中的同名版本。')
  return null
 }
 const sha=await checksum(text)
 if(r)return r.sha===sha?r:null
 return indexFor(fleet).get(sha)??null
}
export async function versioned(fleet,text,filename,expected=null){
 const r=await matchedPlan(fleet,text,expected)
 if(expected&&r!==expected)throw Error('当前副本与已校验的施工版本不一致')
 const content=publishPlan(text,r)
 if(r?.fix?.mode==='full'&&await checksum(content)!==r.fix.sha)throw Error('整份调序校验失败')
 return {r,content,filename:r?filename.replace(/\.json$/i,extraName(r)):filename,type:typeof content==='string'?'application/json':'application/zip'}
}
export async function versionPack(fleet,result){
 if(!fleet)return result
 const files=unzipSync(result.bytes),lines=[]
 for(const [name,b] of Object.entries(files)){
  if(!/-(?:Thatch|Wood|Adobe|Stone|Metal|TEK)\.json$/i.test(name))continue
  const d=await versioned(fleet,strFromU8(b),name)
  if(!d.r)continue
  if(d.filename!==name){
   delete files[name]
   files[d.filename]=typeof d.content==='string'?strToU8(d.content):d.content
   files['说明.txt']=strToU8(strFromU8(files['说明.txt']).replace(name,d.filename))
  }
  lines.push(d.filename+'　'+describePlan(d.r))
 }
 if(!lines.length)return result
 files['施工版本.txt']=strToU8('\uFEFF'+lines.join('\r\n'))
 return {...result,bytes:zipSync(files,{level:4}),versions:lines.length}
}
