import {inspectPlacement,ruleOrigin} from '../snap/diagnostics.js'
import {useTekRegion} from './tek-emission.js'

const titles={
 'bRequiresSnapping':'要求吸附','bRequireFreePrimarySnappedStructure':'要求主吸附位空闲','bIsFoundation':'可作地基','bForcePlacingOnGround':'强制落地',
 'bRequiresPlacementOnStructureFloors':'需要建筑地面','bRequiresPlacingOnWall':'需要墙面','bOnlyAllowPlacementInWater':'仅限水下',
 'bPreventPlacementInWater':'禁止水下','bIsWall':'墙体','bIsFloor':'地板','bFoundationRequiresGroundTrace':'需接地检测',
 'bOnlyFoundationIfSnappedToFoundation':'连接地基后可作支撑','MaximumFoundationSupport2DBuildDistance':'地基水平支撑参考距离',
 'bAllowSnapOntoSameLocation':'允许同位吸附','bSnapRequiresPlacementOnGround':'吸附须落地','bIsFlippable':'可翻面'
}
const kinds={tek:'泰克 · 分色与发光遮罩',metal:'金属 · 分色与表面遮罩',hex:'泰克门 · 六边形纹理',glass:'玻璃 · 材质参数',adobe:'土坯 · 分色遮罩',atlas:'表面图集',direct:'基础色贴图'}
const last=p=>p?.split('/').at(-1)||''
const pretty=v=>v===true?'是':v===false?'否':Array.isArray(v)?v.map(last).join(' / ')||'空列表':String(v)
export function inspector(ui,view,entries,i,report,support){
 const {esc,kv,note,block}=ui
 const catalog=view.data.catalog,entry=entries[i],model=view.model(entry)
 const check=inspectPlacement(catalog,entries,entry,{index:i,auditRow:report?.[i],support})
 const warn=check.state==='conflict'||check.state==='review'
 const fieldInfo=Object.entries(check.rules).sort(([a],[b])=>Number(!!titles[b])-Number(!!titles[a]))
 const summary='<p class="'+(warn?'amber':'')+'">'+esc(check.summary)+'</p>'
 const messages=check.issues.filter(x=>x.message!==check.summary).map(x=>note(x.message)).join('')
 const connection=check.parent>=0?kv('候选邻件','#'+check.parent+' · '+check.name):''
 const fields=fieldInfo.map(([key,v])=>{
   const src=ruleOrigin(catalog,entry.structure,key)
   return '<section title="'+esc(src)+'">'+(titles[key]?kv(titles[key],pretty(v)):'')+'<code>'+esc(key+' = '+JSON.stringify(v))+'</code>'+note(last(src).split('.')[0]||'未定位来源')+'</section>'
 }).join('')
 const list=fields?'<details class="proof" id="rules"><summary>蓝图字段与来源 · '+fieldInfo.length+'</summary>'+fields+'</details>':''
 if(model.startsWith('@skin/')){
  const slots=view.appearances.slots(model)
  const mapped=slots.filter(x=>x.d.kind!=='plain').length
  const body=slots.map(({mesh,d,min})=>'<section><em>'+esc(mesh)+'</em><code>'+esc(d.name)+'</code>'+
   kv('外观来源',d.kind==='plain'?'简化材质':d.map?'本机贴图':d.lit?'发光贴图':'本机材质参数')+
   kv('粗糙度 / 金属度',d.orm?'分区贴图':(d.roughMap?'贴图':d.rough)+' / '+(d.metalMap?'贴图':d.metal))+
   (d.norm||d.ao?kv('表面细节',[d.norm&&'法线',d.ao&&'环境遮蔽'].filter(Boolean).join(' · ')):'')+
   (min==null?kv('不透明度',d.alpha):kv('最小不透明度',Number(min.toFixed(4))))+'</section>').join('')
  const mat='<details id="materialSource" class="proof"><summary>皮肤材质与贴图 · '+mapped+' / '+slots.length+'</summary>'+body+
   note('显示静态预览参数。分层材质、反光和透明度为近似效果。放置条件仍按底层构件检查。')+'</details>'
  return block('放置条件',summary+connection+messages+list+mat)
 }
 const surfaces=view.surfaces.definitions(model)
 const content=surfaces.map(({path,slot,d})=>{
  if(!d)return note((slot||last(path)||'未知材质槽')+' · 素模')
  const keys=d.kind==='glass'?[['Roughness','粗糙度'],['Metallic','金属度'],['IORMax','折射率上限'],['OpacityMin','不透明度下限'],['OpacityMax','不透明度上限']]:[['EmissiveAmount','发光量'],['Roughness_Min','Roughness_Min'],['Roughness_Max','Roughness_Max'],['Metallic','金属度']]
  const values=keys.filter(([k])=>d[k]!=null).map(([k,label])=>kv(label,d[k])).join('')
  const palette=[0,1,2,3,4,5].filter(i=>d['Color'+i]).map(i=>{
   const rgb=d['Color'+i].slice(0,3).map(v=>Math.round(Math.max(0,Math.min(1,v))**(1/2.2)*255))
   return '<span title="Color'+i+' · '+d['Color'+i].join(', ')+'" style="background:rgb('+rgb.join(',')+')"></span>'
  }).join('')
  const refs=[path,...d.parent,...d.sources].map(p=>'<code title="'+esc(p)+'">'+esc(last(p))+'</code>').join('')
  return '<section><em>'+esc(kinds[d.kind])+'</em>'+values+(palette?'<div class="chan">'+palette+'</div>':'')+
    (useTekRegion(d)?note('预览以分色贴图的第 5 区限制泰克发光，保留原有金属反射。'):'')+refs+'</section>'
 }).join('')
 const mapped=surfaces.filter(x=>x.d).length
 const mat=content?'<details id="materialSource" class="proof"><summary>材质槽与贴图 · '+mapped+' / '+surfaces.length+'</summary>'+content+note('显示 DevKit 实例参数。当前明暗、反射和透光由本地渲染器近似。')+'</details>':note('占位模型，无本机贴图')
 return block('放置条件',summary+connection+messages+list+mat)
}

