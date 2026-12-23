import {gunzipSync,strFromU8} from 'fflate'
const el=id=>document.getElementById(id)
const unpack=k=>gunzipSync(Uint8Array.from(atob(el(k).textContent),c=>c.charCodeAt(0)))
const data=JSON.parse(strFromU8(unpack('data'))),entries=data.entries,bin=unpack('mesh').buffer
const views=['old','current'].map(id=>new View(el(id),data,bin))
for(const v of views){v.grid.visible=false;v.controls.enabled=false}
let whole=false,selected=false
function draw(){
 const angle=Number(el('slider').value)*Math.PI/1800
 el('value').textContent=(angle*180/Math.PI).toFixed(1)+'°'
 const v=views[0],a=v.cam
 const tgt=whole?v.bounds.getCenter(new T.Vector3()):new T.Vector3().setFromMatrixPosition(worldMatrix(entries[270]))
 const elev=whole?.485:.66
 const dir=new T.Vector3(Math.cos(elev)*Math.cos(angle),Math.sin(elev),Math.cos(elev)*Math.sin(angle))
 const d=whole?Math.max(7900,9800/v.aspect):7800
 const span=whole?0:Math.max(548,474/v.aspect)
 a.position.copy(tgt).addScaledVector(dir,d);a.lookAt(tgt)
 a.near=.5;a.far=250000;a.zoom=whole?1:2*d*Math.tan(Math.PI*a.fov/360)/span;a.updateProjectionMatrix();a.updateMatrixWorld()
 views[1].cam.copy(a)
 for(const x of views)x.draw()
}
function mark(){
 el('selected').setAttribute('aria-pressed',String(selected))
 for(const v of views)v.highlight(new Set(selected?[270]:[]))
}
function scene(all){
 whole=all
 el('single').setAttribute('aria-pressed',String(!all))
 el('building').setAttribute('aria-pressed',String(all))
 for(const v of views)v.rebuild(entries,new Set(),(e,i)=>whole||i===270)
 mark();draw()
}
el('slider').oninput=draw
el('single').onclick=()=>scene(false)
el('building').onclick=()=>scene(true)
el('selected').onclick=()=>{selected=!selected;mark()}
new ResizeObserver(()=>{for(const v of views)v.measure();draw()}).observe(el('old'))
scene(false)
