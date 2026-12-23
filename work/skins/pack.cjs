// One local file. Store each compressed resource in an inert element, decoded
// only for visible cards, the active preview, or a placed part.
const fs=require('node:fs'),path=require('node:path'),z=require('node:zlib')
const base='output/skins'
const root=process.env.ASA_STUDIO_CACHE||base+'/index'
const mode=process.env.ARK_SKIN_PROFILE||'all'
if(!['none','decor','focus','all'].includes(mode))throw Error('Unknown ARK_SKIN_PROFILE')
const file=path.join(root,mode+'-catalog.json')
const read=f=>JSON.parse(fs.readFileSync(base+'/'+f+'.json'))
function prepare(data,bin){
 if(mode==='none')return {bin,pack:()=>{}}
 if(!fs.existsSync(file))throw Error('Missing local library. Run python -B skins/rebuild.py or set ARK_SKIN_PROFILE=none for the original build.')
 const cat=read('snap/catalog'),col=read('collision/shapes'),m=read('boxes-mats'),boxes=read('meshes/meshes')
 for(const k of ['classes','snaps','ruleDefs'])Object.assign(data.catalog[k],cat[k])
 const c=data.catalog.collision
 for(const [p,n]of Object.entries(col.classes))c.classes[p]=c.models.length+n
 c.models.push(...col.models)
 for(const [k,v] of Object.entries(col.stats)){
  if(typeof v==='number'&&typeof c.stats[k]==='number')c.stats[k]+=v
  else if(typeof v==='object'&&v&&typeof c.stats[k]==='object')for(const [id,n]of Object.entries(v))if(typeof n==='number')c.stats[k][id]=(c.stats[k][id]||0)+n
 }
 for(const b of Object.values(boxes))for(const f of ['offset','normalOffset','uvOffset','uv1Offset'])if(b[f]!=null)b[f]+=bin.length
 Object.assign(data.meshes,boxes)
 for(const k of ['maps','definitions'])Object.assign(data.materials[k],m[k])
 const payload=fs.readFileSync(file),index=JSON.parse(payload)
 if(index.schema!==2)throw Error('Catalog schema')
 data.skinStats=index.stats
 const keys=Object.keys(index.models)
 const check=k=>{if(!/^[a-f0-9]{26}$/.test(k))throw Error('Invalid asset identifier')}
 function pack(fd){
  function block(id,b){
   if(typeof fd==='function')return fd('skin-'+id,b,id.startsWith('t-')?'image/webp':undefined)
   fs.writeFileSync(fd,'<script type="application/octet-stream" id="skin-'+id+'">'+b.toString('base64')+'</script>\n')
  }
  block('catalog',z.gzipSync(payload,{level:6}))
  for(const k of keys){check(k);block('m-'+k,fs.readFileSync(path.join(root,'shape',k+'.gz')))}
  for(const k of index.maps){check(k);block('t-'+k,fs.readFileSync(path.join(root,'maps2',k+'.webp')))}
  console.log('Cosmetics',keys.length,'meshes',index.maps.length,'maps',index.looks.length,'previews')
 }
 return {bin:Buffer.concat([bin,fs.readFileSync(base+'/meshes/meshes.bin')]),pack}
}
module.exports=prepare
