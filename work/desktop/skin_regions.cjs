// Add verified second UVs to the existing lazy-loaded mesh record. Older
// packs without the supplemental dataset retain their exact original layout.
const fs=require('node:fs'),path=require('node:path'),z=require('node:zlib')
const {createHash}=require('node:crypto')
const assert=require('node:assert/strict')
const hash=b=>createHash('sha256').update(b).digest('hex')

module.exports=function packSkins(pack,store,index='output/skins/index'){
 const base=path.join(index,'frontier-colors')
 const file=path.join(base,'index.json')
 const data=fs.existsSync(file)?JSON.parse(fs.readFileSync(file)):null
 const seen=new Map()
 const get=name=>{
  assert(/^[a-zA-Z0-9_-]+\.(gz|webp)$/.test(name))
  return fs.readFileSync(path.join(base,name))
 }
 let cat
 if(data)assert.equal(data.catalogHash,hash(fs.readFileSync(path.join(index,'all-catalog.json'))),
  '本机皮肤库已变更，请重新运行 skins/frontier_colors.py')
 pack((id,bytes,mime)=>{
  if(id==='skin-catalog'){
   cat=JSON.parse(z.gunzipSync(bytes))
   if(data){
    for(const key of Object.keys(data.models)){
     assert(cat.models[key])
     cat.models[key].dyeUV=1
    }
    const masks=new Set()
    for(const [key,d] of Object.entries(data.materials)){
     assert(cat.materials[key]&&d.maskUV===1&&d.maskXY.length===2&&d.maskXY.every(n=>Number.isFinite(n)&&n>0))
     cat.materials[key].regions={mask:d.mask,maskUV:1,maskXY:d.maskXY,slots:d.slots}
     if(masks.has(d.mask))continue
     const webp=get(d.mask+'.webp')
     assert.equal(webp.toString('ascii',8,12),'WEBP')
     store('skin-t-'+d.mask,webp,'image/webp')
     masks.add(d.mask)
    }
    bytes=z.gzipSync(JSON.stringify(cat))
   }
  }else if(data&&id.startsWith('skin-m-')){
   const key=id.slice(7),file=data.models[key]
   if(file){
    const uv=z.gunzipSync(get(file))
    seen.set(key,uv.length)
    bytes=z.gzipSync(Buffer.concat([z.gunzipSync(bytes),uv]))
   }
  }
  store(id,bytes,mime)
 })
 assert(cat)
 if(data){
  for(const key of Object.keys(data.models))assert.equal(seen.get(key),4*cat.models[key].vertices)
  console.log('Frontier UVs',seen.size,'regional materials',Object.keys(data.materials).length)
 }
 return cat
}
