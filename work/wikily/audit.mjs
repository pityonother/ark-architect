// Test files with the editor's own interchange functions. No network access.
import {readFileSync,readdirSync,writeFileSync,existsSync,mkdirSync} from 'node:fs'
import {createHash} from 'node:crypto'
import {gzipSync} from 'node:zlib'
import {fileURLToPath} from 'node:url'
import {parseTemplate,stringifyTemplate,checkTemplate} from '../exchange/exchange.js'
process.chdir(fileURLToPath(new URL('./',import.meta.url)))
const json=p=>JSON.parse(readFileSync(p,'utf8'))
const mesh=json('../mesh/meshes.json'),db=json('../snap/catalog.json').classes
const known=new Set(Object.keys(db)),sha=x=>createHash('sha256').update(x).digest('hex')
const result={},bad={},folder='cache/originals',failed=[]
let n=0,parts=0,models=0
mkdirSync("cache/gzip",{recursive:true})
const key=sha(readFileSync('../exchange/exchange.js'))+sha(JSON.stringify(mesh))+sha(JSON.stringify(db))
const cached=existsSync('cache/audit.json')?json('cache/audit.json'):{}
for(const f of readdirSync(folder).filter(p=>p.endsWith('.json'))){
 const raw=readFileSync(folder+'/'+f),h=sha(raw)
 let row=cached.key===key&&cached.result[h]||result[h]
 if(!row||row.error||process.argv.includes('--all')){
   row={length:raw.length}
   try{
     const t=parseTemplate(raw.toString('utf8'))
     const out=parseTemplate(stringifyTemplate(t))
     if(JSON.stringify(t)!==JSON.stringify(out))throw Error('Round trip changed structure')
     const check=checkTemplate(t,known)
     let hit=0,skins=0,matched=0,paths=new Set(),missing={},materials=new Map()
     for(const e of t.entries){
       const b=db[e.structure]
       paths.add(e.structure)
       if(Object.hasOwn(mesh,e.structure))hit++
       else missing[e.structure]=(missing[e.structure]||0)+1
       if((e.skin&&e.skin!=='None')||e.skinId){
         skins++
         if(e.skinVariant===0&&mesh[e.skin+'|'+b?.tag])matched++
       }
       const k=b?.material||'其他'
       materials.set(k,(materials.get(k)||0)+1)
     }
     Object.assign(row,{name:t.name||'',creator:t.creator||'',n:t.entries.length,types:paths.size,hit,skins,matched,
       missing,materials:[...materials].sort((a,b)=>b[1]-a[1]),warnings:check.warnings})
     if(!t.entries.length)row.empty=true
   }catch(e){row.error=String(e.message).slice(0,510)}
 }
 if(row.error||row.empty){bad[f]=row.error||'empty';failed.push(h)}
 if(!result[h]){parts+=row.n||0;models+=row.hit||0}
 result[h]=row
 if(!existsSync('cache/gzip/'+h+'.gz'))writeFileSync('cache/gzip/'+h+'.gz',gzipSync(raw,{level:6}))
 if(++n%500===0) console.log(n,'files checked')
}
writeFileSync('cache/audit.json',JSON.stringify({key,result,bad,n,parts,models}))
console.log('Files',n,'Unique bytes',Object.keys(result).length,'Pieces',parts,'Meshes',models,'Issues',failed.length)
console.log(Object.entries(bad).slice(0,7).map(([f,e])=>f.slice(0,8)+' '+e.slice(0,120)))

