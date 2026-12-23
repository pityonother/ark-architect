// These operations only affect download copies. Editor selection indices are
// always the original IDs, including when a material has a verified correction.
import {subsetTemplate,stringifyTemplate} from '../exchange/exchange.js'
import {isProtected} from '../exchange/base.js'
import {stageFiles,readStages} from '../terrain/assembly.js'
import {zipSync,strToU8} from 'fflate'
const range=n=>Array.from({length:n},(_,i)=>i)
const valid=(i,n)=>Number.isInteger(i)&&i>=0&&i<n
export function compactOrder(ids){
 const list=[]
 for(let k=0;k<ids.length;){
  if(ids[k]===k){k++;continue}
  let j=k+1
  while(j<ids.length&&ids[j]===ids[j-1]+1)j++
  list.push([k,ids[k],j-k]);k=j
 }
 return list
}
export function expandOrder(n,list){
 const ids=range(n),slots=new Set()
 for(const [at,start,len] of list){
  if(!valid(at,n)||!valid(start,n)||!valid(len-1,n)||at+len>n||start+len>n)throw Error('施工顺序范围无效')
  for(let i=0;i<len;i++){
   if(slots.has(i+at))throw Error('施工顺序有重复区间')
   slots.add(i+at);ids[at+i]=start+i
  }
 }
 if(new Set(ids).size!==n)throw Error('施工顺序没有完整覆盖原编号')
 return ids
}
export function orderedCopy(t,ids){
 const n=t.entries.length
 if(ids.length!==n||new Set(ids).size!==n)throw Error('施工顺序丢件或重复')
 for(const [k,i] of ids.entries()){
  if(!valid(i,n)||i!==k&&isProtected(t.entries[i].structure))throw Error('构件编号或温室位置发生变化')
 }
 return subsetTemplate(t,ids)
}
export function phaseArchive(t,delay,anchors=[],pending=[],frontEdits=null){
 const n=t.entries.length,held=new Set(delay)
 if(!delay.length||n<=delay.length||delay.length>2000||n-delay.length>2000||held.size!==delay.length||
   delay.some(i=>!valid(i,n)||isProtected(t.entries[i].structure)))throw Error('分段构件编号或温室保护校验失败')
 const order=frontEdits?expandOrder(n,frontEdits):range(n)
 if(frontEdits)orderedCopy(t,order)
 const keep=order.filter(i=>!held.has(i))
 const layers=[{name:'先建主体',ids:keep,role:'base'},{name:'后装构件',ids:delay,role:'part'}]
 const files=stageFiles(t,layers,new Set(),null)
 const lines=['方舟建筑工坊 · 换材施工顺序','第一步导入 01-base.json。主体建成后再对准同一落点和朝向导入 02-part.json。','两个 JSON 没有重复构件。保留同一局部坐标系，游戏若重新定中心，需要按下表对位。请勿在同一地点再导入完整方案。','也可以按表逐件补装。表中编号从 0 起。此 ZIP 可直接拖入工坊重组。','仅做了离线推演，权限、地形、现场障碍及服务器实际放置需另行核对。']
 if(pending.length){
  const front=pending.filter(i=>!held.has(i)),back=pending.filter(i=>held.has(i))
  lines.push('未假设底柱接地时，原有未排入的构件随文件保留。施工推演未将其当作已建支撑。')
  if(front.length)lines.push('第一段内原有未排入构件 · 原编号 '+front.map(i=>'#'+i).join('、'))
  if(back.length)lines.push('第二段有 '+back.length+' 件仅在底柱接地情景下排入。其对位关系以底柱实际落地和前件已建为前提。原编号 '+back.map(i=>'#'+i).join('、'))
 }
 const table=[['原编号','第 2 段编号','后装构件','原吸附目标','目标阶段','段内目标编号','目标构件','吸附点','FROM','TO','X cm','Y cm','Z cm','Pitch','Yaw','Roll']]
 for(const a of anchors){
  const i=a.i,j=a.j,e=t.entries[i]
  const late=!!a.later,target=(late?delay:keep).indexOf(j)
  if(!held.has(i)||target<0||i===j||!e)throw Error('对位参照不在对应阶段')
  lines.push('原 #'+i+' '+a.label+' → '+(late?'后装组':'主体')+' #'+target+' '+a.parent+'（原 #'+j+'） · '+a.name)
  table.push([i,delay.indexOf(i),a.label,j,late?2:1,target,a.parent,a.name,a.from,a.to,e.loc.x,e.loc.y,e.loc.z,e.rot.pitch,e.rot.yaw,e.rot.roll])
 }
 files['先读我.txt']='\uFEFF'+lines.join('\r\n')
 files['对位补件.csv']='\uFEFF'+table.map(line=>line.map(v=>typeof v==='number'?v:'"'+String(v??'').replace(/^\s*[=+@-]/,"'$&").replaceAll('"','""')+'"').join(',')).join('\r\n')
 const bytes=zipSync(Object.fromEntries(Object.entries(files).map(([k,v])=>[k,strToU8(v)])),{level:6})
 if(stringifyTemplate(readStages(bytes).t)!==stringifyTemplate(t))throw Error('分段回读和完整模板不一致')
 return bytes
}
