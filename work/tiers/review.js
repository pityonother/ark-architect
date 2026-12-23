import {compareBuild,staticDelta,proofSize} from './buildability.js'
import {heldPieces,verifyStage} from './stage.js'
import {verdict,ranks,priority,bitCounts,description,numbers,ordered,reportCSV,stepsCSV} from './review_text.js'

const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const n=x=>Number(x).toLocaleString('en-US')
const refs=a=>numbers(a.slice(0,12))+(a.length>12?' 等 '+n(a.length)+' 件':'')
const metric=(label,v,extra='')=>'<div><span>'+label+'</span><b>'+v+'</b><small>'+extra+'</small></div>'
const expansion=(title,body,cls='')=>'<details class="br-'+cls+'"><summary>'+title+'</summary>'+body+'</details>'
const item=(title,value)=>'<div class="br-item"><span>'+title+'</span><b>'+value+'</b></div>'
const btn=(prop,title,cls='')=>'<button type="button" '+prop+' class="br-btn '+cls+'">'+title+'</button>'
const note=s=>'<p>'+s+'</p>'
const phaseCount=p=>n(p.batches.length)+' 批 · '+n(p.pending.length)+' 件待排'
const unused=p=>p.pending.length?'（'+refs(p.pending)+'）':''
const statusHint=p=>p.rank==='order'||p.rank==='inherited'||p.rank==='new'||p.rank==='unknown'
function evidence(p){
 const x=p.known?.exact
 if(!x)return '这组构件未纳入同姿态索引'
 if(!x.files)return '其余 '+n(proofSize)+' 份原文件中未找到同款同姿态实例'
 return '同款同姿态见于 '+n(x.files)+' 份原文件，其中这两件无皮肤的有 '+n(x.bare)+' 份。例 '+x.examples.map(e=>'Wikily #'+e.id+'（#'+e.i+'、#'+e.j+'）').join('、')
}
function pairCard(p,r,index,name,action){
 const pending=!r,first=pending?p.j:p.first,last=pending?p.i:p.last
 const title='#'+first+' '+esc(name(first))+' <span class="br-arrow">'+(pending||!p.placed?'×':'→')+'</span> #'+last+' '+esc(name(last))
 const link=btn('data-locate="'+index+'"',action,'br-locate')
 const depth=p.extra?'检测范围内的其他邻件':'静态穿入 '+p.depth+' cm'
 if(pending)return '<div class="br-pair"><div class="br-line"><span>'+title+'</span>'+link+'</div><small>'+depth+'</small></div>'
 const info=note('<b>正常放置</b>　'+esc(description(p.test)))+
   note('<b>反向放置</b>　'+esc(description(p.reverse)))+
   note('原搭配同方向为'+verdict[p.original.state]+'。'+esc(evidence(p))+'。')+
   note('按高度分组预排　'+ordered(p,r.after.plan)+'<br>从文件开头扫描　'+ordered(p,r.after.file,true)+' · '+(p.rawTest?verdict[p.rawTest.state]:'待核对'))+
   (p.test.uncertainSnap?note('未唯一确认实际吸附点，采用普通放置范围。'):'')
 const hint=!p.placed?'未排入施工，先后未知':p.orderSensitive?'建议先放 #'+(p.test.state==='hit'?last:first)+'，再放 #'+(p.test.state==='hit'?first:last):
  p.test.state==='filtered'&&p.test.points?'检测盒有交集，类型规则生效时忽略':p.known?.exact.files?'原文件佐证 '+n(p.known.exact.files)+' 份':''
 return '<div class="br-pair" data-rank="'+p.rank+'"><div class="br-line"><span>'+title+'</span>'+link+'</div>'+
  '<div class="br-flags"><strong>'+ranks[p.rank]+'</strong><small>'+depth+'</small><small>'+hint+'</small></div>'+
  expansion('检测依据和顺序',info,'basis')+'</div>'
}
function details(r,name){
 const c=r.changes,src=r.before,dst=r.after,sims=r.scenarios,scan=r.scan
 const count=(a,k)=>a.filter(x=>x.state===k).length
 const difference=(label,arr)=>item(label,n(arr.length)+' 件'+(arr.length?'　'+refs(arr):''))
 let body=item('严格吸附姿态吻合',count(src.snaps,'exact')+' → '+count(dst.snaps,'exact')+' 件')+
  item('换材后支撑统计','地基 '+count(dst.support,'foundation')+' · 直连柱 '+count(dst.support,'pillar')+' · 链内 '+count(dst.support,'linked')+' · 豁免 '+count(dst.support,'exempt'))+
  difference('吸附状态改变',c.snaps)+difference('支撑状态、根或距离上限改变',c.support)+difference('连接候选改变',c.links)+
  difference('预排位次改变',c.order)+difference('推演批次改变',c.phase)+difference('推演吸附目标改变',c.parent)+difference('推演支撑根改变',c.root)+
  difference('按文件扫描的批次改变',c.filePhase)+
  item('换材前预排',phaseCount(src.plan))+item('换材后预排',phaseCount(dst.plan)+unused(dst.plan))+
  item('换材后文件顺序',phaseCount(dst.file)+unused(dst.file))+
  note('按 DevKit 的高度与平面对角线分组预排，另核对原文件顺序。每次从头扫描，默认每批最多 5 件。定位编号从 0 开始。')
 const neutral=dst.snaps.map((x,i)=>x.state==='none'&&dst.support[i].state==='exempt'?i:-1).filter(i=>i>=0)
 if(neutral.length&&neutral.length<=5)body+=note('未匹配吸附但免邻近地基检查的构件为 '+neutral.map(i=>'#'+i+' '+esc(name(i))).join('、')+'。')
 const simulations=item('只拦截换材后才命中的构件',phaseCount(sims.newOnly)+unused(sims.newOnly))+
  item('新增相交中，普通检测命中就拦截',phaseCount(sims.probes)+unused(sims.probes))+
  item('同一条件按文件原顺序扫描',phaseCount(sims.file)+unused(sims.file))+
  item('若所有新增静态相交都被拦截',phaseCount(sims.conservative)+unused(sims.conservative))+
  note('这几种假设只改变对新增静态相交的处理。最严格一项故意忽略类型过滤，不能用来预测实机失败件数。')
 const other=note('按预排方向核查已排入且至少一侧换材的邻件，筛出 '+n(scan.tested)+' 对候选。放置命中 '+n(scan.hits.length)+' 对，其中 '+n(scan.oldHits)+' 对在原搭配也命中。另有 '+scan.unknown+' 对检测不确定、'+scan.missing+' 件缺少范围或形体。')+
  (scan.hits.length?'<div class="br-links">'+scan.hits.slice(0,80).map((h,i)=>btn('data-check-hit="'+i+'"','#'+h.first+' → #'+h.last+(h.inherited?' · 原有':' · 复核'))).join('')+'</div>':'')+
  note('同一对可能同时出现在静态相交和放置命中中。这里只核查普通检测盒及其扫掠范围，复杂形体、活动的父件、动态碰撞通道与蓝图回调仍有不确定性。')
 return expansion('支撑与施工顺序',body,'flow')+expansion('不同拦截条件下会停在哪里',simulations,'scenario')+
  expansion('整栋放置检测 · 原搭配也命中 '+scan.oldHits+' 对',other,'whole')+
  expansion('检查范围',note('本机 DevKit 的构件类、碰撞体、放置方向和类型过滤规则。假设地基均能落地，材料和权限充足。未运行游戏，未模拟世界物体、服务器设置和实时吸附选择。')+
   note('同姿态索引来自对蒸汽朋克小屋新增相交的专项抽查。排除 #212 自身，在去重原文件中要求两端构件类、变体、翻面一致，相对距离误差不超过 0.1 cm、相对朝向误差不超过 0.05°。只能说明摆法曾共存。'),'scope')
}
export function mountReview(host,{cat,src,dst,fixed=new Set(),label,locate,download,prefix,delta,alive,cache={},target,action='定位'}){
 const name=i=>label(dst.entries[i].structure)
 const stale=()=>!host.isConnected||!alive()
 const q=s=>host.querySelector(s)
 const log=(s,d,m)=>{const p=q('.br-progress');if(p&&!stale())p.textContent=s+(m?'　'+Math.min(100,Math.round(d/m*100))+'%':'')}
 const staticResult=delta??staticDelta(cat,src.entries,dst.entries)
 const lead=staticResult.limited?'部分构件缺少形体或检查已达上限。':''
 host.className='br';host.dataset.state='running'
 host.innerHTML='<div id="brSummary"></div><div id="brStage"></div><div id="brDetails"></div><div id="brPairs"></div>'
 function list(r){
  const all=r?[...r.pairs,...r.scan.outside]:staticResult.added
  const rows=all.map((p,i)=>({p,i}))
  if(r)rows.sort((a,b)=>priority[a.p.rank]-priority[b.p.rank]||a.i-b.i)
  q('#brPairs').innerHTML='<div class="br-caption">新增静态相交 '+n(staticResult.added.length)+' 对'+(r?.scan.outside.length?'　另有 '+r.scan.outside.length+' 对新增放置命中':'')+'</div>'+
   '<div id="diffPairs"></div>'
  let cursor=0
  function more(){
   q('#morePairs')?.remove()
   const group=rows.slice(cursor,cursor+30);cursor+=group.length
   q('#diffPairs').insertAdjacentHTML('beforeend',group.map(({p,i})=>pairCard(p,r,i,name,action)).join('')+
    (cursor<rows.length?btn('id="morePairs"','查看更多'):''))
   for(const {p,i} of group)q('[data-locate="'+i+'"]').onclick=()=>locate(r?p:{first:p.j,last:p.i},r)
   if(q('#morePairs'))q('#morePairs').onclick=more
  }
  more()
 }
 const baseLine=lead+'静态相交 '+staticResult.before.issues.length+' → '+staticResult.now.issues.length+' 对，新增 '+staticResult.added.length+' 对，消失 '+staticResult.removed.length+' 对。'
 const overview=q('#brSummary')
 overview.innerHTML=note(baseLine)+'<div class="br-progress" role="status">正在读取放置与支撑数据…</div>'
 list(null)
 function render(r){
  cache.report=r;cache.baseline=r.before
  const c=bitCounts(r),s=r.scenarios
  const priorityRows=r.pairs.filter(statusHint)
  const danger=r.limited||c.extra||c.unknown||r.scan.unknown||r.changes.degraded.length
  const main=r.ground?'缺少柱脚接地依据，施工顺序待核对':r.limited?'部分数据不足，结论仅覆盖已检查构件':c.extra?'发现 '+c.extra+' 对新增放置命中':c.unknown||r.scan.unknown?'未检出新命中，仍有未判定的构件对':'未检出换材新增的放置命中'
  const inheritance=r.pairs.filter(p=>p.inherited).map(p=>'#'+p.first+' → #'+p.last)
  const extraPending=s.probes.pending.filter(i=>r.after.plan.rows[i].phase>=0)
  const g=r.ground
  const groundNote=g?'<div class="br-callout">未找到独立地基。换材前后待排 '+n(r.before.plan.pending.length)+' → '+n(r.after.plan.pending.length)+' 件。'+
   '如果假设每列底柱都接地，换材后有 '+g.after.assumptions+' 根底柱可供支撑，待排件数为 '+g.before.pending.length+' → '+g.after.pending.length+unused(g.after)+'。'+
   '请在工坊选址后核对柱脚。这里的接地仅为假设。</div>':''
  overview.innerHTML='<div class="br-head'+(danger?' attention':'')+'">'+main+'</div>'+
   '<div class="br-stats">'+metric('新增静态相交',n(r.delta.added.length)+' 对','原有 '+r.delta.before.issues.length+' · 换后 '+r.delta.now.issues.length)+
   metric('新增放置命中',r.limited&&!r.after.plan.batches.length?'待核对':c.extra+' 对','普通检测 · 预排方向')+metric('支撑变化',r.changes.support.length+' 件','连接变化 '+r.changes.links.length+' 件')+
   metric('换材后预排',r.after.plan.batches.length+' 批',r.after.plan.pending.length+' 件待排')+'</div>'+
   groundNote+(lead?note(lead):'')+
   (r.pairs.length?note('新增静态相交中，'+[c.excluded&&c.excluded+' 对按规则过滤',c.clear&&c.clear+' 对不在放置检测范围内',c.baseline&&c.baseline+' 对在原搭配也命中',c.sensitive&&c.sensitive+' 对交换先后会有影响',c.unknown&&c.unknown+' 对资料不足'].filter(Boolean).join('，')+'。'):'')+
   (priorityRows.length&&!g?'<div class="br-callout">'+(inheritance.length?'原搭配也命中　'+inheritance.slice(0,4).join('，')+'。':'')+
    (extraPending.length?'如果服务器拦截这些命中，'+refs(extraPending)+' 可能无法排入施工。':'')+
    (priorityRows.some(p=>p.orderSensitive&&p.placed)?'下方列出了建议顺序。':'请复核下方构件。')+'</div>':'')+
   note((c.watched?'其中 '+c.watched+' 对有同款同姿态的原文件实例。':'')+'假设地基可落地。已保存的摆法和离线推演都不能保证游戏自动建造成功。')+
   '<div class="br-actions">'+btn('id="brExport"','下载复核表 · CSV')+'</div>'
  q('#brExport').onclick=()=>download(reportCSV(r,dst,label),prefix+'-Review.csv','text/csv;charset=utf-8')
  q('#brDetails').innerHTML=details(r,name)
  for(const b of host.querySelectorAll('[data-check-hit]'))b.onclick=()=>locate(r.scan.hits[Number(b.dataset.checkHit)],r)
  list(r)
  host.dataset.state='ready'
  const hold=heldPieces(cat,dst,r,fixed)
  if(hold.length){
   const stage=q('#brStage')
   const draw=copy=>{
    cache.stage=copy
    if(!copy){stage.innerHTML=note('分步方案未通过支撑或顺序复核。已保留完整方案。');return}
    stage.innerHTML='<div class="br-callout">可选分步方案　先建 '+copy.kept.length+' 件主体，再手动补放 '+numbers(copy.delay)+'。保留原位置和'+esc(target)+'材质，完整导出不变。'+
     copy.steps.map(s=>note('#'+s.i+' '+esc(name(s.i))+' 吸附到主体 #'+s.mainIndex+' '+esc(name(s.j))+' · '+esc(s.name))).join('')+'</div>'+
     '<div class="br-actions">'+btn('id="brBody"','下载主体 · '+copy.kept.length+' 件 JSON')+btn('id="brSteps"','下载补件定位表')+'</div>'
    q('#brBody').onclick=()=>download(copy.text,prefix+'-Body-'+copy.kept.length+'.json','application/json')
    q('#brSteps').onclick=()=>download(stepsCSV(copy,dst,label),prefix+'-Finish.csv','text/csv;charset=utf-8')
   }
   if(cache.stage)draw(cache.stage)
   else{
    q('.br-actions').insertAdjacentHTML('beforeend',btn('id="brTry"','验证延后补放 '+numbers(hold),'br-emphasis'))
    q('#brTry').onclick=async e=>{
     e.currentTarget.remove()
     stage.innerHTML='<div class="br-progress" role="status">复核主体和补件…</div>'
     try{
      const result=await verifyStage(cat,dst,r,fixed,log,stale)
      if(!stale())draw(result)
     }catch(e){if(!stale())stage.textContent=e.message}
    }
   }
  }
 }
 if(cache.report){render(cache.report);return}
 requestAnimationFrame(async()=>{
  if(stale())return
  try{
   const r=await compareBuild(cat,src.entries,dst.entries,{fixed,delta:staticResult,before:cache.baseline,progress:log,stale})
   if(r&&!stale())render(r)
  }catch(e){
   if(!stale()){host.dataset.state='error';overview.innerHTML=note(baseLine)+note(esc(e.message))}
  }
 })
}
