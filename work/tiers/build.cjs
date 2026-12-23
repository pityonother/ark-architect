const fs=require('node:fs'),es=require('esbuild'),zlib=require('node:zlib'),path=require('node:path')
process.chdir(path.resolve(__dirname,'..'))
const read=p=>fs.readFileSync(p,'utf8'),json=p=>JSON.parse(read(p)),files='wikily/cache/'
const lib=json('tiers/eligible.json'),resources=json(files+'resources.json')
// Build a local copy editor. The two interfaces share exactly one model and texture library.
const editorFile='tiers/editor-shell.html'
require('node:child_process').execFileSync(process.execPath,['build.cjs'],{env:{...process.env,ARK_SKIP_LIBRARY:'1',ARK_MATERIAL_SHELL:'1',ARK_HTML:editorFile}})
const editor=read(editorFile)
const payload=editor.match(/id="payload">([^<]+)<\/script>/),mesh=editor.match(/id="meshdata">([^<]+)<\/script>/)
const terrainStart=editor.indexOf('<script type="application/octet-stream" id="scenery-world">')
const terrainEnd=editor.indexOf('<script type="application/octet-stream" id="payload">')
if(!payload||!mesh||terrainStart<0||terrainEnd<terrainStart)throw Error('Editor layout could not be packaged')
const header=editor.slice(0,terrainStart),footer=editor.slice(mesh.index+mesh[0].length)
const world=editor.slice(terrainStart,terrainEnd)
const raw=new Set(),images=new Map(),initial=lib.items.find(w=>w.id==='161')
if(process.env.LOOKOUT_ONLY)lib.items=[initial]
for(const w of lib.items){
 for(const f of w.files)raw.add(f.hash)
 if(w.photo)images.set(w.photo,resources.pictures[w.photo])
}
const bundle=es.buildSync({entryPoints:['tiers/ui.js'],format:'iife',minify:true,bundle:true,write:false,target:'chrome109',legalComments:'inline'}).outputFiles[0].text
const licenses=['three','lucide','fflate'].map(n=>n+'\n'+read('node_modules/'+n+'/LICENSE')).join('\n\n').replaceAll('--','– –')
let html=read('tiers/index.html').replace('/*CSS*/',()=>read('tiers/style.css')+'\n'+read('tiers/review.css')+'\n'+read('tiers/fleet.css')).replace('/*APP*/',()=>bundle.replaceAll('</script','<\\/script')).replace('</body>',()=>'<!--\n'+licenses+'\n-->\n</body>')
const [start,tail]=html.split('@@ASSETS@@')
const file=process.env.TIER_HTML||'../outputs/Lookout-Materials/Preview.html'
const dest=file+'.partial'
const fd=fs.openSync(dest,'w')
const add=(key,buf,mime='')=>fs.writeFileSync(fd,'<script type="application/octet-stream" id="'+key+'" data-mime="'+mime+'">'+buf.toString('base64')+'</script>\n')
try{
 fs.writeFileSync(fd,start)
 add('config',zlib.gzipSync(JSON.stringify({lib,report:json('tiers/report.json')})))
 add('data',Buffer.from(payload[1],'base64'))
 add('mesh',Buffer.from(mesh[1],'base64'))
 add('shell',zlib.gzipSync(JSON.stringify({header,footer})))
 fs.writeFileSync(fd,'<template id="worldData">'+world+'</template>\n')
 for(let hash of raw)add('f-'+hash,fs.readFileSync(files+'gzip/'+hash+'.gz'))
 for(let [id,r] of images)add('c-'+id,fs.readFileSync(files+r.path),r.type)
 fs.writeFileSync(fd,tail)
}finally{fs.closeSync(fd)}
fs.renameSync(dest,file)
if(!process.env.TIER_HTML){
 const launch=read('tiers/Steampunk-212.html').replace('#id=212','#fleet=1').replace(/Epic Steampunk Starter House · 一键换材/,'方舟建筑工坊 · 施工版本库').replace('打开 #212 · Epic Steampunk Starter House','打开施工版本库')
 fs.writeFileSync('../outputs/Lookout-Materials/Construction-Library.html',launch)
 fs.writeFileSync('../outputs/Wikily-Construction.html',launch.replace('./Preview.html','./Lookout-Materials/Preview.html'))
 for(const file of ['Roof-270.html','Steampunk-212.html'])fs.copyFileSync('tiers/'+file,'../outputs/Lookout-Materials/'+file)
 for(const [material,zh] of [['Metal','金属'],['TEK','泰克']]){
  const direct=read('tiers/Steampunk-212.html').replace('#id=212','#id=212&amp;material='+material+'&amp;review=1').replace('一键换材',zh+'施工复核')
  fs.writeFileSync('../outputs/Lookout-Materials/Steampunk-212-'+material+'-Check.html',direct)
 }
}
console.log('Standalone offline',file,'bytes',fs.statSync(file).size,'works',lib.items.length,'templates',raw.size,'covers',images.size)

