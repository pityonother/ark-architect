const fs=require('node:fs'),path=require('node:path'),es=require('esbuild')
if(!process.argv[2])throw Error('Specify the client output directory')
const out=path.resolve(process.argv[2])
process.chdir(path.resolve(__dirname,'..'))
fs.mkdirSync(out,{recursive:true})
const read=p=>fs.readFileSync(p,'utf8').replaceAll('\r\n','\n')
const write=(name,s)=>fs.writeFileSync(path.join(out,name),s)
const version=read('../desktop/ArkArchitect.csproj').match(/<Version>(\d+\.\d+\.\d+)<\/Version>/)?.[1]
if(!version)throw Error('Missing desktop version')
const csp="default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'self'; worker-src 'self' blob:; font-src 'self'; base-uri 'none'; form-action 'none'; frame-src 'none'; object-src 'none'"
const html=read('src/index.html').split('@@WIKILY@@')[0]
 .replace('<head>','<head><meta http-equiv="Content-Security-Policy" content="'+csp+'"><link rel="icon" href="data:,">')
 .replace(/<meta name="application-version" content="[^"]+">/,'<meta name="application-version" content="'+version+'">')
 .replace('<style>/*STYLE*/</style>','<link rel="stylesheet" href="styles.css">')
 .replace('<button id="guide"','<button id="workspace" class="desk-button" title="本机工作区、历史版本和分享"><i data-ico="FolderOpen"></i>工作区</button><button id="guide"')
 .replace('<div id="loading">正在载入本地建筑数据…</div>','<div id="loading"><b>ARK Architect</b><span>正在打开本机工作区…</span></div>')
if(!html.includes('<meta name="application-version" content="'+version+'">'))throw Error('Missing version tag')
write('index.html',html+'<script src="bootstrap.js"></script></body></html>')
write('viewer.html',read('desktop/viewer.html'))
const tints=require('../skins/deluxe.cjs').pigments('output/skins/index')
// Snapshot the small mask-channel lookup without archiving raw material dumps.
if(!fs.existsSync('output/skins/index'))throw Error('Missing local skin catalog directory')
fs.writeFileSync('output/skins/index/deluxe-dyes.json',JSON.stringify(tints))
write('styles.css',['src/style.css','terrain/style.css','wikily/gallery.css','tiers/review.css','skins/studio.css','atelier/atelier.css','desktop/desktop.css','desktop/lab.css'].map(read).join('\n'))
for(const [name,entry]of Object.entries({bootstrap:'desktop/runtime.js',editor:'src/app.js',viewer:'desktop/viewer.js'})){
 if(!fs.existsSync(entry))continue
 es.buildSync({absWorkingDir:process.cwd(),entryPoints:[entry],bundle:true,format:'iife',minify:true,write:true,outfile:path.join(out,name+'.js'),
  target:'chrome120',legalComments:'inline',define:{'__ARK_DESKTOP_BUILD__':'true','__ARK_SKIN_DYES__':JSON.stringify(tints)}})
}
write('licenses.txt',['three','lucide','fflate'].map(n=>n+'\n'+read('node_modules/'+n+'/LICENSE')).join('\n\n'))
const history=path.join(out,'..','DevKit','inspector')
fs.mkdirSync(history,{recursive:true})
// Just a path-to-resource lookup. Mesh bytes stay in resources.pack.
const paths=Object.fromEntries(Object.entries(JSON.parse(read('output/skins/index/all-shapes.json'))).map(([p,obj])=>[p,obj.key]))
fs.writeFileSync(path.join(history,'mesh-paths.gz'),require('node:zlib').gzipSync(JSON.stringify(paths)))
for(const f of ['placements.html','placements.css'])fs.copyFileSync('devkit/rose-map/'+f,path.join(history,f))
es.buildSync({entryPoints:['devkit/rose-map/placements.js'],bundle:true,format:'iife',minify:true,
 outfile:path.join(history,'placements.js'),target:'es2021',legalComments:'eof'})
fs.copyFileSync(path.join(out,'licenses.txt'),path.join(history,'licenses.txt'))
console.log('Desktop client',fs.readdirSync(out).map(f=>[f,fs.statSync(path.join(out,f)).size]))
