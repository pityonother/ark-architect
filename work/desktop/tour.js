import rayViews from './white-ray.json'
const rayStops=rayViews.filter(v=>v.stop).map(v=>[v.stop,v.eye,v.aim,v.fov])
// Only cameras and temporary scenery. No landscape entries enter a blueprint.
const stops=[
 ['全景',[-7380,-5480,3820],[380,0,765],52],
 ['花廊',[-3740,25,218],[-2300,-19,352],76],
 ['正门',[-1180,-700,285],[1150,130,534],71],
 ['中殿',[1640,24,238],[3190,0,868],89],
 ['接缝',[0,240,1030],[0,0,50],51]
]
export function attachTour(api,{view,project,site,refreshStatus}){
 const by=id=>document.getElementById(id)
 const nav=document.createElement('nav')
 nav.id='roseTour';nav.className='float';nav.hidden=true;nav.ariaLabel='绯蔷宫镜头'
 const roseNav=stops.map(([name],i)=>'<button data-eye="'+i+'">'+name+'</button>').join('')+
  '<div class="sep"></div><button id="lawn" title="仅在预览中显示草坪，关闭后可检查地下结构">草坪</button>'
 const rayNav=rayStops.map(([name],i)=>'<button data-eye="'+i+'">'+name+'</button>').join('')
 nav.innerHTML=roseNav
 by('stage').append(nav)
 const legend=document.createElement('div')
 legend.id='seamLegend';legend.hidden=true
 legend.innerHTML='<b>第二锤 · 花廊</b>　相邻 300 cm　<b>第一锤 · 主楼</b>'
 by('stage').append(legend)
 view.hideLegend=()=>{legend.hidden=true}
 let active=null,original=null
 const check=()=>site()?.draw?null:project().name==='绯蔷宫 · 玫瑰花走廊'?'rose':
  project().name==='逐潮 · 云海白鳐'?'ray':null
 function lawn(on){
  if(by('grid').classList.contains('on')===on)by('grid').click()
  view.lawn(on)
  by('lawn').classList.toggle('on',on)
  by('lawn').setAttribute('aria-pressed',String(on))
 }
 function exposure(v){
  by('levelEv').value=v
  by('levelEv').dispatchEvent(new Event('input'))
 }
 function go(i){
  if(!active||check()!==active)return
  const ray=active==='ray'
  const [,eye,aim,fov]=(ray?rayStops:stops)[i]
  // Ray poses are captured at 16:9 with horizontal FOV. Keep both wings
  // visible on narrow screens and retain vertical headroom on ultrawide.
  const f=ray?Math.atan(Math.tan(fov*Math.PI/360)/Math.min(16/9,Math.max(.50,view.aspect)))*360/Math.PI:
   i===0?Math.max(41,Math.min(83,Math.atan(1.29*Math.tan(fov*Math.PI/360)/view.aspect)*360/Math.PI)):fov
  view.visit(eye,aim,f);refreshStatus()
  const t=project()
  const ok=!ray&&i===4&&t.snapOverrides?.length===2&&t.snapOverrides.every((k,j)=>{
   const e=t.entries[k]
   return e&&e.loc.x===(j?-150:150)&&!e.loc.y&&!e.loc.z&&e.structure.endsWith('.Floor_Stone_C')
  })
  view.seamMark(ok);legend.hidden=!ok
  nav.querySelectorAll('[data-eye]').forEach((b,j)=>b.classList.toggle('on',j===i))
 }
 nav.onclick=e=>{
  const b=e.target.closest('button')
  if(!b)return
  if(b.id==='lawn')lawn(!view.grass?.visible)
  else go(+b.dataset.eye)
 }
 by('grid').addEventListener('click',()=>{
  if(active&&view.grid.visible&&view.grass?.visible)lawn(false)
 })
 by('world').addEventListener('pointerdown',()=>{
  if(view.seam?.visible)view.seamMark(false)
  nav.querySelector('[data-eye].on')?.classList.remove('on')
 })
 api.syncTour=()=>{
  if(view.seam?.visible)view.seamMark(false)
  const next=check()
  if(next===active)return
  legend.hidden=true
  if(active){
   if(active==='rose'){
    view.lawn(false)
    if(view.surfaces.preset==='day')by(original.light).click()
    if(+by('levelEv').value===84)exposure(original.exposure)
   }
   if(original.grid!==by('grid').classList.contains('on'))by('grid').click()
  }
  active=next;nav.hidden=!active
  if(!active)return
  original={light:view.surfaces.preset,exposure:by('levelEv').value,grid:by('grid').classList.contains('on')}
  nav.innerHTML=active==='ray'?rayNav:roseNav
  nav.ariaLabel=active==='ray'?'云海白鳐镜头':'绯蔷宫镜头'
  if(active==='ray'){
   if(original.grid)by('grid').click()
  }else{
   by('day').click();exposure(84);lawn(true)
  }
  requestAnimationFrame(()=>{if(active===next)go(0)})
 }
 api.syncTour()
}
