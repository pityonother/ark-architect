import {createElement, X, FlaskConical, ArrowUpRight, CircleCheck, Play, FolderOpen, Download, Crosshair, Layers, Ban} from 'lucide'
import {attachTour} from './tour.js'
import {prepareJob,skinTally} from './plan.js'
import {photoLens} from './lens.js'

const q=id=>document.getElementById(id)
const icon=i=>createElement(i).outerHTML
const count=n=>Number(n??0).toLocaleString('zh-CN')
const elapsed=n=>n>=60?Math.floor(n/60)+' 分 '+Math.floor(n%60)+' 秒':Math.floor(n||0)+' 秒'
const button=(id,name,glyph,style='')=>'<button type="button" id="'+id+'" class="'+style+'">'+(glyph?icon(glyph):'')+name+'</button>'
const pair=(name,value)=>'<div class="labPair"><span>'+name+'</span><b>'+value+'</b></div>'
const action=(key,label)=>'<button class="quiet labLink" data-demo="'+key+'">'+label+icon(ArrowUpRight)+'</button>'

export function attachLab(api,editor){
 attachTour(api,editor)
 const {send}=api,{esc,toast,snapshot,project}=editor
 api.directStages=async()=>{
  const body=snapshot(),job=await prepareJob(body)
  if(snapshot()!==body||job.locked||job.parts.length<2)throw Error('分段或工程已变化，请重新打开导出。')
  job.exportFile(editor.download)
 }
 q('workspace').insertAdjacentHTML('beforebegin',button('labOpen','作品与实测',FlaskConical))
 const trigger=q('labOpen'),modal=document.createElement('dialog')
 trigger.title='打开精选建筑，使用本机 DevKit 5.8 验证模板锤'
 modal.id='lab';modal.setAttribute('aria-labelledby','labHeading')
 document.body.appendChild(modal)
 let catalog,run,plan,source,kind,models,seq=0,task,activeTab='works',pending=false,selection=[]
 let selectedSequence=null,quick=true
 const compact=()=>kind==='rose'&&selectedSequence==='five'&&!!catalog?.compact
 const sequence=()=>kind==='rose'?(compact()?catalog.compact:catalog?.list?.rose?.sequence):null
 const staged=()=>!!sequence()&&['five','nine'].includes(selectedSequence)
 const segments=()=>compact()?'五锤':'九锤'
 function reportButtons(){
  const labels={palace:'构件实录',manual:'施工手册',comparison:'同机位实景'}
  const buttons=['palace','manual','comparison'].filter(key=>catalog?.reports?.includes(key))
  if(!buttons.length)return ''
  return '<div class="labRecords">'+buttons.map(k=>'<button type="button" data-report="'+k+'" class="quiet">'+labels[k]+icon(ArrowUpRight)+'</button>').join('')+'</div>'
 }
 const tip=(msg,warn=false)=>{
  const el=q('labMsg')
  if(!modal.open||!el)return toast(msg)
  el.textContent=msg;el.classList.toggle('bad',warn)
 }
 const fail=e=>tip(e.message||String(e),true)
 function showExample(key,heading,countLabel,intro){
  const match=kind===key
  const result=catalog.list[key].summary
  const mark=result?.verified?icon(CircleCheck)+' '+count(result.built)+' 件实测':'工程预览'
  return '<article><button class="labCover" data-demo="'+key+'" aria-label="打开'+heading+'">'+
   '<img alt="" src="'+catalog.images[key]+'"><span>'+mark+'</span></button>'+
   '<div class="labCardText"><span>'+countLabel+'</span><h3>'+heading+'</h3><p>'+intro+'</p>'+
   '<div class="row">'+action(key,match?'重新载入原版':'打开工程')+'<span class="spacer"></span>'+
   (key==='clock'?action('original','作者原件 · 615'):action('rose-tour','漫步花廊'))+'</div></div></article>'
 }
 function whiteRayCard(){
  const ray=api.boot.summary?.whiteRay
  if(!ray)return ''
  return '<article class="labOriginal"><button class="labCover" data-demo="white-ray" aria-label="打开逐潮 · 云海白鳐">'+
   '<img alt="" src="'+api.url('picture-white-ray')+'"><span>可编辑工程</span></button>'+
   '<div class="labCardText"><span>工坊原创　/　'+count(ray.pieces)+' 件</span><h3>逐潮 · 云海白鳐</h3>'+
   '<p>沿五座花拱走进潮汐厅，抬头看天井，登上翼背的花园。内置九个镜头，可逐件调整外观。</p>'+
   '<div class="row">'+action('white-ray','打开编辑')+'</div></div></article>'
 }
 function works(){
  const deck=q('labWorks')
  const original=whiteRayCard()
  if(!catalog?.list){
   deck.innerHTML=original?'<div class="labCards">'+original+'</div>':'精选工程未安装。仍可使用 DevKit 检查当前工程。'
   return
  }
  deck.innerHTML='<div class="labCards">'+original+showExample('rose','绯蔷宫 · 玫瑰花走廊','工坊设计　/　2,148 件　·　'+(catalog.compact?'两锤、五锤、九锤':catalog.list.rose.sequence?'双锤或九锤':'两锤'),
    '沿七重花拱走进玻璃中殿。花廊参考长情的视频，双塔与花房为新设计。外观需 Deluxe Dreamhouse。')+
   showExample('clock','蒸汽朋克小屋','LolsAtLance　/　Wikily #212　·　施工版',
    '保留原皮肤和烟囱顶高度，修整屋面和栏杆。施工版 628 件，需两处落地标高。封面为 DevKit 现场。')+
   '</div>'+(catalog.reports?.length?'<div class="labNote"><div><strong>绯蔷宫 · 施工记录</strong><p>查看真实落成顺序、模型与皮肤变体。</p></div>'+reportButtons()+'</div>':'')+
   '<div class="labNote"><div><strong>原作剩下的 14 件</strong>'+
   '<p>放宽碰撞后仍有 10 面斜墙和 2 个短门框卡在翻转检查。2 扇木门又依赖门框。默认碰撞下还要处理其他 26 件。</p></div>'+
   action('original-issues','定位这 14 件')+'</div>'
 }
 async function openExample(key){
  const walk=key==='rose-tour',issues=key==='original-issues'
  const id=walk?'rose':issues?'original':key
  const ticket=seq
  tip('正在预载模型和皮肤，并保留当前工程快照…')
  let text
  if(id==='white-ray'){
   await api.warm(['original-white-ray'])
   text=api.json('original-white-ray')
  }else text=await send('demoProject',{key:id})
  if(!modal.open||ticket!==seq)return
  await api.mirror(snapshot(),'snapshot')
  if(!modal.open||ticket!==seq)return
  await api.openBody(text)
  modal.close()
  if(id==='white-ray'){
   document.querySelector('#roseTour [data-eye="0"]')?.click()
  }
  if(id==='clock'||id==='original'&&!issues){
   const v=editor.view
   v.visit([5250,-4100,3060],[0,-80,1060],Math.min(72,Math.max(34,43/v.aspect)))
   editor.refreshStatus()
  }
  if(issues)editor.locate(catalog.list.original.groups.flatMap(g=>g.ids))
  if(walk)requestAnimationFrame(()=>requestAnimationFrame(()=>document.querySelector('#roseTour [data-eye="1"]')?.click()))
  toast(issues?'已选中原作者文件中的 14 件。打开「实测」可分别定位。':
    id==='white-ray'?'点击下方镜头参观白鳐。当前为工坊设计稿，尚未验证自动建造。':
    id==='rose'?'工程含两个施工分段。点击下方镜头切换视角。':'已按原有皮肤载入，Ctrl + Z 可返回上一工程')
 }
 function tab(key){
  activeTab=key
  for(const name of ['works','test']){
   const b=modal.querySelector('[data-pane="'+name+'"]')
   b.classList.toggle('on',name===key);b.setAttribute('aria-selected',String(name===key))
  }
  q('labWorks').hidden=key!=='works';q('labTest').hidden=key!=='test'
  q('showExports').hidden=key!=='works'
  tip(key==='test'?'实测使用当前完整工程，测试场地与游戏存档相互独立。':'打开作品前会留存当前工程。模板锤文件可从右侧目录取用。')
 }
 function stock(){
  const items=staged()?sequence().materials:catalog?.list?.[kind]?.materials
  if(!items?.length)return ''
  const open=q('labStock')?.open?' open':''
  const divided=items[0].per.length>1
  const headings=staged()?sequence().steps.map((s,i)=>'<th title="'+esc(s.title)+'">'+String(i+1).padStart(2,'0')+'</th>').join(''):
   divided?'<th>主楼</th><th>花廊</th>':''
  const row=a=>'<tr><td>'+esc(a.name)+'</td>'+(divided?a.per.map(n=>'<td>'+(n?count(n):'–')+'</td>').join(''):'')+'<td>'+count(a.total)+'</td></tr>'
  return '<details id="labStock"'+open+'><summary>实测备料表 · '+items.length+' 类成品件</summary>'+
   '<small>按实际背包用量，合并同物品的变体。染料和皮肤另计。</small>'+
   '<div class="labSupply"><table><thead><tr><th>成品件</th>'+headings+
   '<th>合计</th></tr></thead><tbody>'+items.map(row).join('')+'</tbody></table></div></details>'
 }
 const locate=(ids,name)=>'<button class="labLocate" data-locate="'+(selection.push(ids)-1)+'">'+icon(Crosshair)+esc(name)+' · '+count(ids.length)+'</button>'
 function report(r,tag){
  const other=r?.otherSkinParameters
  const ok=r.verified
  const trial=r.appearanceTrial,finish=r.finishSkins
  const skin=skinTally(plan,r)
  const exact=r.stages.length===r.stageCount&&r.stages.every(s=>s.nativeRoundtrip&&!s.changed.length)
  const snap=r.stages[1]
  const painted=r.observedPaint??0
  const pieces=r.stages.map((s,i)=>'<div class="labPhase"><span>'+String(i+1).padStart(2,'0')+'</span><div><b>'+
   esc(s.name)+'</b><small>'+elapsed(s.elapsed)+'　·　'+count(s.moves)+' 次换位'+(s.ledge?'　·　325 cm 高台':'')+
   (s.remainingAfterComplete!=null?'　·　完成后累计 '+count(s.remainingAfterComplete):'')+'</small></div><b>'+count(s.built)+' / '+count(s.count)+'</b></div>').join('')
  const flag=ok?'实体全部建成':r.diagnostic?'分批诊断':r.state==='cancelled'?'验证取消':r.state==='partial'?'未全部建成':'验证中断'
  return '<div class="labResult '+(ok?'passed':'')+'"><div class="row"><b>'+tag+' · '+flag+'</b>'+
   '<span class="spacer"></span><strong>'+count(r.built)+' / '+count(r.total)+'</strong></div>'+
   '<small>UE '+esc(r.engine?.split('-')[0])+'　·　'+(r.defaultCollision?'默认碰撞':'未确认碰撞条件')+
   (r.diagnostic?'　·　引擎分批检查':'　·　角色持锤')+'</small></div>'+
   (finish?'<div class="labStats">'+pair('完工菜单 · 模板皮肤',count(finish.menuCount)+' 次')+
    pair('游戏吸附对位',count(finish.joins)+' / '+(r.stageCount-1))+
    pair('装饰箱变体与可见模型',count(finish.decorMatches)+' / '+count(finish.decor))+
    pair('全部皮肤变体与可见模型',count(finish.correct)+' / '+count(finish.expected))+
    pair('被额外套用皮肤的构件',count(finish.changedBare.length)+' 件')+
    '</div><small>只操作游戏完成菜单。核对皮肤编号、变体参数和可见模型名称及数量，未调用工坊逐件补应用。</small>':'')+
   pieces+'<div class="labStats">'+pair('原生读回与上传',exact?'逐件一致':'请查差异')+
   pair('最大位置偏差',r.built?(r.maxPosition?.toFixed(4)??'—')+' cm':'未测')+
   (snap?.snapped&&snap.displacement!=null?pair(r.roseSequence?'各段相对预定原点的偏差':'次锤横移 '+count(snap.lateralTrial)+' cm 后吸附',
    r.roseSequence?'最大 '+Math.max(...r.stages.map(s=>s.displacement??0)).toFixed(3)+' cm':'原点偏差 '+snap.displacement.toFixed(3)+' cm'):'')+
   (models?.total?pair('工坊本机外观模型',count(models.resolved)+' / '+count(models.total)):'')+
   (skin.wanted?pair('DevKit 实体皮肤类匹配',count(skin.matched)+' / '+count(skin.wanted)):'')+
   (r.observedCosmetics?pair('模组与皮肤编号匹配',count(r.observedCosmetics-r.cosmeticDifferences.length)+' / '+count(r.observedCosmetics)):'')+
   (r.observedSkinVariants?pair('皮肤变体参数匹配',count(r.observedSkinVariants-r.skinVariantDifferences.length)+' / '+count(r.observedSkinVariants)):'')+
   (other?.checked?pair('其他皮肤参数匹配',count(other.checked-other.differences.length)+' / '+count(other.checked)):'')+
   (skin.unbuilt?pair('尚无实体可核对的皮肤',count(skin.unbuilt)+' 件'):'')+
   (painted?pair('指定染色记录匹配',count(painted-r.paintDifferences.length)+' / '+count(painted)):'')+
   (r.flipDifferences.length?pair('翻转不一致',count(r.flipDifferences.length)):'')+
   (r.variantDifferences?.length?pair('结构变体不一致',count(r.variantDifferences.length)):'')+'</div>'+
   (r.skinDifferences.length?'<p class="labWarn">有 '+count(r.skinDifferences.length)+' 件外观未在该测试地图匹配。工坊使用本机模组预览，客户端装载后的效果仍需游戏核验。</p>':'')+
   (r.skinVariantDifferences?.length?'<p class="labWarn">有 '+count(r.skinVariantDifferences.length)+' 件未保留指定的皮肤或变体参数，可能显示默认造型。建筑件数单独统计。</p>':'')+
   (other?.differences.length?'<p class="labWarn">有 '+count(other.differences.length)+' 件的其他皮肤参数有差异。请在构件实录查询 '+
     esc(other.differences.slice(0,4).map(x=>'#'+x.id).join('、'))+(other.differences.length>4?' 等':'')+'。参数差异未必影响外观。</p>':'')+
   (trial?'<h4>独立皮肤试验 · Dreamhouse</h4><div class="labStats">'+
    pair('模板锤保留变体',count(trial.native)+' / '+count(trial.requested))+
    pair('补应用后保留变体',count(trial.menu)+' / '+count(trial.requested))+
    (trial.boxes?pair('装饰箱变体匹配',count(trial.boxNative)+' → '+count(trial.boxMenu)+' / '+count(trial.boxes)):'')+
    pair('可见模型发生切换',count(trial.changedModels)+' 件')+
    '</div><small>第二轮由工坊在测试地图中调用变体菜单，单独统计。参数相同的模型仍可能有材质或位置差异。导出的模板保持不变。</small>':'')+
   (!ok?'<p>'+esc(r.detail)+'</p>':'')
 }
 function issues(r){
  const by=new Map()
  for(const a of r?.issues??[]){
   if(!by.has(a.reason))by.set(a.reason,[])
   by.get(a.reason).push(a.index)
  }
  if(r?.otherSkinParameters?.differences?.length)by.set('其他皮肤参数',r.otherSkinParameters.differences.map(x=>x.id))
  let rows=kind==='original'?'<h4>原件中最后 14 件的位置</h4><div class="locates">'+catalog.list.original.groups.map(g=>locate(g.ids,g.label)).join('')+'</div>':''
  if(kind==='clock'&&catalog.list.clock.groups){
   rows+='<h4>施工版调整 · 原件改动 39 件，新增 13 件</h4>'+
    '<p>一只水箱移至一楼，烟囱最上方五件原位保留。点击分组在建筑上查看。</p>'+
    '<div class="locates">'+catalog.list.clock.groups.map(g=>locate(g.ids,esc(g.label))).join('')+'</div>'
  }
  if(r?.finishSkins){
   for(const [key,label]of [['parameterDifferences','完工变体差异'],['meshDifferences','可见模型差异'],['changedBare','多套了皮肤']]){
    if(r.finishSkins[key].length)by.set(label,r.finishSkins[key])
   }
  }
  if(by.size)rows+='<h4>本次未完成或有差异的构件</h4><div class="locates">'+[...by].map(([name,ids])=>locate(ids,name)).join('')+'</div>'
  return rows
 }
 function makePanel(){
  const route=sequence(),multi=staged()
  const toggle=route?'<div class="labRoute" role="group" aria-label="施工方式">'+
   '<button id="labPairMode" type="button" aria-pressed="'+!multi+'">原稿两锤</button>'+
   (catalog.compact?'<button id="labFiveMode" type="button" aria-pressed="'+compact()+'">完整五锤</button>':'')+
   '<button id="labSeqMode" type="button" aria-pressed="'+(multi&&!compact())+'">分层九锤</button></div>':''
  const joinHelp=multi?'<p>每锤只使用一个皮肤系列。关闭施工时套用皮肤，保留染色。每次完工选择「应用皮肤 → 模板皮肤 → 完成」。</p>'+
   '<details id="labAnchors"><summary>查看'+segments()+'顺序与对位件</summary><small>点击一项，选中本锤的首件和实测吸附的已建构件。导出的 ZIP 含离线对位图。</small>'+
   route.steps.map((s,i)=>'<button class="quiet" data-anchor="'+i+'"><span>'+String(i+1).padStart(2,'0')+'　'+esc(s.title)+'</span>'+count(s.count)+'</button>').join('')+'</details>':''
  q('labTest').innerHTML='<section class="labInput"><div class="labTitle">当前工程</div><h3>'+esc(project().name||'未命名工程')+'</h3>'+
   toggle+'<div class="labPills">'+count(plan.n)+' 件　·　'+(multi?segments()+'　/　'+(route.steps.length-1)+' 次吸附':
    plan.parts.length+' 锤'+(plan.parts.length>1?'　/　'+plan.parts.map(a=>count(a.ids.length)).join(' + '):''))+'</div>'+joinHelp+
   (multi?'':plan.anchors?'<p>先完成主段并释放模板。第二锤保持同向，让两个指定参考件吸附。实测会让角色横移 52 厘米，检查能否回到同一原点。</p>':
    plan.parts.length>1?'<p class="labWarn">没有唯一的接缝参考。将按文件顺序试放，原点或朝向变化时停止。</p>':'')+
   (plan.locked?'<p>会从空场建起，包含 '+count(plan.locked)+' 件锁定底图。</p>':'')+
   '<h4>测试条件</h4><p>本机 DevKit 5.8 · 单人测试地图。保留默认碰撞，自动备料，停工后尝试换站位。</p>'+
   '<label><input type="checkbox" id="labQuick" '+(quick?'checked':'')+'>施工时加速测试世界至 8 倍</label>'+
   '<small>每锤结束还原时间。只影响独立场景，实际提速受帧率影响。取消勾选可按正常速度复测。</small>'+
   (multi?'<p>启动时只读挂载本机 Dreamhouse 9404233，需约 1.5 GB 临时空间。由游戏完工菜单应用外观，不逐件补应用。</p>':
    '<label><input type="checkbox" id="labLedge" '+(['original','clock'].includes(kind)?'checked':'')+'>启用小屋的 325 厘米高台</label>'+
    '<small>平面停工后补入测试地面，不写入模板。已有 DevKit 会话时不会接管。</small>')+
   (!multi&&plan.parts.some(p=>p.template.entries.some(e=>e.skinId===1375642))?
    '<label><input type="checkbox" id="labDreamhouse">挂载本机 Dreamhouse 皮肤并复测变体</label>'+
    '<small>仅支持已验证的 9404233 版本。需约 1.5 GB 临时空间。先保留原生结果，再在独立场景中补应用变体。</small>':'')+
   (plan.outside.length?'<p class="labWarn">构件超出原生读回范围。相对原点 X、Y 各限 ±4,500 cm，Z 限 ±6,000 cm。</p>':'')+
   '<div class="labActions">'+button('labRun',multi?'启动'+segments()+'实测':'启动 DevKit 实测',Play,'primary')+
   button('labFile',multi?'导出'+segments()+'原生模板 ZIP':plan.parts.length>1?'导出分段 ZIP':'导出实测输入 JSON',Download)+'</div>'+
   '<small>冷启动需要几分钟。可以关闭面板继续编辑，任务只使用启动时的工程副本。</small></section>'+
   '<section class="labOutput"><div id="labLive" role="status"></div>'+(kind==='rose'?reportButtons():'')+'<div id="labProof"></div><div id="labIssues"></div></section>'
  q('labFile').disabled=!plan.n
  q('labQuick').onchange=e=>{quick=e.target.checked}
 }
 function traceExcerpt(record){
  if(!record?.wanted)return ''
  const a=record.actor, d=record.wanted
  const asset=path=>(path||'').split('.').pop()
  const tag=(s,id,params,extra)=>{
   if(s==='None')return '无皮肤'
   const items=[...(params||[])]
   if(extra.floatParams?.length)items.push('数值 '+JSON.stringify(extra.floatParams))
   if(extra.nameParams?.length)items.push('名称 '+extra.nameParams.join(' '))
   if(extra.objectParams?.length)items.push('对象 '+extra.objectParams.map(asset).join(' '))
   return (id||asset(s))+' · '+(items.join(' ')||'参数空')
  }
  const pose=v=>v?.map(x=>String(+x.toFixed(3))).join(' / ')||'未读到'
  return '<div class="labExcerpt"><strong>最近落成　#'+count(record.id)+'　'+esc(asset(d.cl))+'</strong>'+
   '<small>第 '+count(record.stage)+' 锤 · 文件 '+count(record.file)+' → 上传 '+count(record.upload)+
   ' → 建造 '+count(record.built)+'（下标从 0 开始）</small>'+
   (a?'<small>世界 XYZ　'+pose(a.location)+' cm<br>Roll / Pitch / Yaw　'+pose(a.rotation)+'°</small>'+
    '<small>目标　'+esc(tag(d.skin,d.family,d.strings,d.params||{}))+'　/　落成　'+esc(tag(a.skin,a.cosmeticVariant,a.skinStrings,
      {floatParams:a.skinFloats,nameParams:a.skinNames,objectParams:a.skinObjects}))+'</small>'+
    '<small>可见模型　'+esc(a.visibleMeshes?.map(asset).join(' + ')||'暂未读到')+'</small>':
    '<small>尚未取得实体。</small>')+
   '<small>显示本批最后一件的首次读数。完工外观请看构件实录。</small></div>'
 }
 function status(){
  const w=run?.worker,p=run?.progress,r=run?.summary
  const busy=!!run?.running
  const following=w?.phase==='variants'&&w.variantTotal>0
  const completed=following?w.variantSent:p?.built
  const total=following?w.variantTotal:p?.total??w?.total??plan?.n
  trigger.classList.toggle('inFlight',busy)
  trigger.title=busy?(following?'补应用变体 · ':'DevKit 验证中 · ')+count(completed)+' / '+count(total):'在本机用模板锤验证工程'
  if(!modal.open||!plan||!q('labLive'))return
  const same=(r?.fingerprint??w?.fingerprint)===plan.fingerprint&&
   !!(r?.roseSequence??w?.roseSequence)===staged()&&!!(r?.roseCompact??w?.roseCompact)===compact()
  const proof=staged()?sequence().summary:catalog?.list?.[kind]?.summary
  const latest=!!r&&same&&['complete','partial'].includes(r.state)
  const summary=latest?r:proof
  q('labRun').disabled=busy||pending||!plan.n||!!plan.outside.length
  q('labQuick').disabled=busy||pending
  if(q('labLedge'))q('labLedge').disabled=busy||pending
  if(q('labDreamhouse'))q('labDreamhouse').disabled=busy||pending
  const folder=button('labFolder','记录目录',FolderOpen,'quiet')
  let line=''
  if(busy){
   const msg=run.cancelled?'等待安全停止':w?.phase==='scene'&&p?p.message:w?.message||'正在启动验证进程'
   const phase=following?'变体请求 · 已建成 '+count(p?.built)+' 件':p?'第 '+p.stage+' / '+p.stageCount+' 锤':'启动中'
   line='<div class="labLiveRow"><span>'+(same?'本次实测':'后台实测')+'</span><b>'+esc(w?.name||'正在准备')+'</b></div>'+
    '<div class="labLiveRow"><b>'+count(completed)+' / '+count(total)+'</b><span>'+esc(phase)+'</span></div>'+
    '<progress max="'+Math.max(1,Number(total))+'" value="'+Number(completed??0)+'"></progress><p>'+esc(msg)+'</p>'+
    (w?.phase==='scene'&&w.waitReason?'<p class="labWarn">'+esc(w.waitReason)+'</p>':'')+
    traceExcerpt(p?.lastPlaced)+
    '<div class="row">'+folder+'<span class="spacer"></span>'+(run.cancelled?'':button('labStop','停止验证',Ban,'quiet bad'))+'</div>'
  }else if(run){
   const message=!w?.done?'进程已结束，未收到结束回报。请查看验证日志。':!same?'上次记录属于另一版工程。':
    latest?'本机验证已结束':w.message
   line='<div class="row"><span>'+esc(message)+'</span><span class="spacer"></span>'+folder+'</div>'+
    (run.hasReport?button('labInspector',same?'查看本次构件实录':'查看上次构件实录',Layers,'quiet'):
     w?.placementLog?'<p class="labHint">可在记录目录查询逐件 CSV 和数据库。</p>':'')+
    (w?.warnings??[]).map(m=>'<p class="labWarn">'+esc(m)+'</p>').join('')
  }
  q('labLive').innerHTML=line
  const prior=latest&&!r.appearanceTrial&&proof?.appearanceTrial
  const expanded=q('labTrialExample')?.open?' open':''
  q('labProof').innerHTML=summary?(proof?.verified&&!compact()?button('labPhotos','工坊预览与随附实测照片',Layers,'quiet'):'')+
   report(summary,latest?'本机记录':'随附记录')+
   (prior?'<details id="labTrialExample"'+expanded+'><summary>对照随附的皮肤复测记录</summary>'+report(proof,'随附记录')+'</details>':'')+
   (proof?.verified?stock():''):
   busy&&same?'':'<div class="labBlank">'+icon(FlaskConical)+'<h3>此版本还没有实测记录</h3><p>验证结束后会逐件核对位置、方向、皮肤与染色，并可直接定位未完成的部件。</p></div>'
  selection=[]
  q('labIssues').innerHTML=(plan.outside.length?locate(plan.outside,'超出模板范围'):'')+issues(summary)
 }
 let pollId=0
 async function poll(){
  const gen=++pollId
  clearTimeout(task)
  try{
   const v=await send('hammerPoll')
   if(gen!==pollId)return
   const was=run?.running
   run=v
   if(was&&!v?.running&&!modal.open)toast('DevKit · '+(v?.worker?.message||'验证进程已结束'))
   status()
  }catch(e){if(gen===pollId)fail(e)}
  if(gen===pollId&&(run?.running||modal.open))task=setTimeout(poll,run?.running?1200:4800)
 }
 async function open(){
  if(modal.open)return
  const current=++seq
  modal.innerHTML='<header><h2 id="labHeading">工坊</h2><div role="tablist"><button role="tab" data-pane="works">精选作品</button>'+
   '<button role="tab" data-pane="test">'+icon(FlaskConical)+'DevKit 实测</button></div><span class="spacer"></span>'+button('labClose','',X,'quiet')+'</header>'+
   '<div id="labWorks" class="labBody">正在读取作品…</div><div id="labTest" class="labBody">正在核对当前工程…</div>'+
   '<footer><span id="labMsg" aria-live="polite"></span><span class="spacer"></span>'+button('showExports','模板锤文件夹',FolderOpen,'quiet')+'</footer>'
  q('labClose').setAttribute('aria-label','关闭作品与实测')
  plan=null;kind=null
  modal.showModal()
  tab(run?.running?'test':activeTab)
  source=snapshot()
  const [s,list]=await Promise.all([prepareJob(source),catalog||send('collection')])
  if(!modal.open||seq!==current)return
  plan=s;catalog=list
  models=project().entries.some(e=>e.skin&&e.skin!=='None')?editor.skins?.lib?.summary(project().entries):null
  kind=Object.keys(catalog?.list??{}).find(k=>catalog.list[k].fingerprint===s.fingerprint)
  if(sequence()&&selectedSequence===null){
   const previous=run?.summary??run?.worker
   selectedSequence=previous?.fingerprint===s.fingerprint?
    (!previous.roseSequence?'pair':previous.roseCompact&&list.compact?'five':'nine'):list.compact?'five':'nine'
  }
  works();makePanel();status();await poll()
 }
 async function rosePhotos(){
  const cameras=catalog.list.rose.cameras
  const hasSequence=!!sequence()&&catalog.sequenceAngles?.includes(2)
  const angles=hasSequence?catalog.sequenceAngles:cameras?.length?(catalog.angles??[2]):[2]
  if(!angles.includes(2))return false
  const box=document.createElement('dialog')
  box.id='sitePhotos'
  box.setAttribute('aria-labelledby','photoTitle')
  box.innerHTML='<header><h3 id="photoTitle">绯蔷宫 · 同机位对照</h3><span class="spacer"></span>'+
   button('sitePhotosClose','关闭',X,'quiet')+'</header>'+
   '<nav aria-label="实测阶段">'+button('photoRaw','原稿两锤')+button('photoMenu','补应用后')+button('photoBoth','补应用前后')+
   (hasSequence?button('photoSequence','九锤完工')+button('photoCompare','两锤与九锤'):'')+
   '<span class="spacer"></span><label>机位 <select aria-label="查看机位" id="photoAngle">'+
   angles.map(i=>'<option value="'+i+'">'+String(i).padStart(2,'0')+'　'+esc(cameras?.[i-1]?.name||'花廊')+'</option>').join('')+
   '</select></label></nav><div><figure><img><figcaption></figcaption></figure>'+
   '<figure><img><figcaption></figcaption></figure></div><footer role="status"></footer>'
  const select=box.querySelector('select'),tip=box.querySelector('footer')
  const controls=Array.from(box.querySelectorAll('nav button'))
  const pairs=[['mounted','rendered'],['menu','rendered'],['mounted','menu'],['sequence','rendered'],['mounted','sequence']]
  const titles={mounted:'DevKit · 原版自动建造（两锤）',menu:'DevKit · 工坊已补应用变体',rendered:'工坊预览 · 日光',sequence:'DevKit · 九锤完工菜单'}
  const panels=box.querySelectorAll('figure')
  let current=2,mode=staged()&&hasSequence?3:0,images={}
  const lens=photoLens(box,catalog.list.rose.regions,angles,camera=>show(camera,mode))
  async function fetchImage(layer,camera){
   const item=await send('sitePhotos',{key:'rose',layer,camera})
   if(!item?.src)throw Error('未找到这一机位的照片。请保留与工坊一起交付的实测目录。')
   const image=new Image()
   image.src=item.src
   await image.decode()
   image.alt=(cameras?.[camera-1]?.name||'花廊')+' · '+titles[layer]
   return image
  }
  async function show(camera,phase){
   select.disabled=true
   lens.busy(true)
   controls.forEach(b=>b.disabled=true)
   tip.textContent='正在核对并加载这组原图…'
   try{
    const pair=pairs[phase],frames=camera===current?images:{}
    await Promise.all(pair.map(async layer=>{frames[layer]??=await fetchImage(layer,camera)}))
    if(!box.open||!modal.open||kind!=='rose')return
    // Swap the entire pair together only after both files verified and decoded.
    lens.display(camera,panels,pair.map(layer=>{
     const y=cameras?.[camera-1]?.[layer]?.median
     const text=titles[layer]+(Number.isFinite(y)?'　·　全图中位亮度 '+y:'')
     return [frames[layer],text]
    }))
    images=frames;current=camera;mode=phase
    controls.forEach((b,i)=>b.setAttribute('aria-pressed',String(i===mode)))
    tip.textContent='亮度范围 0 至 255，低于 64 计入暗部。金框只统计所选区域。'+
      (phase===4?'左图随建造套用，右图按系列分锤，在完工时套用模板皮肤。两边都没有逐件补应用。':
       phase===3?'每锤完工后选择模板皮肤，由游戏分批应用。':'补应用仅影响 DevKit 测试场景，原稿保持不变。')
   }catch(err){
    tip.textContent=err.message||'读取实测照片失败。'
   }finally{
    lens.busy(false)
    select.value=String(current);select.disabled=angles.length<2
    controls.forEach(b=>b.disabled=false)
   }
  }
  controls.forEach((b,i)=>b.onclick=()=>show(current,i))
  select.value=String(current)
  select.onchange=()=>show(+select.value,mode)
  box.querySelector('#sitePhotosClose').onclick=()=>box.close()
  box.onclose=()=>{lens.dispose();images={};box.remove()}
  document.body.append(box)
  box.showModal()
  await show(current,mode)
  return true
 }
 async function perform(b){
  if(b.dataset.pane)return tab(b.dataset.pane)
  if(b.id==='labClose')return modal.close()
  if(b.dataset.report)return send('hammerReport',{key:b.dataset.report})
  if(b.id==='labInspector')return send('hammerReport',{key:'run',job:run.id})
  if(b.id==='showExports')return send('hammerFolder',{projects:true})
  if(pending)return
  pending=true
  try{
   if(b.dataset.demo)return await openExample(b.dataset.demo)
   if(sequence()&&['labPairMode','labSeqMode','labFiveMode'].includes(b.id)){
    const next=b.id==='labSeqMode'?'nine':b.id==='labFiveMode'?'five':'pair'
    if(next===selectedSequence)return
    selectedSequence=next
    makePanel()
    tip(staged()?'分系列包保留原稿的全部构件。只在 DevKit 单机地图验证过。':'原稿按主楼、花廊分两锤，装饰箱在本机测试中会显示默认造型。')
    return
   }
   if(staged()&&b.dataset.anchor!=null){
    const step=sequence().steps[Number(b.dataset.anchor)]
    if(snapshot()!==source)throw Error('工程已变化，请重新打开面板。')
    modal.close()
    editor.locate([...new Set([step.anchor,step.parent].filter(Number.isInteger))])
    toast(step.title+' · '+step.hint)
    return
   }
   if(b.id==='labPhotos'){
    const key=kind
    if(key==='rose'&&catalog?.list?.rose?.summary?.appearanceTrial&&await rosePhotos())return
    const photos=await send('sitePhotos',{key})
    if(!modal.open||key!==kind)return
    const box=document.createElement('dialog')
    box.id='sitePhotos'
    box.innerHTML='<header><h3>'+esc(project().name)+'</h3><span class="spacer"></span>'+
     button('sitePhotosClose','关闭',X,'quiet')+'</header><div>'+
     '<figure><img alt="工坊预览"><figcaption>工坊预览 · 本机皮肤模型</figcaption></figure>'+
     '<figure><img alt="DevKit 实测"><figcaption>DevKit 实测 · '+(key==='rose'?'原版构件和装饰箱，未挂载外观模组':'原装皮肤，默认碰撞')+'</figcaption></figure></div>'+
     '<footer>这两张照片来自随附版本，视角与光照略有不同。'+(key==='rose'?'首图使用 Deluxe Dreamhouse 模组，第二张用于核对实体。':'平台和高台只存在于测试关卡。')+'</footer>'
    document.body.append(box)
    const [a,c]=box.querySelectorAll('img')
    a.src=photos.preview;c.src=photos.site
    q('sitePhotosClose').onclick=()=>box.close()
    box.onclose=()=>box.remove()
    box.showModal()
   }
   if(b.dataset.locate){
    const ids=selection[+b.dataset.locate]
    modal.close();editor.locate(ids);return
   }
   if(b.id==='labFile'){
    if(!staged())return plan.exportFile(editor.download)
    const bytes=Uint8Array.from(atob(await send('rosePackage',{compact:compact()})),s=>s.charCodeAt(0))
    if(snapshot()!==source||!staged())throw Error('工程或施工方式已变化，请重新导出。')
    return editor.download(bytes,' · '+segments()+'与对位说明.zip','application/zip')
   }
   if(b.id==='labFolder')return await send('hammerFolder',{job:run.id})
   if(b.id==='labStop'){
    await send('hammerCancel',{job:run.id});return await poll()
   }
   if(b.id==='labRun'){
    if(snapshot()!==source)throw Error('工程已变化，请重新打开面板后再验证。')
    b.disabled=true
    tip('正在留存工程并准备本机验证…')
    const {parts,fingerprint,anchors}=plan
    const ledge=!!q('labLedge')?.checked
    await send('hammerStart',{body:source,parts,fingerprint,ledge,snapTest:anchors,
     roseSequence:staged(),roseCompact:compact(),quick,dreamhouse:staged()||!!q('labDreamhouse')?.checked})
    tip('验证已启动，可回到编辑器继续工作。')
    await poll()
   }
  }finally{pending=false;status()}
 }
 modal.onclick=e=>{const b=e.target.closest('button');if(b&&!b.disabled)perform(b).catch(fail)}
 modal.addEventListener('close',()=>{seq++;if(!run?.running)clearTimeout(task)})
 trigger.onclick=()=>open().catch(fail)
 poll()
}
