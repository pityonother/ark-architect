import {zipSync,strToU8,unzipSync,strFromU8} from 'fflate'
import {parseTemplate,stringifyTemplate,subsetTemplate} from '../exchange/exchange.js'
import {degrees,projected,restoreSite} from './field.js'

export const copy=t=>parseTemplate(stringifyTemplate(t))
export const emptyLayers=()=>[]
export function validLayers(layers,length){
 const used=new Set(),out=[]
 for(const r of Array.isArray(layers)?layers:[]){
  if(!Array.isArray(r?.ids))continue
  const ids=[]
  for(const i of r.ids)if(Number.isInteger(i)&&i>=0&&i<length&&!used.has(i)){ids.push(i);used.add(i)}
  if(ids.length)out.push({name:String(r.name||'分组').slice(0,64),role:['sunk','base','shell','part'].includes(r.role)?r.role:'part',ids})
 }
 return out
}
export function reindex(layers,keep){
 const mp=new Map(keep.map((v,i)=>[v,i]))
 return validLayers(layers.map(v=>({...v,ids:v.ids.map(i=>mp.get(i))})),keep.length)
}
export function layerIndices(layers,role){return layers.filter(q=>q.role===role).flatMap(q=>q.ids)}
export const intRange=(n,start=0)=>Array.from({length:n},(_,i)=>i+start)
export function center(entries,indices){
 if(!indices.length)throw Error('空分组无法定位')
 const m={x:0,y:0,z:0}
 for(const i of indices)for(const v of ['x','y','z'])m[v]+=entries[i].loc[v]/indices.length
 return m
}
// A rigid change in UE yaw and translation around any picked origin. No
// scaling, independent Z leveling, colors, metadata or skin substitution.
export function align(entries,ids,pivot,target,yaw){
 if(![pivot.x,pivot.y,pivot.z,target.x,target.y,target.z,yaw].every(x=>Number.isFinite(x)&&Math.abs(x)<=5000000))throw Error('对位参数无效')
 const co=Math.cos(yaw*degrees),si=Math.sin(yaw*degrees)
 for(const i of ids){
  const e=entries[i],{x,y,z}=e.loc
  e.loc.x=target.x+(x-pivot.x)*co-(y-pivot.y)*si
  e.loc.y=target.y+(x-pivot.x)*si+(y-pivot.y)*co
  e.loc.z=target.z+z-pivot.z
  if(yaw)e.rot.yaw=((e.rot.yaw+yaw)%360+540)%360-180
 }
}
export function append(t,part){
 const other=copy(part),n=t.entries.length
 t.entries.push(...other.entries)
 t.snapOverrides=[...(t.snapOverrides||[]),...(other.snapOverrides||[]).map(i=>i+n)]
 return intRange(other.entries.length,n)
}
// #452 contains independent templates. The gap was located using the true
// triangle and wall collision hulls. The author specifies a lowered floor,
// but the two independent origins do not encode an exact drop.
export function assembleGTP(shell,inset,depth=60){
 if(shell.entries.length!==1987||inset.entries.length!==12||
   !inset.entries.every(e=>e.structure.endsWith('.Floor_Tek_C'))||
   ![1882,1914,1927,1908].every(i=>Math.abs(shell.entries[i].loc.y-2313)<1))
   throw Error('仅适用于随附的 Wikily #452 原始模板')
 if(!(depth>0&&depth<=270))throw Error('下沉量需为 1 至 270 cm')
 const t=copy(shell)
 const ids=append(t,inset),pivot=center(t.entries,ids)
 const target={x:74.9,y:1863.35,z:t.entries[920].loc.z-depth}
 align(t.entries,ids,pivot,target,90)
 const layers=[{name:'主体外壳',role:'shell',ids:intRange(shell.entries.length)},{name:'下沉地板',role:'sunk',ids}]
 t.name='GTP HQ 3.0 · 下沉地板'
 return {t,layers,pivot,target,yaw:90,depth}
}
export function stageList(t,layers,locked=new Set(),plan=null){
 const keep=ids=>ids.filter(i=>!locked.has(i))
 let groups=[]
 if(plan){
  // Preserve order of completed batches. Emit pending entries as a distinct
  // review group; never record missing parts as built.
  const stride=Math.max(1,Math.ceil(plan.batches.length/5))
  for(let k=0;k<plan.batches.length;k+=stride){
   const end=Math.min(k+stride,plan.batches.length)
   groups.push({name:'推演批次 '+(k+1)+'–'+end,ids:plan.batches.slice(k,end).flat(),role:'part'})
  }
  if(plan.pending.length)groups.push({name:'待核构件',ids:plan.pending,role:'review'})
 }else groups=validLayers(layers,t.entries.length)
 const rest=new Set(intRange(t.entries.length))
 for(const g of groups)for(const i of g.ids)rest.delete(i)
 if(rest.size)groups.push({name:'其余构件',role:'part',ids:[...rest]})
 const out=[]
 for(const g of groups){
  const ids=keep(g.ids)
  for(let j=0;j<ids.length;j+=2000)out.push({role:g.role,name:g.name+(ids.length>2000?' · '+(1+j/2000):''),ids:ids.slice(j,j+2000)})
 }
 const all=out.flatMap(q=>q.ids)
 if(new Set(all).size!==all.length||all.length!==t.entries.length-locked.size)throw Error('分阶段编号不完整')
 return out
}
export function stageFiles(t,layers,locked,site,plan=null){
 const stages=stageList(t,layers,locked,plan)
 if(!stages.length)throw Error('没有可导出的未锁定构件')
 const header=subsetTemplate(t,[])
 const files={},manifest={version:2,project:t.name,site,assumeExisting:[...locked],stages:[],
  header:stringifyTemplate(header),entryCount:t.entries.length,
  snapOrder:(t.snapOverrides||[]).filter(i=>!locked.has(i)),
  layers:validLayers(layers,t.entries.length).map(g=>({...g,ids:g.ids.filter(i=>!locked.has(i))})).filter(g=>g.ids.length)}
 const previous=[]
 function marker(i){
  const e=t.entries[i],{x,y,z}=e.loc
  const a={sourceIndex:i,structure:e.structure,loc:e.loc,rot:e.rot}
  if(site){
   const [X,Y]=projected(site).xy(x,y)
   a.world={x:X,y:Y,z:z+site.z,yaw:((site.yaw+e.rot.yaw)%360+360)%360}
  }
  return a
 }
 function connection(ids){
  if(!previous.length)return null
  const done=new Set(previous)
  const found=plan&&ids.find(i=>done.has(plan.rows[i]?.parent))
  let i=ids[0],j=previous[0],method='reference'
  const marked=new Set(manifest.snapOrder)
  const anchor=ids.filter(k=>marked.has(k)),prior=previous.filter(k=>marked.has(k))
  if(found!=null){i=found;j=plan.rows[i].parent;method='dependency'}
  else if(anchor.length===1&&prior.length===1){i=anchor[0];j=prior[0];method='anchor'}
  else{
   let min=Infinity
   for(const k of ids.slice(0,60)){
    const v=t.entries[k].loc
    for(const m of previous){
     const u=t.entries[m].loc,dist=(u.x-v.x)**2+(u.y-v.y)**2+(u.z-v.z)**2
     if(dist<min){min=dist;i=k;j=m}
    }
   }
  }
  const a=marker(j),b=marker(i)
  return {method,previous:a,current:b,delta:{x:b.loc.x-a.loc.x,y:b.loc.y-a.loc.y,z:b.loc.z-a.loc.z,yaw:((b.rot.yaw-a.rot.yaw)%360+540)%360-180}}
 }
 const guide=['方舟建筑工坊 · 分阶段对位表','坐标均以厘米表示。各 JSON 保持同一模板局部坐标系，世界落点和朝向只保存在本说明与 alignment.json。','只向模板锤导入编号开头的 JSON。游戏若重设预览原点，先核对参照件的位置、朝向与地面高度，再施工。','锁定件视为已有，待核构件请单独检查。分组顺序仅供规划，服务器仍会自行判定。','']
 if(site)guide.push('场地 '+site.area+'　模板原点 XYZ '+[site.x,site.y,site.z].map(v=>v.toFixed(2)).join(' / ')+'　偏航 '+site.yaw+'°','')
 for(const [j,g] of stages.entries()){
  const n=String(j+1).padStart(2,'0'),part=subsetTemplate(t,g.ids)
  part.name=(n+' '+g.name+' · '+(t.name||'建筑')).slice(0,64)
  const filename=n+'-'+g.role+'.json'
  files[filename]=stringifyTemplate(part)
  const anchors=[...new Set([g.ids[0],g.ids.at(-1)])].map(marker)
  const link=connection(g.ids)
  manifest.stages.push({...g,filename,anchors,link,center:center(t.entries,g.ids)})
  previous.push(...g.ids)
  guide.push(n+'　'+g.name+' · '+g.ids.length+' 件')
  for(const a of anchors)guide.push('　#'+a.sourceIndex+'　'+a.structure.split('.').pop()+'　XYZ '+[a.loc.x,a.loc.y,a.loc.z].map(v=>v.toFixed(2)).join(' / ')+'　偏航 '+a.rot.yaw.toFixed(2)+'°')
  if(link)guide.push('　'+(link.method==='dependency'?'推演前件':link.method==='anchor'?'模板指定吸附参照':'对位参照，未判定吸附')+' #'+link.previous.sourceIndex+' → #'+link.current.sourceIndex+'　局部 ΔXYZ '+[link.delta.x,link.delta.y,link.delta.z].map(v=>v.toFixed(2)).join(' / ')+'　Δ偏航 '+link.delta.yaw.toFixed(2)+'°')
  guide.push('')
 }
 guide.push('编辑器可直接导入本 ZIP 恢复未锁定构件及场地。请保留完整文件与编号。对位表中 world 为预估世界坐标，loc 是模板内坐标。')
 if(layers.some(g=>g.role==='sunk'))guide.push('工程保留下沉地板分组，按批次拆分时可分布在多个文件中。保留高度差，勿使用整层找平。GTP 作者说明中的缺角、温室和内墙等可能需要手工处理。')
 files['alignment.json']=JSON.stringify(manifest,null,2)
 files['读取说明.txt']='\uFEFF'+guide.join('\r\n')
 return files
}
export function stageZip(...args){
 const files=stageFiles(...args)
 return zipSync(Object.fromEntries(Object.entries(files).map(([k,v])=>[k,strToU8(v)])),{level:6})
}


