const fs=require('node:fs'),es=require('esbuild'),zlib=require('node:zlib'),path=require('node:path')
process.chdir(path.resolve(__dirname,'..'))
const read=p=>fs.readFileSync(p,'utf8'),json=p=>JSON.parse(read(p)),files='wikily/cache/'
const lib=json('tierpreview/eligible.json'),resources=json(files+'resources.json')
const catalog=json('snap/catalog.json')
const data={catalog,meshes:json('mesh/meshes.json'),materials:json('materials/library.json')}
const raw=new Set(),images=new Map(),initial=lib.items.find(w=>w.id==='161')
if(process.env.LOOKOUT_ONLY)lib.items=[initial]
for(const w of lib.items){
 for(const f of w.files)raw.add(f.hash)
 if(w.photo)images.set(w.photo,resources.pictures[w.photo])
}
const bundle=es.buildSync({entryPoints:['tierpreview/ui.js'],format:'iife',minify:true,bundle:true,write:false,target:'chrome109',legalComments:'inline'}).outputFiles[0].text
const licenses=['three','lucide','fflate'].map(n=>n+'\n'+read('node_modules/'+n+'/LICENSE')).join('\n\n').replaceAll('--','– –')
let html=read('tierpreview/index.html').replace('/*CSS*/',()=>read('tierpreview/style.css')).replace('/*APP*/',()=>bundle.replaceAll('</script','<\\/script')).replace('</body>',()=>'<!--\n'+licenses+'\n-->\n</body>')
const [start,tail]=html.split('@@ASSETS@@')
const file=process.env.TIER_HTML||'../outputs/Lookout-Tek/Preview.html'
const dest=file+'.partial'
const fd=fs.openSync(dest,'w')
const add=(key,buf,mime='')=>fs.writeFileSync(fd,'<script type="application/octet-stream" id="'+key+'" data-mime="'+mime+'">'+buf.toString('base64')+'</script>\n')
try{
 fs.writeFileSync(fd,start)
 add('config',zlib.gzipSync(JSON.stringify({lib,report:json('tierpreview/report.json'),overlaps:json('tierpreview/delta.json').new})))
 add('data',zlib.gzipSync(JSON.stringify(data)))
 add('mesh',zlib.gzipSync(fs.readFileSync('mesh/meshes.bin')))
 for(let hash of raw)add('f-'+hash,fs.readFileSync(files+'gzip/'+hash+'.gz'))
 for(let [id,r] of images)add('c-'+id,fs.readFileSync(files+r.path),r.type)
 fs.writeFileSync(fd,tail)
}finally{fs.closeSync(fd)}
fs.renameSync(dest,file)
console.log('Standalone offline',file,'bytes',fs.statSync(file).size,'works',lib.items.length,'templates',raw.size,'covers',images.size)

