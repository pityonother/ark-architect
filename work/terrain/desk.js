import {areas,onMap,initialSite,landscape,simulated,restoreSite,unpack,presets,gps,worldCoords,dangerLabels,clamp} from './field.js'
import {profile,inspect,reasons,landingCSV,groundOptions} from './probe.js'
import {search,intensify} from './search.js'
import {readInstances} from './instances.js'
import {sceneModels,staticWorld} from './scenery.js'
import {obstaclePanel,summaryObjects,obBrief} from './obstacles.js'
import {terrainScene,mapCanvas} from './view.js'
import {assembleGTP,validLayers,layerIndices,reindex,stageZip,intRange} from './assembly.js'
import {adapt} from './adapt.js'
import {assess} from './verdict.js'
import {advicePanel,mapAdvice} from './site-ui.js'
import {crossSection} from './section-ui.js'
import {stabilityDialog} from './stability-ui.js'
import {alignmentDialog,layerControls} from './layers.js'

const fmt=(n,d=1)=>Number.isFinite(n)?n.toFixed(d):'—'
const size=n=>Number.isFinite(n)?Math.abs(n)>=100?fmt(n/100,2)+' m':fmt(n)+' cm':'—'
const input=(id,title,v,step=1)=>'<label>'+title+'<input type="number" id="'+id+'" step="'+step+'" value="'+fmt(v,3).replace(/\.?0+$/,'')+'"></label>'
const modeName={both:'两条均须通过',snap:'吸附复核',free:'独立落地'}
const mapTitle=site=>site.area==='free'?'自由地形 · '+presets[site.shape]:'创世纪 1 · '+areas[site.area]
const sources='<option value="free">自由地形模拟器</option><optgroup label="创世纪 1 · DevKit">'+Object.entries(areas).map(([key,v])=>'<option value="'+key+'">创世纪 1 · '+v+'</option>').join('')+'</optgroup>'
const textFlags=r=>r.warnings.map(k=>dangerLabels[k]+(r.flags[k]>1?' ×'+r.flags[k]:'')).join('、')
const number=(el,min,max)=>{const v=el.valueAsNumber;if(!Number.isFinite(v)||v<min||v>max)throw Error('数值需在 '+min+' 到 '+max+' 之间');return v}
const afterFrame=()=>new Promise(r=>requestAnimationFrame(()=>setTimeout(r,0)))
export class TerrainDesk{
 constructor(data,ui){
  this.data=data;this.ui=ui;this.page='site';this.site=null;this.layers=[];this.serial=0
  this.apply=this.apply.bind(this)
 }
 save(){return {site:this.site,layers:this.layers}}
 restore(raw={}){
  this.site=restoreSite(raw?.site);this.layers=validLayers(raw?.layers,this.ui().entries.length)
  this.page='site';this.step=null;this.cut=false;this.decks=false
 }
 reindex(keep){this.layers=reindex(this.layers,keep)}
 appended(n,other){
  if(!this.layers.length&&n)this.layers.push({name:'主体',role:'shell',ids:intRange(n)})
  this.layers.push({name:other.name||'叠加模板',role:'part',ids:intRange(other.entries.length,n)})
 }
 options(){return groundOptions(this.result)}
 field(site){
  if(site.area==='free')return simulated(site)
  if(this.cached?.area===site.area)return this.cached.field
  const meta=this.data.atlas.areas[site.area]
  const el=globalThis.arkAssets||document.getElementById('map-'+site.area)
  if(!meta||!el)throw Error('未包含该地图数据')
  const read=id=>{
   if(globalThis.arkAssets)return globalThis.arkAssets.read(id)
   const src=document.getElementById(id).textContent
   if(Uint8Array.fromBase64)return Uint8Array.fromBase64(src)
   const s=atob(src),v=new Uint8Array(s.length)
   for(let i=0;i<s.length;i++)v[i]=s.charCodeAt(i)
   return v
  }
  const area=site.area,scene=this.data.scenery,objects=this.data.resources
  const field=landscape({...meta,area},unpack(meta,read('map-'+area)),this.data.hazards)
  if(!this.rocks)this.rocks=sceneModels(scene,read('scenery-world'))
  field.scenery=staticWorld(scene.areas[area],read('scenery-'+area),this.rocks)
  field.instances=readInstances(objects.areas[area],read('foliage-'+area),objects.models)
  this.cached={area:site.area,field}
  return field
 }
 sync(){
  this.serial++;this.lastSiteReview=null;this.result=null;this.earth=null;this.step=null;this.isolate=null;this.obstacle=null
  const {catalog,entries}=this.ui()
  this.layers=validLayers(this.layers,entries.length)
  if(this.site){
   this.earth=this.field(this.site)
   const p=profile(catalog,entries,layerIndices(this.layers,'sunk'),layerIndices(this.layers,'base'))
   this.result=inspect(p,this.earth,this.site)
  }
  this.draw()
 }
 draw(){
  const {view,panel,$}=this.ui()
  terrainScene(view,this.result,this.earth,panel==='terrain'&&this.page==='foot',panel==='terrain'&&this.page==='clear',this.obstacle)
  const badge=$('siteBadge')
  badge.hidden=!this.site
  if(this.site){
   const r=this.result,v=assess(r),o=obBrief(r)
   const warning=v.state!=='pass'
   badge.textContent=(this.earth.meta?'PVE　':'')+mapTitle(this.site)+'　·　'+(v.state==='fail'?'地形不支持':v.title)+(o.count?' · 杂物 '+o.count+' 处':'')
   badge.classList.toggle('risk',warning)
  }
 }
 apply(patch){
  const u=this.ui(),scroll=u.$('info').scrollTop
  u.edit(()=>{this.site=patch===null?null:restoreSite({...this.site,...patch})})
  u.$('info').scrollTop=scroll
 }
 visible(i,e){
  if(this.isolate)return this.isolate.has(i)
  if(this.cut&&this.result)return e.loc.z<=this.result.profile.walk+40||this.decks&&this.result.byIndex.get(i)?.deck&&this.result.byIndex.get(i).row.base<=this.result.profile.walk+90
  return true
 }
 changePage(key){
  const u=this.ui()
  this.page=key;this.cut=false;this.isolate=null;this.obstacle=null;this.step=null;this.draw();u.rebuild();this.render();u.$('info').scrollTop=0
 }
 async switch(area){
  const u=this.ui(),serial=this.serial,request=this.request=(this.request||0)+1
  u.toast('正在读取'+(areas[area]||'模拟')+'地表…')
  await afterFrame()
  if(this.serial!==serial)return
  try{
   if(globalThis.arkAssets){
    await globalThis.arkAssets.terrain(area)
    if(this.serial!==serial||request!==this.request)return
   }
   const s={...initialSite(),area},f=this.field(s)
   if(f.meta){
    const [x,y]=f.seeds[0]
    Object.assign(s,{x,y,z:f.height(x,y)})
   }
   const p=profile(u.catalog,u.entries,layerIndices(this.layers,'sunk'),layerIndices(this.layers,'base'))
   const q=inspect(p,f,s,{auto:true})
   this.apply(q.site);u.$('info').scrollTop=0
   u.toast('已连接'+mapTitle(s)+' · 点击地图或输入坐标检查原地')
  }catch(e){u.toast(e.message)}
 }
 gtp(){
  const u=this.ui(),{modal,on,$,btn,note,row}=u
  modal('GTP HQ 3.0 · 主体与下沉地板',
   '<div class="gtpCover"><img src="'+this.data.pics[3]+'"><div><b>GTP HQ 3.0</b><br>Gingarella · Wikily #452<br>主体 1,987 件<br>下沉区 3 × 4 地基</div></div>'+
   note('载入两份原作的组合副本。先将 12 块地板旋转 90°，再放入主体侧面的开口。两份原文件没有共同的垂直标尺，60 cm 是可调整的起点。')+
   input('dropValue','下沉深度（cm）',60)+
   '<label>试验场地<select id="caseName"><option value="clear">沼泽 · 原结构可用 92°</option><option value="near">沼泽 · 首轮候选 270°</option><option value="best">沼泽 · 平整优先 135°</option><option value="west">沼泽 · 需换板补柱 0°</option><option value="split">沼泽 · 西移 20 m，保持 270°</option><option value="rough">沼泽 · 多柱底座试验</option><option value="free">模拟平地</option>'+(this.site?'<option value="same">沿用当前选定的落点与高度</option>':'')+'</select></label>'+
   note('载入后点地图或输入坐标即可检查自己的位置。保留 12 块下沉地板，坐标只写入工坊工程。')+
   row(btn('loadGTP','打开组合工程','primary whole')))
  if(this.site)$('caseName').value='same'
  on('loadGTP',async()=>{
   const control=$('loadGTP'),ticket=this.gtpTicket=(this.gtpTicket||0)+1
   const finish=u.view.surfaces.track(),fields=[$('caseName'),$('dropValue'),control]
   try{
    const depth=number($('dropValue'),1,270)
    if(globalThis.arkAssets){
     for(const field of fields)field.disabled=true
     control.textContent='正在读取选定地形…'
     await globalThis.arkAssets.warm(['sample-3','sample-4'])
     if(!control.isConnected||!$('dialog').open||ticket!==this.gtpTicket)return
    }
    const {t,layers}=assembleGTP(this.data.examples[3],this.data.examples[4],depth)
    const key=$('caseName').value,at=this.data.cases[key]
    let s=key==='same'?this.site:key==='free'?initialSite():{...initialSite(),...at}
    if(globalThis.arkAssets){
     await globalThis.arkAssets.prepare(t,{site:s})
     if(!control.isConnected||!$('dialog').open||ticket!==this.gtpTicket)return
    }
    if(key!=='same'&&(key!=='clear'||depth!==60))s=inspect(profile(u.catalog,t.entries,layers[1].ids),this.field(s),s,{auto:true}).site
    u.load(t,3,[],true,{site:s,layers})
    u.setPanel('terrain');u.fit('iso')
   }catch(e){alert(e.message)}
   finally{
    finish()
    if(control.isConnected){
     for(const field of fields)field.disabled=false
     control.textContent='打开组合工程'
    }
   }
  })
 }
 render(){
  const u=this.ui(),{$,on,html,block,btn,row,kv,note,esc}=u
  const site=this.site,r=this.result,p=r?.profile
  if(this.page==='clear'&&!this.earth?.instances)this.page='site'
  const top='<div class="geoNav">'+[['site','选址'],['foot','底部'],...(this.earth?.instances?[["clear","清障"]]:[]),['stage','分段']].map(([key,title])=>btn('geo-'+key,title,this.page===key?'on':'')).join('')+'</div>'
  let body=''
  if(this.page==='stage')body=layerControls(this)
  else if(this.page==='clear')body=obstaclePanel(this)
  else if(!site){
   body=block('PvE · 选择场地','<select class="fullSelect" id="area">'+sources+'</select>'+btn('enableSite','载入地形','primary whole')+
    note('载入后点地图或输入坐标，查看地形是否支持、原地改法与清障清单。创世纪 1 仅考虑 PvE 地表。'))+
    block('GTP HQ 3.0','<button class="gtpCard" id="gtp"><img src="'+this.data.pics[3]+'"><span>载入 GTP 和下沉地板　↗</span></button>'+
    note('保留下沉地板。可载入沼泽示例，再改成自己选的坐标。'))+
    block('离线覆盖',kv('地图','Genesis_WP')+kv('碰撞组件','4,024')+kv('采样间距','1 m')+note('地图只用于预览、选址与推演。导出的模板锤 JSON 仍是局部坐标。'))
  }else if(this.page==='foot')body=this.bottom()
  else{
   const real=!!this.earth.meta,co=real?gps(this.data.atlas.gps,site.x,site.y):null
   body=block('',row('<select id="area" class="fullSelect">'+sources+'</select>'+btn('stopSite','关闭'))+
    '<button id="openMap" class="mapBox" title="点击地图选址"><canvas width="600" height="254" id="smallMap"></canvas><span>'+(real?'点地图选址':'雕刻地形')+'　↗</span></button>'+
    row(btn('pose',real?'输入坐标 / 朝向':'位置与水位')+btn('cross','底部剖面'))+
    advicePanel(this))+
    (!real?this.freeControls():'')+
    block('当前落点 · 厘米',kv('世界 X / Y',fmt(site.x,0)+' / '+fmt(site.y,0))+kv('世界 Z / 偏航',fmt(site.z,1)+' / '+fmt(site.yaw,1)+'°')+
      kv('底部高差',size(r.spread))+
      (real?kv('纬 / 经估算',fmt(co[0],3)+' / '+fmt(co[1],3)):'')+
      (this.earth.mini?kv('小地图左 / 上',onMap(this.earth.mini,site.x,site.y).map(n=>fmt(n*100,2)+'%').join(' / ')):'')+
      row(btn('gtp','GTP 双模板')+btn('drawToggle',site.draw?'隐藏地表':'显示地表')))+
    block('更多工具',row(btn('relevel','建议高度')+btn('adapt','自定义底座'))+
      row(btn('robust','容差与微调')+btn('searchSite','自动选址'))+
      note('落点与朝向保存在工程里。模板锤 JSON 使用局部坐标。'))
  }
  html('info',top+'<div class="geoPanel">'+body+'</div>')
  for(const k of ['site','foot','clear','stage'])if($('geo-'+k))on('geo-'+k,()=>this.changePage(k))
  if(this.page==='stage'){layerControls(this,true);return}
  if(this.page==='clear'){obstaclePanel(this,true);return}
  if($('seeObstacles'))on('seeObstacles',()=>this.changePage('clear'))
  if($('gtp'))on('gtp',()=>this.gtp())
  if(!site){
   $('area').value='Bog'
   on('enableSite',()=>this.switch($('area').value));return
  }
  if($('area')){
   $('area').value=site.area;$('area').onchange=e=>this.switch(e.target.value)
  }
  if($('adapt'))on('adapt',()=>this.foundation())
  if($('cross'))on('cross',()=>crossSection(this,[...u.selected][0]))
  if($('robust'))on('robust',()=>stabilityDialog(this))
  if($('smallMap')){
   const pick=mapCanvas($('smallMap'),this.earth,r,{detail:this.page==='foot'})
   if(this.page==='site')on('openMap',()=>this.map())
   else $('smallMap').onclick=e=>{
    const {local:[x,y]}=pick(e)
    const q=[...r.tested].filter(p=>!p.deck).sort((a,b)=>Math.hypot(x-a.row.x,y-a.row.y)-Math.hypot(x-b.row.x,y-b.row.y))[0]
    if(q&&Math.hypot(x-q.row.x,y-q.row.y)<250)u.choose([q.row.i],true)
   }
  }
  if(this.page==='foot'){this.bindFoot();return}
  advicePanel(this,true)
  on('stopSite',()=>{this.apply(null);$('info').scrollTop=0})
  on('drawToggle',()=>this.apply({draw:!site.draw}))
  on('pose',()=>this.pose())
  on('searchSite',()=>this.searchDialog())
  on('relevel',()=>{
   if(!r.n)return u.toast('该位置缺少可用地表')
   this.apply({z:r.goal});u.toast(r.conflict?'整体高度已调整，仍有局部高差待处理':'已采用建议高度')
  })
  if(!this.earth.meta)this.freeControls(true)
 }
 freeControls(bind=false){
  const u=this.ui(),{block,row,btn,on,$}=u,s=this.site
  if(!bind)return block('自由地形','<select class="fullSelect" id="landShape">'+Object.entries(presets).map(([k,n])=>'<option value="'+k+'">'+n+'</option>').join('')+'</select>'+
   '<div class="geoFields">'+input('slopeX','X 坡度 %',s.sx)+input('slopeY','Y 坡度 %',s.sy)+input('heightAmp','起伏 cm',s.amplitude,10)+input('landScale','跨度 cm',s.scale,100)+'</div>'+
   row(btn('updateFree','应用参数')+btn('brush','地形画笔')))
  $('landShape').value=s.shape
  $('landShape').onchange=e=>{
   const shape=e.target.value
   const preset={flat:[0,0,0],slope:[5,1,0],ridge:[0,0,150],ravine:[0,0,320],edge:[0,0,450],terrace:[0,0,150]}[shape]
   this.apply({shape,sx:preset[0],sy:preset[1],amplitude:preset[2]})
  }
  on('updateFree',()=>{
   try{this.apply({sx:number($('slopeX'),-200,200),sy:number($('slopeY'),-200,200),amplitude:number($('heightAmp'),-5000,5000),scale:number($('landScale'),100,50000)})}
   catch(e){u.toast(e.message)}
  })
  on('brush',()=>this.map())
 }
 pose(){
  const s=this.site,{modal,row,note,btn,on,$,close}=this.ui()
  const real=!!this.earth.meta,cal=this.data.atlas.gps,coord=gps(cal,s.x,s.y)
  modal('位置与朝向 · '+mapTitle(s),
   note('设定模板局部原点在场地中的位置，XYZ 使用厘米。正偏航将 +X 旋向 +Y。')+
   '<div class="geoFields">'+input('landX','世界 X',s.x,100)+input('landY','世界 Y',s.y,100)+input('landZ','世界 Z',s.z,5)+input('landYaw','偏航 °',s.yaw,15)+'</div>'+
   (real?'<details class="proof"><summary>从地图经纬度估算落点</summary><div class="geoFields">'+input('gpsLat','纬度',coord[0],.001)+input('gpsLon','经度',coord[1],.001)+'</div>'+btn('fromGps','换算到 X / Y')+note('按 Genesis_WP 原点和缩放换算。游戏可能对生态区单独映射，精确复现请用世界坐标。')+'</details>':
    row('<label><input type="checkbox" id="useWater" '+(Number.isFinite(s.water)?'checked':'')+'>加入水面</label>'+input('waterZ','水面 Z',s.water??0)))+
   '<label>地基判断<select id="groundMode">'+Object.entries(modeName).map(([k,v])=>'<option value="'+k+'" '+(s.mode===k?'selected':'')+'>'+v+'</option>').join('')+'</select></label>'+
   input('clearance','保留余量 cm',s.margin)+note('余量用于选址和净空建议。两条均须通过是保守选址策略，游戏会根据吸附状态等条件选择相应判断。')+
   '<div class="note mapOutcome" id="poseVerdict"></div>'+row(btn('poseAuto','用建议高度检查','primary')+btn('poseSet','按填写的 Z 检查')))
  if(real)on('fromGps',()=>{
   try{
    const [x,y]=worldCoords(cal,number($('gpsLat'),0,100),number($('gpsLon'),0,100))
    $('landX').value=x.toFixed(2);$('landY').value=y.toFixed(2);showPose()
   }catch(e){alert(e.message)}
  })
  const readPose=auto=>{
    const v={...s,mode:$('groundMode').value,x:number($('landX'),-5000000,5000000),y:number($('landY'),-5000000,5000000),z:number($('landZ'),-5000000,5000000),yaw:number($('landYaw'),-3600,3600),margin:number($('clearance'),0,90)}
    if(!real)v.water=$('useWater').checked?number($('waterZ'),-5000000,5000000):null
    return inspect(this.result.profile,this.field(v),v,{auto})
  }
  const status=$('poseVerdict')
  let timer
  function showPose(){
   if(!status.isConnected)return
   try{
    const r=readPose(false),a=readPose(true)
    status.className='note mapOutcome '+assess(r).state
    status.textContent='填写高度　'+mapAdvice(r)+(r.n&&!r.missing?'\n建议 Z '+fmt(a.site.z)+' cm　·　'+assess(a).title:'')
   }catch(e){status.textContent=e.message}
  }
  showPose()
  for(const k of ['landX','landY','landZ','landYaw','groundMode','clearance','useWater','waterZ'])if($(k))$(k).oninput=()=>{clearTimeout(timer);timer=setTimeout(showPose,130)}
  const commit=auto=>{
   try{
    clearTimeout(timer)
    const r=readPose(auto)
    if(auto&&(!r.n||r.missing))throw Error('该处缺少地表或支点，无法推荐高度。可按填写的 Z 检查。')
    close();this.apply(r.site);$('info').scrollTop=0
   }catch(e){alert(e.message)}
  }
  on('poseSet',()=>commit(false));on('poseAuto',()=>commit(true))
 }
 map(){
  const {modal,note,row,btn,on,$,close}=this.ui(),real=!!this.earth.meta
  const ref=this.earth.mini
  let patch={...this.site,strokes:[...this.site.strokes]}
  const p=this.result.profile
  modal(real?mapTitle(patch)+' · 地形总览':'地形画笔 · 局部高程',
   (real?'<div class="row geoMapTools">'+btn('mapRelief','地形','on')+(ref?.image?btn('mapPhoto','DevKit 小地图'):'')+btn('mapRisks','PVE 区域')+'<span class="spacer"></span>'+btn('mapLess','−')+btn('mapOrigin','全区')+btn('mapMore','＋')+'</div>':'')+
   '<div class="geoMapWrap"><canvas id="surveyMap" width="972" height="596"></canvas><output id="landRead"></output></div>'+
   (real?note('点选位置，滚轮缩放。保留朝向，按地形建议整栋高度。点「检查这个位置」看改法和杂物。PvE 图层的金线标出任务边界。'):
    '<div class="geoFields">'+input('radiusBrush','半径 cm',500,50)+input('dzBrush','抬升 cm',100,10)+'</div>'+
    row(btn('lower','改为下挖')+btn('retouch','撤回一笔')+btn('erase','清除画笔'))+
    note('在图上点击或拖动，右键反向操作。支持 300 个笔触。保存工程会保留笔触。'))+
   '<div id="patchStatus" class="note"></div>'+row(btn('commitMap',real?'检查这个位置':'应用地形','primary')+btn('commitAndSearch',real?'附近备选':'应用并建议高度')))
  const canvas=$('surveyMap')
  let pick,dragging=false,latest,lastPoint,frame,zoom=1,focus=null,showMap=false,risks=false,moved=false,invalid=false
  const img=ref?.image?new Image():null
  const paint=()=>{
   frame=null
   if(!canvas.isConnected||!$('dialog').open)return
   const f=this.field(patch)
   const r=inspect(p,f,patch,{auto:real&&moved})
   pick=mapCanvas(canvas,f,r,{wide:real,detail:!real,zoom,focus,mini:showMap?img:null,risks})
   $('patchStatus').className='note mapOutcome '+assess(r).state
   $('patchStatus').textContent=mapAdvice(r)+'　·　'+(real?'XY '+fmt(patch.x,0)+' / '+fmt(patch.y,0):patch.strokes.length+' 笔')+'　·　高差 '+size(r.spread)+(risks&&r.marker?'　·　与任务标记相距 '+size(r.marker.distance):'')
   if(invalid){$('patchStatus').className='note mapOutcome unknown';$('patchStatus').textContent='此处没有可用的地表数据，无法判断。请重新点选覆盖区。'}
   latest=r
  }
  paint()
  if(real){
   const redraw=()=>{if(!frame)frame=requestAnimationFrame(paint)}
   const change=(n,pt)=>{
    const next=clamp(n,1,64)
    if(next===1)focus=null
    else if(pt)focus=[pt.x-(pt.x-pt.center[0])*zoom/next,pt.y-(pt.y-pt.center[1])*zoom/next]
    else focus=[patch.x,patch.y]
    zoom=next;redraw()
   }
   if(img){
    img.onload=()=>{if(showMap&&canvas.isConnected)redraw()};img.src=ref.image
    const style=state=>{
     showMap=state;$('mapRelief').classList.toggle('on',!state);$('mapPhoto').classList.toggle('on',state);redraw()
    }
    on('mapRelief',()=>style(false));on('mapPhoto',()=>style(true))
   }
   on('mapMore',()=>change(zoom*2));on('mapLess',()=>change(zoom/2))
   on('mapOrigin',()=>change(1))
   on('mapRisks',()=>{risks=!risks;$('mapRisks').classList.toggle('on',risks);redraw()})
   canvas.onwheel=e=>{e.preventDefault();change(zoom*(e.deltaY<0?2:.5),pick(e))}
  }
  const write=e=>{
   const q=pick(e)
   if(real){
    if(!Number.isFinite(q.z)){invalid=true;$('commitMap').disabled=$('commitAndSearch').disabled=true;$('patchStatus').className='note mapOutcome unknown';$('patchStatus').textContent='此处没有可用的地表数据，无法判断。请重新点选覆盖区。';return}
    moved=true;invalid=false
    $('commitMap').disabled=$('commitAndSearch').disabled=false
    patch.x=q.x;patch.y=q.y;patch.z=q.z
   }else{
    if(patch.strokes.length>=300)return
    const radius=clamp($('radiusBrush').valueAsNumber||500,40,10000)
    if(lastPoint&&Math.hypot(q.x-lastPoint.x,q.y-lastPoint.y)<radius*.31)return
    const h=clamp($('dzBrush').valueAsNumber||0,-5000,5000)*(e.buttons===2?-1:1)
    if(!h)return
    patch.strokes.push([q.x,q.y,radius,h]);lastPoint=q
   }
   if(!frame)frame=requestAnimationFrame(paint)
  }
  canvas.oncontextmenu=e=>e.preventDefault()
  canvas.onpointerdown=e=>{dragging=true;lastPoint=null;canvas.setPointerCapture(e.pointerId);write(e)}
  canvas.onpointerup=canvas.onpointercancel=()=>{dragging=false}
  canvas.onpointermove=e=>{
   const v=pick(e)
   $('landRead').textContent='X '+fmt(v.x,0)+'  Y '+fmt(v.y,0)+'  Z '+fmt(v.z)+(Number.isFinite(v.water)&&v.z<v.water?'　水深 '+size(v.water-v.z):'')
   if(dragging&&!real)write(e)
  }
  if(!real){
   on('lower',()=>{$('dzBrush').value=-$('dzBrush').valueAsNumber;$('lower').textContent=$('dzBrush').valueAsNumber<0?'改为抬升':'改为下挖'})
   on('retouch',()=>{patch.strokes.pop();paint()});on('erase',()=>{patch.strokes=[];paint()})
  }
  function stable(){if(frame){cancelAnimationFrame(frame);paint()}}
  on('commitMap',()=>{stable();if(invalid)return;close();this.apply(real?latest.site:patch);$('info').scrollTop=0})
  on('commitAndSearch',()=>{stable();close();this.apply(real?latest.site:{...patch,z:latest.goal});if(real)this.searchDialog(false)})
 }
 searchDialog(whole=true){
  const {modal,row,note,btn,on,$}=this.ui(),real=!!this.earth.meta
  modal('自动落点搜索 · '+mapTitle(this.site),
   '<label>搜索范围<select id="scope">'+(real?'<option value="all">全区候选</option><option value="deep">全区 + 三轮精搜</option>':'')+'<option value="near">当前位置附近</option></select></label>'+
   (real?'<label>选址偏好<select id="sitePriority"><option value="clear">PVE · 兼顾清障与高度余量</option><option value="level">平整度优先 · 保留清障提示</option></select></label>':'')+
   input('radius','附近半径（米）',80,10)+
   '<label>朝向<select id="yawSteps"><option value="45">每 45° 初筛，再精调</option><option value="90">每 90° 初筛，再精调</option><option value="15">每 15° 初筛，再精调</option><option value="0">固定当前朝向</option></select></label>'+
   note('按地基中心、底部轮廓、下沉区、低层楼板和区域风险排序。附近搜索以当前落点为圆心。'+(real?'全区使用预筛候选，避开已收录的 PVE 限制及非地表范围。精搜会复筛全区，再搜 15 米与 4 米邻域。兼顾清障时，还会在 10 米内复核岸线和下沉区。':''))+
   row(btn('searchNow','开始搜索','primary whole'))+'<div id="searchProgress"></div><div id="landingResults"></div>')
  if(!whole||!real)$('scope').value='near'
  $('scope').onchange=()=>{$('radius').disabled=$('scope').value!=='near'}
  $('scope').onchange()
  on('searchNow',()=>this.doSearch())
 }
 async doSearch(){
  const u=this.ui(),{on,$,html,close,esc}=u
  const serial=this.serial,here=$('searchProgress')
  const stale=()=>serial!==this.serial||!$('dialog').open||here!==$('searchProgress')
  const scope=$('scope').value,region=scope!=='near',yawStep=+$('yawSteps').value,clear=$('sitePriority')?.value==='clear'
  const progress=(s,i,n)=>{if(!stale())here.textContent=s+'　'+i+' / '+n}
  const controls=['scope','yawSteps','radius','searchNow','sitePriority'].map($).filter(Boolean)
  html('landingResults','')
  try{
   const radius=region?6500:number($('radius'),1,2000)*100
   for(const el of controls)el.disabled=true
   const d=await search(this.result.profile,this.earth,this.site,{region,radius,yawStep,clear,progress,stale})
   if(!d||stale())return
   let detail=''
   if(d.results.length&&scope==='deep'){
    const first=d.results[0],deep=await intensify(this.result.profile,this.earth,first,{yawStep,clear,progress,stale})
    if(!deep||stale())return
    d.runs+=deep.runs;d.fine+=deep.fine;d.eliminated+=deep.eliminated
    d.results=[deep.best,...d.results.filter(q=>Math.hypot(deep.best.site.x-q.site.x,deep.best.site.y-q.site.y)>25)].slice(0,5)
    detail=(deep.protectedSite?'已核对 81 组偏差与场景。':clear?'未找到同时通过岸线与场景复核的精调点。':'')+'首选点高差 '+[first,...deep.steps.map(k=>k.best)].map(q=>size(q.spread)).join(' → ')+'。'
   }
   here.textContent=detail+d.runs+' 个初筛姿态 · '+d.fine+' 次完整检查'+(d.eliminated?' · 排除 '+d.eliminated+' 次区域风险':'')+(d.results.length?'':' · 未找到有完整覆盖的地表候选')
   html('landingResults',d.results.map((r,i)=>'<button id="landing'+i+'" class="landRow"><span class="geoNum">'+(i+1)+'</span><span><b>高差 '+size(r.spread)+'　·　'+r.failures.length+' 件风险</b><br><samp>'+fmt(r.site.x,0)+' / '+fmt(r.site.y,0)+'　'+fmt(r.site.yaw,1)+'°</samp>'+(r.instances?'<br><small>'+summaryObjects(r)+'</small>':'')+'<br><small class="'+(r.warnings.length?'amber':'')+'">'+esc(textFlags(r)||'未检出已收录的区域风险')+'</small></span><span class="spacer"></span><em>应用 ↗</em></button>').join(''))
   d.results.forEach((r,i)=>on('landing'+i,()=>{close();this.apply(r.site);$('info').scrollTop=0;u.toast('应用候选 '+(i+1)+' · 仅调整场地坐标')}))
  }catch(e){if(!stale())here.textContent=e.message}
  finally{if(!stale()){for(const el of controls)el.disabled=false;$('scope').onchange()}}
 }
 bottom(){
  const {row,kv,note,btn,block,issue}=this.ui(),r=this.result,p=r.profile
  const missing=r.missing>0
  const marks=r.failures.map(q=>issue(q.row.i,reasons[q.state]+(q.state==='gap'?' '+size(q.gap):''))).join('')
  const posts=p.feet.filter(q=>r.grounded[q.i]).length
  const other=r.attention.filter(q=>q.state==='margin')
  const h=r.n&&Number.isFinite(r.hi)&&Number.isFinite(r.lo)
  return block('底部分析 · '+mapTitle(this.site),
   '<canvas width="560" height="395" id="smallMap"></canvas><div class="geoLegend"><span>地基</span><span>下沉区</span><span>风险</span></div>'+
   row(btn('cut',this.cut?'恢复全楼':'仅看底部',this.cut?'on':'')+(this.cut&&p.decks.length?btn('toggleDeck',this.decks?'仅看支点':'含贴地板',this.decks?'on':''):'')+btn('marks',this.site.markers?'隐藏探针':'显示探针'))+
   row(btn('cross','底部剖面')+btn('robust','容差与微调'))+
   kv('地基通过',r.valid.length+' / '+p.roots.length)+
   (p.protect.size?kv('保留下沉区',r.sunk+' / '+p.protect.size):'')+
   kv('底柱中心命中',posts+' / '+p.feet.length)+(p.footings.length?kv('需接地柱脚',p.footings.filter(a=>r.grounded[a.i]).length+' / '+p.footings.length):'')+kv('低层楼板',r.decks.length+' 件')+
   kv('高度范围',fmt(r.min)+' ～ '+fmt(r.max))+
   (h?kv(r.lo>r.hi?'高度条件相差':missing?'已覆盖点 Z 范围':'整体 Z 建议范围',r.lo>r.hi?size(r.conflict):fmt(r.lo)+' ～ '+fmt(r.hi)):'')+
   (h?kv('限制下 / 上界','#'+r.hintLo+' / #'+r.hintHi):'')+
   (this.earth.waterAt?kv('中心下方有水',r.wet.length+' 处')+kv('轮廓边缘涉水',r.shore.length+' 处')+kv('行走面低于水面',r.flooded.length+' 件'):'')+
   kv('当前余量设置',this.site.margin+' cm')+kv('地基判断',modeName[this.site.mode])+ 
   (missing?'<p class="amber">含 '+r.missing+' 处空洞或覆盖缺失，无法确认整栋。</p>':'')+
   btn('adapt','生成支撑及适配底座','whole primary'))+
   (this.earth.meta?block('PVE 地表复核',kv('区域初筛',r.excluded.length?'已排除推荐':'未命中排除区')+
    kv('区域内构件原点',r.zoneHits.size+' 件')+
    (r.marker?kv('建筑外框距任务标记',size(r.marker.distance))+kv('模板原点距任务标记',size(r.marker.origin)):'')+
    (r.excluded.length?'<div class="geoWarn">'+r.excluded.map(k=>dangerLabels[k]).join('、')+'</div>':'')+
    (r.zoneHits.size?'<div class="risklist">'+[...r.zoneHits].slice(0,100).map(([i,hits])=>issue(i,[...hits].map(k=>dangerLabels[k]).join(' / '))).join('')+'</div>':'')+
    note('自动选址避开已识别的限制体与任务标记投影。标记只作预筛，区域内构件按三维凸体另计。现场遮挡和服务器设置仍需确认。')):'')+
   (r.compared.length?block('DevKit 高度路径',
    kv('吸附复核',r.compared.filter(q=>q.snapped).length+' / '+r.compared.length)+
    kv('独立落地',r.compared.filter(q=>q.independent).length+' / '+r.compared.length)+
    kv('两条均未命中',r.bothFailed.length+' 件')+
    (r.split.length?'<details class="proof"><summary>结果不同 · '+r.split.length+'</summary><div class="risklist">'+r.split.map(q=>issue(q.row.i,q.snapped?'仅吸附命中':'仅独立命中')).join('')+'</div></details>':'')+
    note('两条路径分别取地基中心范围、地表命中点加放置偏移。实际分支取决于放置状态。点击原件可查看区间。')+btn('adjustMode','调整高度与判断','whole')):'')+
   block('需处理 · '+r.failures.length,(marks?'<div class="risklist">'+marks+'</div>':note(p.anchors.length?'当前地基及低层楼板没有检测到硬性高度冲突。':'未找到地基或底柱，无法判定落地。'))+
    (other.length?'<details class="proof"><summary>余量偏小 · '+other.length+'</summary><div class="risklist">'+other.map(q=>issue(q.row.i,reasons[q.state])).join('')+'</div></details>':'')+
    (r.terrainHits.length?'<details class="proof"><summary>其他构件埋入提示 · '+r.terrainHits.length+'</summary><div class="risklist">'+r.terrainHits.map(q=>issue(q.i,size(q.depth))).join('')+'</div></details>':'')+
    note('底柱中有的依靠地基或吸附链支撑。未命中地面不会自动判为施工失败。'))+
   block('下一步',row(btn('groundCsv','导出检测表')+btn('toBatch','施工推演'))+
    note('图中点击地基可查看单件。检测表区分中心射线和额外的轮廓、净空检查。'))
 }
 bindFoot(){
  const u=this.ui(),{on,$,download}=u
  if($('toggleDeck'))on('toggleDeck',()=>{this.decks=!this.decks;u.rebuild();this.render()})
  if($('adjustMode'))on('adjustMode',()=>this.pose())
  on('cut',()=>{this.cut=!this.cut;u.rebuild();this.render();u.fit(this.cut?'top':'iso')})
  on('marks',()=>this.apply({markers:!this.site.markers}))
  on('groundCsv',()=>download(landingCSV(this.result,this.data.atlas.gps),'-地面检测.csv','text/csv'))
  on('toBatch',()=>u.setPanel('plan'))
  $('info').querySelectorAll('[data-index]').forEach(b=>b.onclick=()=>u.choose([+b.dataset.index],true))
 }
 foundation(){
  const u=this.ui(),{modal,on,$,note,row,btn,kv,esc}=u
  const r=this.result
  if(r.flags.subsurface)return u.toast('非地表区域不参与 PVE 底座计算')
  const gaps=r.failures.filter(q=>q.state==='gap'&&q.row.kind==='root'&&!q.row.protected)
  modal('生成支撑与底座',
   (r.excluded.length?'<p class="amber">场地有 PVE 区域提示。底座只处理高度，不能解决禁建或场地限制。</p>':'')+
   note('优先在已有底柱下延伸标准柱段。对于悬空地基，可改用同材质楼板和柱脚，让原有行走面保持在同一高度。')+
   '<label><input type="checkbox" id="swapBase" '+(gaps.length?'checked':'')+'>允许替换悬空地基 · '+gaps.length+' 件候选</label>'+
   '<label><input type="checkbox" id="morePillars">为远离地基的低层楼板补柱</label>'+
   input('maxSegments','每个柱位最多段数',10)+
   note('按 DevKit 吸附点向下寻找落点，再从柱脚向上复核吸附。保留下沉区及锁定件。已埋入和缺失地表的位置需重新选址。')+
   row(btn('trialBase','计算方案','primary whole'))+'<div id="baseStats"></div>')
  for(const k of ['swapBase','morePillars','maxSegments'])$(k).oninput=()=>{$('baseStats').innerHTML=''}
  on('trialBase',()=>{
   try{
    const d=adapt(u.catalog,u.t,this.layers,this.earth,this.site,{replace:$('swapBase').checked,extra:$('morePillars').checked,locked:u.locked,maxSegments:Math.trunc(number($('maxSegments'),1,30))})
    const total=d.t.entries.length
    $('baseStats').innerHTML='<div class="note">'+kv('底部风险',d.before.failures.length+' → '+d.after.failures.length)+
     kv('等高换板',d.changes.length+' 件')+kv('新增支撑',d.added.length+' 件 · '+d.piles.length+' 处')+
     kv('保护下沉地板',d.before.profile.protect.size+' 件')+kv('施工模板合计',total+' 件')+
     (d.changes.length?'<details><summary>查看换板位置</summary><p>'+d.changes.map(q=>'#'+q.i+'　Z '+(q.delta>=0?'+':'')+fmt(q.delta)).join(' · ')+'</p></details>':'')+
     (d.left.length?'<details><summary>跳过 '+d.left.length+' 处</summary><p>'+d.left.slice(0,50).map(([i,v])=>'#'+i+' '+esc(v)).join('<br>')+'</p></details>':'')+'</div>'+
     (total>2000?'<p class="amber">超过 2,000 件，请在「分段」导出多份 JSON。</p>':'')+
     (d.added.length?note('应用后可以撤销。请重新运行施工推演，复核支撑和碰撞。')+btn('applyBase','应用到当前工程','primary whole'):note('当前没有可生成的支撑。可以调整场地高度，或尝试搜索其他位置。'))
    if($('applyBase'))on('applyBase',()=>{
     u.close();this.cut=false;this.page='foot'
     u.edit(()=>{u.replace(d.t);this.layers=d.layers})
     u.fit('iso');u.toast('已新增 '+d.added.length+' 件支撑，可进入分段查看')
    })
   }catch(e){$('baseStats').textContent=e.message}
  })
 }
 details(i){
  const q=this.result?.byIndex.get(i)
  if(!q)return ''
  const {block,kv,btn,note}=this.ui()
  const rowControls=b=>this.ui().row(b('cutFocus','查看此件剖面')+b('toFoot','返回底部'))
  return block('当前场地 · '+reasons[q.state],kv('世界地表 Z',fmt(q.h))+
   kv('地面相对原点',size(q.delta))+
   (Number.isFinite(q.water)?kv('水面 Z · 中心',fmt(q.water))+kv('顶面高出水面',size(q.dry)):'')+
   (!q.deck?kv('当前中心区间',q.minHit+' ～ +'+q.maxHit+' cm')+kv('中心命中',q.native?'是':'否')+
    (q.row.rule.compare?kv('吸附 · '+(q.snapped?'命中':'未命中'),-q.row.down+' ～ +'+q.row.up+' cm')+kv('独立 · '+(q.independent?'命中':'未命中'),q.row.rule.min+' ～ +'+q.row.rule.max+' cm'):'')+
    (q.isPost?kv('落下后扩展检测',q.finalWorld?'区间内':'区间外'):''):'')+
   kv(q.deck?'板底净空':'顶面最低净空',size(q.head))+
   (q.row.protected?note('GTP 下沉区，自动生成底座时保留。'):'')+rowControls(btn))
 }
 placeGround(part,mode,view){
  if(!this.site?.draw||!view.groundMesh||mode!=='ark')return
  const cls=this.data.catalog.classes[part],rules=cls?.rules
  if(!rules?.bIsFoundation||(!cls.tag?.startsWith('Floor_')&&!rules.bOnlyFoundationIfSnappedToFoundation))return
  const hit=view.ray.intersectObject(view.groundMesh,false)[0]
  if(!hit)return null
  return {x:hit.point.x,y:hit.point.z,z:hit.point.y}
 }
 placeCheck(entry,auto){
  if(!this.site)return null
  const catalog=this.data.catalog
  if(!catalog.classes[entry.structure]?.rules?.bIsFoundation)return null
  const p=profile(catalog,[entry])
  if(!p.anchors.length)return null
  const q=inspect(p,this.earth,this.site,{auto,hazards:false})
  if(auto&&q.n)entry.loc.z+=q.goal-this.site.z
  if(!q.n)return {warn:true,label:'此处缺少地表数据'}
  const hit=q.byIndex.get(0)
  return {warn:!!q.failures.length||!!q.split.length||!!q.attention.length,
   label:(auto?'贴合地表 · ':'地面 · ')+reasons[hit.state]+(q.split.length?'，两路径有差异':'')+'　净空 '+size(hit.head)}
 }
 crossFocus(i){crossSection(this,i)}
}