export function lightingPanel(view,{on,$,active,rebuild,renderPanel}) {
 const sf=view.surfaces
 function show(b){$('lookPanel').hidden=!b;active('look',b)}
 on('look',()=>show($('lookPanel').hidden));on('lookClose',()=>show(false))
 const modes=['studio','day','night']
 const sync=()=>{
   for(let p of modes)active(p,sf.preset===p)
   active('real',sf.quality);active('plain',!sf.quality)
   for(let key of ['level','glow','glass']){
    let slider=$(key+'Ev');slider.value=100*sf[key];$(key+'Val').value=slider.value+'%'
    slider.disabled=key!=='level'&&!sf.quality
   }
 }
 function resetModes(){
  view.pieceColors=false;active('pieces',false);view.wire=false;active('wire',false)
 }
 let swap=0
 function refresh(recreate=true){
  sf.lighting(sf.preset);sync()
  if(recreate)rebuild()
  renderPanel()
 }
 for(let k of modes)on(k,async()=>{
  const version=++swap
  view.motion?.finishLight()
  if(sf.preset===k)return
  if(globalThis.arkAssets?.binary&&sf.lib.skies?.[k]&&!sf.environments.has(k)){
   try{await globalThis.arkAssets.binary('sky-'+k)}
   catch(e){if(version===swap)alert(e.message);return}
   if(version!==swap)return
   await view.motion?.prepareLight(k)
   if(version!==swap)return
  }
  const recreate=k==='night'||sf.preset==='night'
  try{sf.preset=k;refresh(recreate)}
  finally{view.motion?.finishLight()}
 })
 for(const key of ['level','glow','glass'])$(key+'Ev').oninput=()=>{
   sf[key]=Number($(key+'Ev').value)/100;sync();sf.tune()
 }
 for(const key of ['real','plain'])on(key,()=>{sf.quality=key==='real';resetModes();refresh()})
 on('lookReset',()=>{
  swap++;view.motion?.finishLight();view.motion?.reset()
  Object.assign(sf,{glow:1,glass:1,level:1,quality:true,preset:'studio'});resetModes();refresh()
 })
 sync()
}
