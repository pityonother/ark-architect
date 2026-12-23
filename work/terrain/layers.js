import {align,center,stageZip,stageList,validLayers,intRange,copy} from './assembly.js'
import {checkCollisions} from '../collision/collision.js'
const lab=(key,title,value,step=1)=>'<label>'+title+'<input id="'+key+'" type="number" step="'+step+'" value="'+value+'"></label>'
function pick(u,key){
 const n=u.$(key).valueAsNumber
 if(!Number.isFinite(n)||Math.abs(n)>5e6)throw Error('请填写有效坐标')
 return n
}
export function alignmentDialog(d,g){
 const u=d.ui(),{entries,on,$,modal,row,btn,note,kv}=u,ids=g.ids
 if(ids.some(i=>u.locked.has(i)))return u.toast('该组包含锁定的构件，请先解锁')
 const c=center(entries,ids)
 const field=(axis)=>lab('g'+axis,axis.toUpperCase(),+c[axis].toFixed(6),10)
 modal('分组对位 · '+g.name,
  note('默认以本组构件原点的平均位置为基准。也可以选一个原件编号作为基准，指定另一组的目标件编号或填写目标 XYZ。组内相对高度不变。')+
  row(lab('fromId','本组编号',ids[0])+lab('toId','目标编号',0))+
  row(btn('selectPivot','选择本组基准')+btn('readTarget','读取目标坐标')+btn('resetPivot','恢复中心'))+
  '<div id="pivotLabel"></div><div class="geoFields">'+['x','y','z'].map(field).join('')+lab('gYaw','增量偏航 °',0,15)+'</div>'+
  (g.role==='sunk'?note('这是下沉地板组。GTP 原始主体地基 Z 为 100 cm，可在下方按下沉量调整整组高度。')+row(lab('dropDeep','下沉 cm',+(100-c.z).toFixed(3))+btn('setDepth','换算 Z')):'')+
  '<div class="note" id="alignCheck">先检查对位后的静态相交情况。</div>'+row(btn('checkAlign','预览变化')+btn('confirmAlign','应用对位','primary')))
 let pivot=c
 const write=p=>{for(const k of ['x','y','z'])$('g'+k).value=+p[k].toFixed(6)}
 const label=()=>{$('pivotLabel').innerHTML=kv('基准 XYZ',[pivot.x,pivot.y,pivot.z].map(v=>v.toFixed(2)).join(' / '))}
 label()
 on('selectPivot',()=>{
  const i=$('fromId').valueAsNumber
  if(!ids.includes(i))return alert('该编号不属于本组')
  pivot=entries[i].loc;write(pivot);label()
 })
 on('readTarget',()=>{
  const i=$('toId').valueAsNumber
  if(!entries[i]||ids.includes(i))return alert('需要另一组的目标编号')
  write(entries[i].loc)
 })
 on('resetPivot',()=>{pivot=c;write(c);label()})
 if($('setDepth'))on('setDepth',()=>{
  const v=$('dropDeep').valueAsNumber
  if(!(v>=1&&v<=270))return alert('下沉深度可填 1 至 270 cm')
  $('gz').value=100-v
 })
 const calculate=commit=>{
  try{
   const target={x:pick(u,'gx'),y:pick(u,'gy'),z:pick(u,'gz')},yaw=pick(u,'gYaw')
   const t=copy(u.t)
   align(t.entries,ids,pivot,target,yaw)
   const moved=new Set(ids)
   const issues=checkCollisions(u.catalog,t.entries)
   const pairs=issues.issues.filter(p=>moved.has(p.i)!==moved.has(p.j))
   if(g.role==='sunk'&&center(t.entries,ids).z>=100)throw Error('请保留下沉高度。该组地基的 Z 应低于 100 cm。')
   if(commit){
    u.close();u.edit(()=>u.replace(t));u.fit('iso');u.toast('分组已对位 · '+pairs.length+' 对交叠提示')
   }else{
    $('alignCheck').innerHTML=kv('移动构件',ids.length+' 件')+kv('与其他组相交',pairs.length+' 对')+
     kv('组间位移',[target.x-pivot.x,target.y-pivot.y,target.z-pivot.z].map(v=>v.toFixed(2)).join(' / '))+
     (pairs.length?note(pairs.slice(0,10).map(p=>'#'+p.i+' × #'+p.j).join('，')):'')+
     (issues.truncated?note('碰撞计算达到上限。'):'')
   }
  }catch(e){$('alignCheck').textContent=e.message}
 }
 on('checkAlign',()=>calculate(false));on('confirmAlign',()=>calculate(true))
}
export function layerControls(d,bind=false){
 const u=d.ui(),{$,block,kv,btn,row,note,esc,on,entries,download,toast}=u
 const chunks=stageList(u.t,d.layers,new Set())
 const known=new Set(d.layers.flatMap(l=>l.ids)),other=intRange(entries.length).filter(i=>!known.has(i))
 const layers=[...d.layers,...(other.length?[{name:'其余构件',role:'part',ids:other}]:[])]
 if(!bind){
  return block('多模板对位',row(btn('gtp','GTP 双模板')+btn('appendFile','叠加模板'))+
   row(btn('createLayer','将所选分组')+btn('seeAll','显示全部'))+
   note('先在视口选件，再进入「分段」建立施工组。导入其他模板会自动分组。锁定件按已建底图处理。'))+
   block('分段预览 · '+layers.length,layers.map((g,i)=>'<div class="landGroup"><div class="row"><em>'+String(i+1).padStart(2,'0')+'</em><b>'+esc(g.name)+'</b><span class="spacer"></span><samp>'+g.ids.length+' 件</samp></div>'+
    '<div class="row">'+btn('solo'+i,'单看',d.step===-i-1?'on':'')+btn('through'+i,'建至此',d.step===i+1?'on':'')+btn('align'+i,'对位')+
    (i<d.layers.length&&i>0?btn('up'+i,'↑'):'')+'</div>'+
    '<div class="row">'+btn('choose'+i,'选中整组')+btn('exportLayer'+i,'导出此组')+'</div></div>').join(''))+
   block('阶段文件',kv('按组拆分',stageList(u.t,d.layers,u.locked).length+' 份 JSON')+
    btn('downloadGroups','按分组导出 ZIP','whole primary')+
    btn('downloadBatches','按推演批次导出 ZIP','whole')+
    note('每份不超过 2,000 件。保留统一的局部坐标与索引映射表。按批次拆分会另存待核件；按组拆分只按你指定的顺序。游戏内仍需核对原点与高度。'))
 }
 on('appendFile',()=>u.importDialog(true))
 on('gtp',()=>d.gtp())
 on('seeAll',()=>d.changePage('stage'))
 $('createLayer').disabled=!u.selected.size
 on('createLayer',()=>{
  const ids=[...u.selected]
  if(!ids.length)return toast('请先在视口选择构件')
  if(d.layers.some(g=>g.role==='sunk'&&g.ids.some(i=>ids.includes(i))))return toast('下沉保护组请直接使用对位')
  u.modal('新建施工组','<label>名称<input id="groupName" maxlength="40" value="施工组 '+(d.layers.length+1)+'"></label>'+note('已选 '+ids.length+' 件将独立成组，原位保留。')+btn('saveGroup','创建分组','primary whole'))
  on('saveGroup',()=>{
   const name=$('groupName').value.trim()||'施工组'
   u.close();u.edit(()=>{
    const used=new Set(ids)
    d.layers=validLayers([...d.layers.map(g=>({...g,ids:g.ids.filter(i=>!used.has(i))})),{name,role:'part',ids}],entries.length)
   })
  })
 })
 function isolate(ids,step){
  d.step=step;d.isolate=new Set(ids)
  u.rebuild();u.fit('iso');d.render()
 }
 layers.forEach((g,i)=>{
  on('solo'+i,()=>isolate(g.ids,-i-1))
  on('through'+i,()=>isolate(layers.slice(0,i+1).flatMap(v=>v.ids),i+1))
  on('choose'+i,()=>u.choose(g.ids,true))
  on('align'+i,()=>alignmentDialog(d,g))
  on('exportLayer'+i,()=>u.downloadLayer(g))
  if($('up'+i))on('up'+i,()=>u.edit(()=>{const tmp=d.layers[i];d.layers[i]=d.layers[i-1];d.layers[i-1]=tmp}))
 })
 const pack=plan=>{
  try{download(stageZip(u.t,d.layers,u.locked,d.site,plan),plan?'-施工批次.zip':'-分组对位.zip','application/zip')}
  catch(e){toast(e.message)}
 }
 on('downloadGroups',()=>pack(null))
 on('downloadBatches',async()=>{
  if(!entries.length||entries.length>4000)return toast('按批次推演支持 1 至 4,000 件')
  $('downloadBatches').disabled=true
  $('downloadBatches').textContent='正在检查支撑与施工…'
  const version=d.serial
  if(!u.analysis)await u.audit()
  if(d.serial!==version)return
  const a=d.ui().analysis
  if(a)pack(a.plan)
  else toast('施工推演尚未完成')
 })
}
