// Independent seed, isolated from normal editor drafts. Use the same
// renderer, exporters, terrain and editing tools; set a design-specific camera.
import fs from 'node:fs'
import path from 'node:path'
import es from 'esbuild'
import {gzipSync} from 'node:zlib'
import assert from 'node:assert/strict'
const d=JSON.parse(fs.readFileSync('output/design/candidate.json'))
const seed={text:d.t,label:'白汐',locked:[],survey:d.project.survey}
const tag='<script type="application/octet-stream" id="materialSeed">'+gzipSync(JSON.stringify(seed)).toString('base64')+'</script>'
const shell=fs.readFileSync('tiers/editor-shell.html','utf-8')
const cut=shell.indexOf('<script>window.onerror='),end=shell.indexOf('</script>',cut)
assert.ok(cut>0&&end>cut&&!shell.includes('id="materialSeed"'))
let source=fs.readFileSync('src/app.js','utf-8')
source=source.replace("view.frameView(mode,sel,mode==='iso'&&!sel?dirs[angle]:null,ref===5&&!sel?1.16:1.29)","view.frameView(mode,sel,mode==='iso'&&!sel?(materialSeed&&angle===-1?[.53,.505,1.27]:dirs[angle]):null,!sel&&angle===-1?1.09:1.29)")
.replace("document.title=(materialSeed.label||'材质')+'副本 · '+(seed.name||'本机模板')+' | 方舟建筑工坊'","document.title=seed.name+' | 方舟建筑工坊'")
.replace("toast('已打开独立副本。修改后请点「存工程」或「导出模板锤」。')","$('grid').click();toast('白汐 · 独立工程已打开。修改后可保存工程或导出模板锤。')")
.replace('换材副本 · 请手动存工程','独立工程 · 请手动保存')
const bundle=es.buildSync({stdin:{contents:source,sourcefile:'app.js',resolveDir:path.resolve('src'),loader:'js'},format:'iife',bundle:true,write:false,minify:true,target:'chrome109',legalComments:'inline'}).outputFiles[0].text
const file='../outputs/Tideworks/Open-Tideworks.html'
const start=shell.slice(0,cut)+tag+'\n'+shell.slice(cut,shell.indexOf('};',cut)+2)
fs.writeFileSync(file+'.tmp',start+bundle.replaceAll('</script','<\\/script')+shell.slice(end))
fs.renameSync(file+'.tmp',file)
console.log('independent local editor',fs.statSync(file).size)
