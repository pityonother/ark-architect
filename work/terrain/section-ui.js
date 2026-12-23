import {clamp} from './field.js'
import {sectionAt,sensitivity} from './section.js'
import {inspect,reasons} from './probe.js'

const fmt=(v,n=1)=>Number.isFinite(v)?v.toFixed(n):'—'
const unstable=q=>['void','rim','high','gap','deck'].includes(q.state)||(q.row.required&&!q.native)
const title=q=>q.row.protected?'下沉地板':q.deck?'低层楼板':q.isPost?q.row.required?'承重柱脚':'立柱':'地基'
const colour=q=>unstable(q)?'#ff775f':q.row.protected?'#c7a4ff':q.isPost?'#ebb55e':q.deck?'#8caabe':q.state==='margin'?'#f2c569':'#61e8cc'
const rect=(x,y,w,h,attrs)=>'<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" '+attrs+'/>'
function line(x,y,u,v,s){return '<path d="M'+x+' '+y+' L'+u+' '+v+'" fill="none" '+s+'/>'}
const txt=(x,y,s,col='#9eb6c4',side='middle',sty='')=>'<text x="'+x+'" y="'+y+'" text-anchor="'+side+'" fill="'+col+'" '+sty+'>'+s+'</text>'
function chart(section,site){
 const {a,b,points,pieces,selected:q,at,axis,fixed}=section
 const {row}=q
 const x0=79,x1=919,y0=33,y1=300
 const hs=points.map(v=>v[1]).filter(Number.isFinite)
 const mark=row.z+site.z
 const min=Math.min(...hs,...pieces.map(o=>o.lo),mark-(q.deck?10:row.down))
 const max=Math.max(...hs,...pieces.map(o=>o.hi),mark+(q.deck?10:row.up))
 const tick=[25,50,100,200,500,1000,2000,5000,10000,50000,100000].find(k=>(max-min)/k<=5)||1e6
 const low=Math.floor(min/tick-.12)*tick,hi=Math.ceil(max/tick+.12)*tick
 const x=v=>x0+(x1-x0)*(v-a)/(b-a),y=v=>y0+(y1-y0)*(hi-v)/(hi-low),red='#ff836e'
 const lines=[]
 lines.push('<svg viewBox="0 0 945 345" id="sectionPlot" aria-label="底部纵剖面" role="img"><defs><clipPath id="clipCut">'+rect(x0,y0,x1-x0,y1-y0,'')+'</clipPath></defs>')
 lines.push(txt(x0,20,'世界 Z  ·  cm','#a3bccc','start'),txt(x1,20,'局部 '+(axis?'X':'Y')+' = '+fmt(fixed)+' cm','#a3bccc','end'))
 for(let z=low;z<=hi+.001;z+=tick){
  lines.push(txt(x0-11,y(z)+4,fmt(z,0),'#95adb9','end'),line(x0,y(z),x1,y(z),'stroke="#2a414f"'))
 }
 const dx=[100,200,500,1000,2000,5000,10000,50000,100000,500000].find(v=>(b-a)/v<=9)||1e6
 for(let xk=Math.ceil(a/dx)*dx;xk<b;xk+=dx)lines.push(txt(x(xk),321,fmt(xk/100,0)),line(x(xk),y0,x(xk),y1,'stroke="#203645"'))
 lines.push(txt((x0+x1)*.5,340,'局部 '+(axis?'Y':'X')+'  ·  m'))
 lines.push('<g clip-path="url(#clipCut)">')
 let top='',earth='',water=''
 for(let j=1;j<points.length;j++){
  const [u,h,w]=points[j-1],[v,g,d]=points[j]
  if(!Number.isFinite(g+h))continue
  const path='M'+x(u)+' '+y(h)+'L'+x(v)+' '+y(g)
  top+=path;earth+=path+'V'+y1+'H'+x(u)+'Z'
  if(Number.isFinite(w)&&w===d&&w>Math.min(h,g))water+='M'+x(u)+' '+y(w)+'H'+x(v)+'V'+y(Math.min(d,g))+'L'+x(u)+' '+y(Math.min(w,h))+'Z'
 }
 lines.push('<path d="'+earth+'" fill="#426356" opacity=".86"/><path d="'+water+'" fill="#3d95cc" opacity=".72"/>')
 for(const cut of pieces){
  const s=cut.q,key=s.row.i,fill=colour(s),sel=key===row.i
  lines.push('<g data-through="'+key+'"><title>#'+key+' '+title(s)+' · '+reasons[s.state]+'</title>'+
   rect(x(cut.l),y(cut.hi),Math.max(.7,x(cut.r)-x(cut.l)),Math.max(1.3,y(cut.lo)-y(cut.hi)),
    'fill="'+fill+'" fill-opacity="'+(sel?.54:.21)+'" stroke="'+fill+'" stroke-width="'+(sel?2:1)+'"')+'</g>')
 }
 lines.push('<path d="'+top+'" stroke="#c3d989" stroke-width="2.1" fill="none" pointer-events="none"/>')
 const focus=x(at),tagX=clamp(focus,x0+39,x1-39)
 lines.push(line(focus,y0,focus,y1,'stroke="#ecf5fb" stroke-dasharray="4 4" opacity=".7"'))
 if(!q.deck){
  const u=y(mark+q.maxHit),l=y(mark+q.minHit)
  lines.push(line(focus,u,focus,l,'stroke="#fdf4b4" stroke-width="3"'))
  for(const m of [u,l])lines.push(line(focus-8,m,focus+8,m,'stroke="#fdf4b4" stroke-width="2"'))
  if(Number.isFinite(q.h)&&!q.native)lines.push(line(focus,clamp(y(q.h),u,l),focus,y(q.h),'stroke="'+red+'" stroke-width="3.5"'))
 }
 if(Number.isFinite(q.h))lines.push('<circle cx="'+focus+'" cy="'+y(q.h)+'" r="4.5" fill="#132430" stroke="'+(unstable(q)?red:'#fff')+'" stroke-width="2"/>')
 lines.push(rect(tagX-32,y0+1,64,22,'fill="#102632" stroke="'+colour(q)+'" rx="5"'),txt(tagX,y0+17,'#'+row.i,colour(q)))
 return lines.join('')+'</g></svg>'
}
export function crossSection(d,which){
 const {on,modal,btn,row,$,close,choose,toast,kv}=d.ui(),start=d.result,p=start.profile,field=d.earth
 const picked=start.byIndex.has(which)?which:start.failures[0]?.row.i??p.footings[0]?.i??p.roots.find(r=>r.protected)?.i??start.hintLo
 let focus=start.byIndex.has(picked)?picked:start.tested[0]?.row.i
 if(focus==null)return toast('没有可分析的地基、低层楼板或柱脚')
 const jump=new Map()
 for(const [key,id] of [['首个风险',start.failures[0]?.row.i],['下沉区',p.roots.find(r=>r.protected)?.i],['承重柱脚',p.footings[0]?.i],['限制下界',start.hintLo],['限制上界',start.hintHi]]){
  if(start.byIndex.has(id)&&!jump.has(id))jump.set(id,key)
 }
 modal('底部剖面 · 高度试算','<div id="sectionUI"><div class="sectionTools">'+
  btn('alongX','沿 X','on')+btn('alongY','沿 Y')+btn('zoomCut','放大局部')+'<span class="spacer"></span>'+
  '<label>构件 # <input type="number" id="cutId" min="0" max="'+(p.rows.length-1)+'" value="'+focus+'"></label>'+btn('findCut','查看')+'</div>'+
  '<div class="sectionTools">'+[...jump].map(([id,k])=>btn('cue'+id,k+' #'+id)).join('')+'</div>'+
  '<div id="plotContainer"></div><div class="sectionKey"><i>地表</i><i>水面</i><i>地基</i><i>下沉区</i><i>中心检测范围</i><i>高度风险</i></div>'+
  '<div class="sliceRead" id="sectionData"></div>'+
  '<div class="sectionSlide"><span>整体 Z</span><input type="range" id="shiftZ" min="-300" max="300" step=".1" value="0"><input id="cutZ" type="number" step=".1"><span>cm</span></div>'+
  '<div id="sectionHint"></div><div class="sectionTools">'+btn('cutReset','原高度')+btn('cutCenter','取区间中值')+'<span class="spacer"></span>'+btn('cutVisit','定位构件')+btn('useCutZ','应用整体 Z','primary')+'</div>'+
  '<p>点图中构件可切换剖切位置。上下边缘取碰撞包围盒，水平跨度取轮廓交线，立柱采用外框。纵向按当前高度单独缩放，空白断面不补值。调整只移动整个落点，不改模板内的高度差。</p></div>')
 let current=start,axis=0,zoom=false
 function render(){
  const s=sectionAt(current,field,focus,axis,zoom),q=s.selected
  $('plotContainer').innerHTML=chart(s,current.site)
  $('cutId').value=focus
  $('cutZ').value=+current.site.z.toFixed(4)
  $('shiftZ').value=current.site.z-start.site.z
  const value=(label,v)=>'<div><small>'+label+'</small><b>'+v+'</b></div>'
  $('sectionData').innerHTML=value('#'+focus+'  '+title(q),reasons[q.state])+value('地表 Z',fmt(q.h))+
   value(q.deck?'板底净空':'地表与原点差',fmt(q.deck?q.head:q.delta)+' cm')+
   value(q.deck?'低层楼板':q.state==='gap'||q.state==='post'?'超出下探':'中心余量',q.deck?current.decks.length+' 件':fmt(q.state==='gap'||q.state==='post'?q.gap:q.range)+' cm')+
   value('全楼底部风险',current.failures.length+' 件')
  const bounded=Number.isFinite(current.hi+current.lo)&&current.n&&!current.missing
  $('cutCenter').disabled=!bounded||current.conflict>0
  $('sectionHint').textContent=bounded?current.conflict>0?'各处要求的 Z 区间缺少交集，差 '+fmt(current.conflict)+' cm。':'计入 '+current.site.margin+' cm 余量后，整体 Z 可取 '+fmt(current.lo)+' 至 '+fmt(current.hi)+' cm。':'覆盖不全或缺少接地点，无法给出整栋 Z 范围。'
  for(const el of $('sectionPlot').querySelectorAll('[data-through]'))el.onclick=()=>move(+el.dataset.through)
 }
 function move(id){
  if(!current.byIndex.has(id)){$('sectionHint').textContent='这个编号不在底部检测表内，请选择地基、底柱或低层楼板。';return}
  focus=id;render()
 }
 const shift=z=>{
  if(!Number.isFinite(z)||Math.abs(z)>5e6){$('sectionHint').textContent='Z 需要在 ±5000000 cm 内';return}
  current=inspect(p,field,{...start.site,z});render()
 }
 for(const [id] of jump)on('cue'+id,()=>move(id))
 for(const [i,k] of ['alongX','alongY'].entries())on(k,()=>{
  axis=i;$('alongX').classList.toggle('on',!i);$('alongY').classList.toggle('on',!!i);render()
 })
 on('findCut',()=>move($('cutId').valueAsNumber))
 on('zoomCut',()=>{zoom=!zoom;$('zoomCut').textContent=zoom?'查看全宽':'放大局部';render()})
 on('cutVisit',()=>{close();choose([focus],true)})
 on('cutReset',()=>{current=start;render()})
 on('cutCenter',()=>shift((current.lo+current.hi)*.5))
 $('shiftZ').oninput=()=>shift(start.site.z+$('shiftZ').valueAsNumber)
 $('cutZ').onchange=()=>shift($('cutZ').valueAsNumber)
 on('useCutZ',()=>{close();d.apply({z:current.site.z})})
 render()
}