// Reassemble only archives emitted by stageZip. No file is written to disk.
// Locked construction is deliberately absent from exported stages.
export function readStages(bytes){
 if(!(bytes instanceof Uint8Array)||bytes.length>48*1024*1024)throw Error('请选择小于 48 MB 的分阶段 ZIP')
 let budget=64*1024*1024
 const names=new Set()
 const zip=unzipSync(bytes,{filter:f=>{
  if(!/^(?:alignment|[0-9]{2,6}-(?:part|base|sunk|shell|review))\.json$/.test(f.name))return false
  if(!Number.isSafeInteger(f.originalSize)||f.originalSize<1||(budget-=f.originalSize)<0||names.has(f.name)||names.size>5000)throw Error('分阶段压缩文件超限或重名')
  names.add(f.name)
  return true
 }})
 if(!zip['alignment.json'])throw Error('压缩包缺少工坊分段对位表 alignment.json')
 const m=JSON.parse(strFromU8(zip['alignment.json']))
 const valid=i=>Number.isSafeInteger(i)&&i>=0&&i<m.entryCount
 if(m.version!==2||!Number.isSafeInteger(m.entryCount)||m.entryCount<1||m.entryCount>100000||
  !Array.isArray(m.assumeExisting)||!m.assumeExisting.every(valid)||!Array.isArray(m.stages)||
  !m.stages.length||m.stages.length+1!==names.size||!Array.isArray(m.snapOrder))throw Error('对位表版本或阶段数量不匹配')
 const existing=new Set(m.assumeExisting),found=new Map(),refs=[],seen=new Set()
 if(existing.size!==m.assumeExisting.length)throw Error('底图编号有重复')
 for(const v of m.stages){
  if(!names.has(v?.filename)||v.filename==='alignment.json'||seen.has(v.filename)||!Array.isArray(v.ids)||
     v.ids.length<1||v.ids.length>2000)throw Error('阶段文件缺失或重复')
  seen.add(v.filename)
  const p=parseTemplate(strFromU8(zip[v.filename]))
  if(p.entries.length!==v.ids.length)throw Error(v.filename+' 构件数已变化，无法对位')
  for(let j=0;j<p.entries.length;j++){
   const i=v.ids[j]
   if(!valid(i)||found.has(i)||existing.has(i))throw Error(v.filename+' 索引越界、重叠或与底图冲突')
   found.set(i,p.entries[j])
  }
  for(const i of p.snapOverrides||[])refs.push(v.ids[i])
 }
 const order=[...found.keys()].sort((a,b)=>a-b)
 if(found.size+existing.size!==m.entryCount||!m.snapOrder.every(i=>found.has(i))||
   JSON.stringify([...m.snapOrder].sort((a,b)=>a-b))!==JSON.stringify(refs.sort((a,b)=>a-b)))throw Error('原件或对位索引不完整')
 const t=parseTemplate(m.header)
 if(t.entries.length||t.name!==m.project)throw Error('工程名称或元数据不匹配')
 const lookup=new Map(order.map((i,k)=>[i,k]))
 t.entries=order.map(i=>found.get(i))
 if(t.snapOverrides||m.snapOrder.length)t.snapOverrides=m.snapOrder.map(i=>lookup.get(i))
 const site=restoreSite(m.site)
 if(m.site&&!site)throw Error('无法识别场地')
 const layers=reindex(validLayers(m.layers,m.entryCount),order)
 return {t:copy(t),survey:{site,layers},omitted:existing.size}
}

