// Append individually addressable, inert payloads. Decoding any template is
// independent of the number of items and preserves original JSON whitespace.
const fs=require('node:fs'),z=require('node:zlib'),path=require('node:path')
module.exports=function append(fd,dir='wikily/cache'){
 const bytes=name=>fs.readFileSync(path.join(dir,name))
 const index=bytes('library.json'),resources=JSON.parse(bytes('resources.json'))
 const write=buf=>fs.writeFileSync(fd,buf)
 function block(k,b,extra=''){
   if(typeof fd==='function')return fd(k,b,extra.match(/data-mime="([^"]+)"/)?.[1]||(k.startsWith('wk-model-')?'image/jpeg':undefined))
   write('<script type="application/octet-stream" id="'+k+'"'+extra+'>'+b.toString('base64')+'</script>\n')
 }
 block('wk-index',z.gzipSync(index))
 const levels={}
 for(const w of JSON.parse(fs.readFileSync('tiers/eligible.json','utf8')).items)
  for(const {hash,level,from,green,count,other,skins,digest,left} of w.files)
   levels[hash]={level,from,green,count,other,skins,digest,left}
 block('wk-levels',z.gzipSync(JSON.stringify(levels)))
 for(const [id,f] of Object.entries(resources.binaries)){
   if(!/^[0-9a-f]{64}$/.test(id))throw Error('Invalid template ID')
   block('wk-original-'+id,bytes('gzip/'+id+'.gz'))
   if(!levels[id])throw Error('Run node tiers/library.mjs to refresh the template index')
   if(f.model){
    const row=levels[id],base=row.skins||row.from?'unified-models/':'models/'
    const meta=JSON.parse(bytes(base+id+'.json'))
    if(meta.sha!==(base==='models/'?id:row.digest))throw Error('Regenerate model thumbnail '+id)
    block('wk-model-'+id,bytes(base+id+'.jpg'))
   }
 }
 for(const [id,f] of Object.entries(resources.pictures)){
   if(!/^[0-9a-f]{64}$/.test(id)||!/^image\/(jpeg|png|avif|webp|gif)$/.test(f.type))throw Error('Invalid media')
   block('wk-cover-'+id,bytes(f.path),' data-mime="'+f.type+'"')
 }
 console.log('Wikily',JSON.parse(index).totals)
}

