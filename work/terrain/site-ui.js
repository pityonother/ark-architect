import {assess,recommend,constructionLines,issueText,siteAddress,cm} from './verdict.js'
import {obBrief,records,direction} from './obstacles.js'
import {crossSection} from './section-ui.js'

export function mapAdvice(q){
 const v=assess(q),o=obBrief(q)
 return [v.title,v.state==='pass'?v.counts.join('　'):v.reason,
  q.instances?o.label:''].filter(Boolean).join('　·　')
}

function cleared(q){
 if(!q.instances)return []
 const labels={real:'疑似需清理',solid:'固定或可能承地',box:'仅外框待核',visual:'仅显示'}
 return records(q).filter(v=>v.kind!=='visual').map(o=>labels[o.kind]+'　'+o.label+'　'+direction(q.site,o.pos)+
  '　('+Array.from(o.pos,k=>k.toFixed(1)).join(', ')+')　'+o.name+
  (o.ids.length?'　关联 '+o.ids.map(i=>'#'+i).join(' '):''))
}
export function checklist(q,v){
 const o=obBrief(q)
 const text=['方舟建筑工坊　  PvE 地表检查单',siteAddress(q)+'　坐标单位 cm','',
  v.title,v.counts.join('　'),v.reason,v.action,...v.notices,
  ...(q.failures.length?['','当前风险',...q.failures.map(t=>issueText(q,t))]:[])]
 if(v.fix)text.push('','建议的原地改法（尚未应用）',siteAddress(v.check),
  ...constructionLines(v.fix).map(t=>t.title+'　'+t.action+'　自下而上 '+t.posts),
  '调整后仍有 '+v.check.failures.length+' 件底部高度冲突。',
  ...v.check.failures.map(t=>issueText(v.check,t)),
  v.fix.t.entries.length>2000?'调整后超过 2,000 件，需分段导出。':'')
 if(v.check&&v.kind==='height')text.push('调整后 '+siteAddress(v.check))
 text.push('','当前位置的杂物与地貌',o.label,o.types.join('　'),...cleared(q))
 if(v.check?.instances)text.push('','应用建议后的杂物与地貌',obBrief(v.check).label,...cleared(v.check))
 text.push('','北向上，以模板原点为参照。清单只列入检测到的相交与外框提示。资源可能已采集或刷新。固定地貌不要当成可移除杂物。','离线地形判断不含服务器现场状态和完整施工顺序。')
 return '\ufeff'+text.join('\r\n')
}
function plan(d){
 if(d.lastSiteReview?.result===d.result)return d.lastSiteReview.advice
 const advice=recommend(d.result,d.earth,d.ui(),d.layers)
 d.lastSiteReview={result:d.result,advice}
 return advice
}
function apply(d,v){
 const u=d.ui()
 if(!v.check||d.lastSiteReview?.result!==d.result)return
 u.close()
 d.cut=false;d.page='site'
 u.edit(()=>{
  d.site={...d.site,z:v.target}
  if(v.fix){u.replace(v.fix.t);d.layers=v.fix.layers}
 })
 u.$('info').scrollTop=0
 u.toast(v.fix?'已在原位改造，清障清单已更新 · 可撤销':'已只调整整栋高度 · 可撤销')
}
function preview(d,v){
 const u=d.ui(),{modal,$,row,note,btn,kv,esc,on}=u,q=d.result,r=v.check
 const fix=v.fix,lines=fix?constructionLines(fix):[],newObs=obBrief(r)
 const instructions=lines.map(k=>'<button class="fixItem" data-repair-id="'+k.index+'"><strong>'+esc(k.title)+'　↗</strong><span>'+esc(k.action)+'</span><samp>从下往上　'+esc(k.posts)+'</samp></button>').join('')
 const after=assess(r)
 const partial=v.kind==='partial'
 const dz=r.site.z-q.site.z
 modal('原地调整预览','<div id="repairPreview">'+
  '<strong>保留所选 X、Y 和朝向</strong>'+note(v.action)+
  (Math.abs(dz)>.0001?kv('整栋 Z（厘米）',q.site.z.toFixed(1)+' → '+r.site.z.toFixed(1)):'')+
  kv('底部风险',q.failures.length+' → '+r.failures.length+' 件')+
  (q.profile.protect.size?kv('下沉区通过',r.sunk+' / '+q.profile.protect.size+' 块 · 保留相对高度'):'')+
  (fix?kv('构件合计',q.profile.rows.length+' → '+fix.t.entries.length+' 件'):'')+
  (instructions?'<div class="fixItems">'+instructions+'</div>':'')+
  (fix?.t.entries.length>2000?'<p class="amber">改后超过 2,000 件。请在「分段」按组导出。</p>':'')+
  (r.instances?note('改后'+newObs.label+'。'+newObs.types.join('　')):'')+
  (after.notices.length?note(after.notices.join(' · ')):'')+
  (partial?'<div class="geoWarn">方案只能解决一部分问题。请先处理剩余位置。'+esc(r.failures.slice(0,6).map(b=>issueText(r,b)).join('、'))+'</div>':'')+
  note('改动只在确认后生效，可以撤销。完成后请再检查杂物和施工顺序。')+
  row(btn('cancelRepair','返回')+btn('approveRepair',partial?'仅应用已解决部分':fix?'按方案修改':'只调整高度','primary'))+'</div>')
 on('approveRepair',()=>apply(d,v))
 on('cancelRepair',u.close)
 $('repairPreview').querySelectorAll('[data-repair-id]').forEach(b=>b.onclick=()=>{
  u.close();crossSection(d,+b.dataset.repairId)
 })
}
export function advicePanel(d,bind=false){
 const q=d.result,u=d.ui(),{on,$,esc,btn,row}=u
 const v=plan(d),o=obBrief(q),partial=v.kind==='partial'
 if(bind){
  if($('repairHere'))on('repairHere',()=>preview(d,v))
  if($('showRisk'))on('showRisk',()=>q.byIndex.has(v.lead)?crossSection(d,v.lead):u.choose([v.lead],true))
  if($('siteSheet'))on('siteSheet',()=>u.download(checklist(q,v),'-原地检查单.txt','text/plain;charset=utf-8'))
  if($('siteOrder'))on('siteOrder',()=>u.setPanel('plan'))
  return
 }
 const buttons=(v.check?btn('repairHere',v.kind==='height'?'查看升降量':partial?'查看部分改法':'查看原地改法','primary'):'')+
  (v.lead!=null?btn('showRisk','定位 #'+v.lead):'')
 const count=v.counts.join('　')
 const content=v.state==='pass'?v.action:v.reason+' '+v.action
 const note=v.notices.filter(t=>!v.reason.includes(t)).join(' · ')
 return '<div class="siteVerdict '+v.state+'" id="siteVerdict" role="status">'+
  '<div class="verdictTop"><i></i><strong>'+esc(v.title)+'</strong></div>'+
  (count?'<div class="verdictCount">'+esc(count)+'</div>':'')+
  '<div class="verdictBody">'+esc(content)+'</div>'+
  (note?'<div class="verdictNote">'+esc(note)+'</div>':'')+
  (buttons?row(buttons):'')+'</div>'+
  (q.instances?'<button id="seeObstacles" class="clearLink'+(o.count||o.review?' needs':'')+'"><strong>'+esc(o.label)+'<i>↗</i></strong>'+
  '<span>'+esc(o.types.slice(0,3).join('　')+(o.types.length>3?' 等':'')||'查看景物与关联件')+'</span></button>':'')+
  row(btn('siteSheet','存检查单')+btn('siteOrder','检查施工顺序'))+
  '<div class="siteCaveat">离线检查地面条件，自动建造还取决于支撑链和现场情况。</div>'
}