// Plain hammer records lack survey metadata. Recognize the supplied paired
// export only with matching positions, orientation and shell landmarks.
export function gtpLayersFromText(t,shell,inset){
 if(!shell||!inset||t.entries.length<1999)return null
 const matches=(e,a)=>e?.structure===a?.structure&&['x','y','z'].every(k=>Math.abs(e.loc[k]-a.loc[k])<.01)&&
  ['pitch','yaw','roll'].every(k=>Math.abs((e.rot[k]-a.rot[k])%360)<.01)
 if(![920,1021,1143,1399,1882,1914,1927,1908].every(i=>matches(t.entries[i],shell.entries[i])))return null
 const depth=t.entries[920].loc.z-t.entries[1987].loc.z
 if(!(depth>0&&depth<=270))return null
 const pair=assembleGTP(shell,inset,depth)
 if(!pair.layers[1].ids.every(i=>matches(t.entries[i],pair.t.entries[i])))return null
 const rest=intRange(t.entries.length-1999,1999)
 if(rest.length){
  if(rest.every(i=>/\.Pillar_(Half_)?Tek_C$/.test(t.entries[i].structure)))pair.layers.unshift({name:'地形底座 · 柱脚',role:'base',ids:rest})
  else pair.layers.push({name:'其他构件',role:'part',ids:rest})
 }
 return pair.layers
}
