import fs from 'node:fs'
import {gunzipSync} from 'node:zlib'
import assert from 'node:assert/strict'
export const dir='output/fleet/'
const version=JSON.parse(fs.readFileSync(dir+'progress.json')).version
export const rawRead=f=>{
 const x=JSON.parse(gunzipSync(fs.readFileSync(dir+'raw/'+f.hash+'.json.gz')))
 assert.equal(x.version,version);assert.equal(x.hash,f.hash)
 assert.equal(x.n,f.n);assert.equal(x.green,f.green)
 assert.equal(x.rows.length,6)
 return x
}
export const marks=r=>[r.main,r.saved,r.ground].some(q=>q&&(q.fresh.length||q.wait.length))||!!r.degraded.length
export const solution=(f,r)=>{
 if(!marks(r))return null
 const file=f.hash+'-'+r.id+'.json'
 const get=k=>fs.existsSync(dir+k+'/'+file)?JSON.parse(fs.readFileSync(dir+k+'/'+file)):null
 const a=get('improved')||get('decisions'),opt=get('optimized')
 assert.ok(a,file)
 assert.equal(r.sha,a.sha)
 const score=p=>p?.cleared?.reduce((z,id)=>{
  const q=a.goals.find(g=>g.id===id)
  return z+(q.paths.includes('main')?100000:q.paths.includes('saved')?100:1)
 },0)??0
 if(opt&&opt.before===a.sha&&score(opt.full)>score(a.full))a.full=opt.full
 const extra=get('chains')
 if(extra&&extra.before===a.sha&&score(extra.phase)>score(a.phase))a.phase=extra.phase
 const balanced=get('balanced')
 if(balanced&&balanced.before===a.sha&&score(balanced.phase)>score(a.phase))a.phase=balanced.phase
 const minimal=get('minimal')
 if(minimal&&minimal.before===a.sha&&
   (score(minimal.phase)>score(a.phase)||score(minimal.phase)===score(a.phase)&&minimal.phase.delay.length<(a.phase?.delay.length||0)))a.phase=minimal.phase
 const chosen=score(a.phase)>score(a.full)?a.phase:a.full
 if(!chosen)return {mode:'review',why:a.reason,remaining:a.goals.length}
 const mode=chosen===a.phase?'phase':'full'
 const cleared=chosen.cleared
 const conditional=cleared.every(id=>a.goals.find(g=>g.id===id).paths.every(k=>k==='ground'))
 const clearedBy={},remaining=[],pairs=[]
 for(const g of a.goals){
  const tracing={}
  for(const k of g.paths){
   tracing[k]=chosen.proof[k].removed.includes(g.id)
   if(tracing[k])clearedBy[k]=(clearedBy[k]||0)+1
  }
  if(!Object.values(tracing).every(Boolean))remaining.push(g.id)
  pairs.push({...g,paths:tracing})
 }
 return {mode,conditional,clearedBy,pairs,remaining:remaining.length,
  ...chosen,cleared:a.goals.map(x=>x.id).filter(id=>!remaining.includes(id))}
}
