import {View} from '../src/view.js'
import {Appearances} from '../skins/render.js'
import {gunzipSync,strFromU8} from 'fflate'

const el=k=>document.getElementById(k),text=k=>el('res-'+k).textContent
const read=k=>Uint8Array.fromBase64?Uint8Array.fromBase64(text(k)):Uint8Array.from(atob(text(k)),c=>c.charCodeAt(0))
const decode=k=>gunzipSync(read(k))
const url=k=>'data:image/webp;base64,'+text(k)
try{
 globalThis.arkAssets={decode,url,read}
 const {name,entries,data,cat,preset,direction}=JSON.parse(strFromU8(decode('scene')))
 for(const v of document.querySelectorAll('[id^="res-surface-"]')){
  const id=v.id.slice('res-surface-'.length)
  data.materials.maps[id]=url('surface-'+id)
 }
 const view=new View(el('world'),data,null)
 const skins=new Appearances(view)
 skins.index={cat,looks:cat.looks}
 view.appearances=skins;view.model=e=>e.model
 if(preset!=='studio')view.surfaces.lighting(preset)
 document.title=el('name').textContent=name||'方舟建筑'
 let low=Infinity,high=-Infinity,hide=false
 for(const {loc}of entries){low=Math.min(low,loc.z);high=Math.max(high,loc.z)}
 const bar=el('level');bar.min=Math.floor(low)-1;bar.max=Math.ceil(high)+1;bar.value=bar.max
 function refresh(){
  view.rebuild(entries,new Set(),e=>(+bar.value===+bar.max||e.loc.z<=+bar.value)&&(!hide||!/^Roof/.test(data.catalog.classes[e.structure]?.tag||'')))
  el('count').textContent=view.rows.filter(Boolean).length+' / '+entries.length+' 件'
  el('value').textContent=bar.value===bar.max?'全部':bar.value+' cm'
 }
 bar.oninput=refresh
 el('roof').onclick=()=>{hide=!hide;el('roof').classList.toggle('on',hide);el('roof').textContent=hide?'显示屋顶':'隐藏屋顶';refresh()}
 const modes=['iso','top','front','side']
 for(const mode of modes)el(mode).onclick=()=>{
  view.frameView(mode,null,mode==='iso'?direction:null)
  for(const other of modes)el(other).classList.toggle('on',other===mode)
 }
 refresh();el('iso').click();el('status').remove()
}catch(e){el('status').textContent='展示页载入失败 · '+e.message;console.error(e)}
