import {gzipSync,strToU8} from 'fflate'
function base64(bytes){
 if(bytes.toBase64)return bytes.toBase64()
 let text=''
 for(let i=0;i<bytes.length;i+=8192)text+=String.fromCharCode(...bytes.subarray(i,i+8192))
 return btoa(text)
}
// Persist geometry, placement, visible appearance and dyes. Never include a draft,
// template payload, creator metadata, inventory, history or the full local catalog.
export async function share(api,{view,project,skins}){
 const t=project()
 if(!t.entries.length)throw Error('请先在工程中放置建筑')
 const {core}=api
 const data={catalog:{classes:Object.create(null)},meshes:Object.create(null),materials:{definitions:{},maps:{},skies:{}}}
 const cat={sets:{},looks:{},models:{},materials:{}},files=new Set(),surfaces=new Set()
 const entries=t.entries.map(e=>{
  const p=view.model(e),k=e.structure
  if(Object.hasOwn(core.catalog.classes,k))data.catalog.classes[k]={tag:core.catalog.classes[k].tag}
  if(p.startsWith('@skin/')){
   const a=skins.item(p),lib=skins.lib.cat
   if(!cat.looks[a.id]){
    // The minimal viewer intentionally has no full mod registry. Bake the
    // same local matrices and any second door leaf used in the live viewport.
    cat.looks[a.id]={s:a.s,parts:skins.renderedParts(p),opacity:a.opacity,baked:true,fx:a.fx}
    if(a.fx?.some(f=>f.kind==='leaves'))cat.leaf=lib.leaf
    for(const fx of a.fx||[])for(const id of [fx.map,fx.mask])if(id)files.add('skin-t-'+id)
    cat.sets[a.s]={opacity:lib.sets[a.s].opacity}
    for(const [key,,slots]of a.parts){
     files.add('skin-m-'+key)
     cat.models[key]=lib.models[key]
     for(const slot of slots){
      const d=cat.materials[slot]=lib.materials[slot]
      for(const v of [d.map,d.orm,d.lit,d.regions?.mask])if(v)files.add('skin-t-'+v)
     }
    }
   }
  }else if(Object.hasOwn(core.meshes,p)&&!data.meshes[p]){
   const m=core.meshes[p];data.meshes[p]=m;files.add(m.resource)
   for(const name of m.materialPaths||[]){
    const d=core.materials.definitions[name]
    if(!d)continue
    data.materials.definitions[name]=d
    for(const id of [d.map,d.orm,d.norm,d.emit,d.mask,d.ao])if(id&&core.materials.maps[id])surfaces.add(id)
   }
  }
  const {loc,rot,bIsFlipped,colors}=e
  return {structure:k,model:p,loc,rot,bIsFlipped,colors}
 })
 const preset=view.surfaces.preset
 if(core.materials.skies[preset]){
  data.materials.skies[preset]={size:core.materials.skies[preset].size}
  files.add('sky-'+preset)
 }
 const direction=view.cam.position.clone().sub(view.controls.target).normalize().toArray()
 const scene={name:t.name,entries,data,cat,preset,direction}
 const text=async path=>{const res=await fetch(path);if(!res.ok)throw Error('缺少展示页程序');return res.text()}
 const [page,code,lic]=await Promise.all(['viewer.html','viewer.js','licenses.txt'].map(text))
 const parts=[page.split('<!-- CONTENT -->')[0]]
 let budget=256*1024*1024
 for(const id of surfaces)files.add('surface-'+id)
 const all=[...files]
 for(let i=0;i<all.length;i+=8){
  const list=all.slice(i,i+8),loaded=await Promise.all(list.map(api.binary))
  for(const [j,key]of list.entries()){
   const b=loaded[j]
   budget-=b.length
   if(budget<0)throw Error('使用的资源超过 256 MiB，请分为较小的展示工程。')
   parts.push('<script type="application/octet-stream" id="res-'+key+'">',base64(b),'</script>')
  }
 }
 parts.push('<script type="application/octet-stream" id="res-scene">',base64(gzipSync(strToU8(JSON.stringify(scene)))),'</script>',
  '<script>',code.replace(/<\/script/gi,'<\\/script'),'</script><!--',lic.replaceAll('--','– –'),'--></body></html>')
 const blob=new Blob(parts,{type:'text/html;charset=utf-8'}),a=document.createElement('a')
 a.href=URL.createObjectURL(blob)
 a.download=(t.name||'方舟建筑').replace(/[\\/:*?"<>|]/g,'-')+'-三维展示.html'
 a.click()
 setTimeout(()=>URL.revokeObjectURL(a.href),60000)
 return blob.size
}
