import {sensitivity} from './section.js'
import {refine} from './refine.js'
import {dangerLabels} from './field.js'

const fmt=(n,d=1)=>Number.isFinite(n)?n.toFixed(d):'—'
const box=(id,title,v,step)=>'<label>'+title+'<input type="number" id="'+id+'" step="'+step+'" value="'+v+'"></label>'
const field=(el,lo,hi)=>{
 const v=el.valueAsNumber
 if(!Number.isFinite(v)||v<lo||v>hi)throw Error('数值范围 '+lo+' 至 '+hi)
 return v
}
function cells(r){
 const vals=k=>[...new Set(r.samples.map(q=>q[k]))]
 const ys=vals('dy'),xs=vals('dx'),n=r.count/xs.length/ys.length
 const name=v=>v>0?'+'+v:String(v)
 return '<div id="stabilityGrid" style="grid-template-columns:68px repeat('+xs.length+',1fr)"><span>Y ＼ X</span>'+
  xs.map(x=>'<span>'+name(x)+'</span>').join('')+
  ys.map(y=>'<span>'+name(y)+'</span>'+xs.map(x=>{
   const stack=r.samples.filter(q=>q.dx===x&&q.dy===y)
   const ok=stack.reduce((a,q)=>a+q.here,0)
   return '<b class="'+(stack.some(v=>v.missing)?'gap':ok===n?'full':ok?'part':'zero')+'">'+ok+' / '+n+'</b>'
  }).join('')).join('')+'</div>'
}
export function stabilityDialog(d){
 const u=d.ui(),{modal,btn,row,note,kv,on,$,close,toast}=u
 if(!d.result?.profile.anchors.length)return toast('需要可测的地基或柱脚')
 const start=d.result,site=d.site,serial=d.serial
 const form='<div class="geoFields">'+box('errorXY','X / Y 各偏移 ±cm',50,10)+box('errorYaw','偏航 ±°',1,.5)+
   box('errorZ','整体 Z ±cm',10,5)+box('fineDistance','微调搜索半径 m',8,1)+'</div>'
 modal('落点容差 · 保持整栋相对高度','<div id="stabilityUI">'+form+
  row(btn('measureRange','复测当前点')+btn('fineSearch','保持朝向找附近落点','primary'))+
  '<div id="stabilityReport"></div><div id="fineOutput"></div>'+
  note('分别取负偏差、原值、正偏差，组合后逐件检查。表头为世界坐标偏移量，格中是通过高度检查的个数。这是离散试算，无法保证连续范围或服务器放置成功。微调搜索会避开已识别的区域限制与行走面积水。')+'</div>')
 const report=$('stabilityReport'),out=$('fineOutput')
 let ticket=0
 function opts(){
  return {xy:field($('errorXY'),0,1000),angle:field($('errorYaw'),0,45),z:field($('errorZ'),0,500),radius:100*field($('fineDistance'),.1,50)}
 }
 function show(r,label,flags){
  report.innerHTML='<div class="geoStats"><span><b>'+r.pass+' / '+r.count+'</b>'+label+' · 高度通过</span><span><b>'+r.marginPass+' / '+r.count+'</b>含 '+site.margin+' cm 余量</span></div>'+
   cells(r)+kv('有完整地形的姿态',r.covered+' / '+r.n)+
   kv('共同 Z 区间',r.common?fmt(r.lo,2)+' ～ '+fmt(r.hi,2):r.covered!==r.n?'地表不完整':'无交集')+
   (r.risk.length?kv('原高度下常见风险',r.risk.slice(0,3).map(([i,n])=>'#'+i+' ×'+n).join('，')):'')+
   (r.zone||r.below?'<div class="amber">含区域外框或行走面遇水，需单独核对。</div>':'')+
   (flags?.length?'<small>'+flags.map(k=>dangerLabels[k]||k).join('、')+'</small>':'')
 }
 const reset=()=>{
  ticket++;report.innerHTML='';out.innerHTML='';$('fineSearch').disabled=false
 }
 for(const k of ['errorXY','errorYaw','errorZ','fineDistance'])$(k).oninput=reset
 const measure=()=>{
  reset()
  try{
   const r=sensitivity(start.profile,d.earth,site,{...opts(),scene:true})
   show(r,'当前点',start.warnings)
   if(r.common){
    out.innerHTML=row(btn('useBalanced','取共同中值 Z '+fmt(r.goal,2)))
    on('useBalanced',()=>{close();d.apply({z:r.goal})})
   }
  }catch(e){out.textContent=e.message}
 }
 on('measureRange',measure)
 on('fineSearch',async()=>{
  const key=++ticket,stale=()=>ticket!==key||serial!==d.serial||!$('dialog').open||!out.isConnected
  $('fineSearch').disabled=true
  report.innerHTML=''
  out.textContent='正在微调…'
  try{
   const o=opts()
   const res=await refine(start.profile,d.earth,site,{...o,stale,progress:n=>{out.textContent='正在检查周边 '+n+' 个位置…'}})
   if(!res||stale())return
   const b=res.best
   if(!b){out.textContent='已检查 '+res.tested+' 个位置，未找到同时满足条件的落点。可扩大范围或查看底座方案。';return}
   const v=b.result.site
   show(b.range,'建议点',b.result.warnings)
   out.innerHTML='<div class="note">'+kv('水平位移',fmt(b.distance/100,2)+' m')+kv('X / Y 偏移 cm',fmt(v.x-site.x,2)+' / '+fmt(v.y-site.y,2))+
    kv('世界 Z / 偏航',fmt(v.z,2)+' / '+fmt(v.yaw)+'°')+
    kv('试算位置数',res.tested)+'<small>只调整落点，建筑构件及下沉组保持原样。</small></div>'+
    row(btn('acceptFine','采用建议点','primary whole'))
   on('acceptFine',()=>{close();d.apply(v);toast('已应用微调结果 · 保留原模板坐标')})
  }catch(e){if(!stale())out.textContent=e.message}
  finally{if(!stale())$('fineSearch').disabled=false}
 })
 measure()
}

