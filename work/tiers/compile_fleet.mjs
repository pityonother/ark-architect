// Build one canonical, conservative version for every author file and tier.
// Nothing from the diagnostics folder is copied unless the selected plan has
// passed an independent readback with the very same plan and source digest.
import fs from 'node:fs'
import {gunzipSync} from 'node:zlib'
import assert from 'node:assert/strict'
import {unique,lib,hash} from './fleet.mjs'
import {dir,solution,rawRead} from './select_fleet.mjs'
import {labelFor,extraName} from './fleet_export.js'
const read=f=>JSON.parse(fs.readFileSync(dir+f))
const witnesses=JSON.parse(gunzipSync(fs.readFileSync(dir+'corroborated.gz'))),stress=read('stress.json')
const index={date:lib.date,version:read('progress.json').version,files:{},stats:{},tiers:{},aliases:{}}
const names=new Map()
for(const w of lib.items)for(const f of w.files){
 const h=index.aliases[f.hash]??=[]
 h.push([w.id,f.order]);names.set(w.id,w.title)
}
const key=(i,j)=>Math.max(i,j)+'-'+Math.min(i,j)
const count=(stats,k,n=1)=>stats[k]=(stats[k]||0)+Number(n)
const stream=fs.openSync(dir+'details.jsonl.tmp','w')
function problem(ids,left){
 if(!left.length)return ''
 if(ids.includes('814'))return '壁挂需要先有栏杆作为墙面依托。保留依托关系。'
 if(ids.includes('2294'))return '继续后移 #141 会在 #144 与 #142 之间引入新命中。保留其当前相对顺序。'
 if(left.every(p=>p.reverse==='hit'))return '正反两个放置方向都命中，保留原几何与依赖顺序。'
 if(left.every(p=>p.reverse==='unknown'))return '反向放置缺少完整检测依据，保留原几何与依赖顺序。'
 return '其他顺序会产生新的检测命中、未知关系或丢失支撑，保留已校验的顺序。'
}
for(const f of unique){
 const origin=rawRead(f),aliases=index.aliases[f.hash],ids=aliases.map(x=>x[0])
 const rows=[]
 index.files[f.hash]={base:origin.static,pending:origin.base.pending,rows}
 for(const r of origin.rows){
  const s=solution(f,r),p=witnesses[f.hash]?.[r.id]||[],map=new Map(p.map(o=>[key(o.i,o.j),o]))
  assert.equal(r.add,p.filter(x=>x.static).length)
  assert.ok(!r.truncated&&!r.degraded.length&&!r.support.length&&!r.pose.length&&!r.link.length)
  let fix
  if(s&&s.mode!=='review'){
   const ok=read('validated/'+f.hash+'-'+r.id+'.json')
   assert.equal(ok.version,hash(JSON.stringify({...s,before:r.sha})))
   assert.equal(ok.green,f.green)
   fix=s.mode==='full'?{mode:'full',edits:s.edits,moved:s.moved,sha:s.sha}:
    {mode:'phase',delay:s.delay,anchors:s.anchors,pending:s.pending,frontEdits:s.frontEdits}
  }
  const stressCase=stress[r.sha]||{}
  if(f.n>2000){
   assert.ok(!s&&stressCase.pending?.length===r.main.pending)
   fix={mode:'limit',pending:stressCase.pending}
  }
  const goals=new Map()
  for(const k of ['main','saved','ground']){
   const q=r[k]
   if(!q)continue
   assert.ok(!q.truncated&&!q.unsure.length&&!q.wait.length)
   for(const v of q.fresh){
    const {first,last,reverse}=v,link=first+'>'+last,source=map.get(key(first,last))
    assert.ok(source.fresh)
    const x=goals.get(link)??{first,last,paths:{},reverse,names:source.i===first?source.name:source.name.slice().reverse(),files:source.files}
    x.paths[k]=!!s?.proof?.[k].removed.includes(link);goals.set(link,x)
   }
  }
  const contacts=[...goals.values()]
  assert.equal(contacts.length,p.filter(v=>v.fresh).length)
  const scheduled=contacts.filter(x=>x.paths.main!=null||x.paths.saved!=null)
  const left=scheduled.filter(x=>x.paths.main===false||x.paths.saved===false)
  const ground=contacts.filter(x=>x.paths.ground!=null),groundLeft=ground.filter(x=>!x.paths.ground)
  const outstanding=contacts.filter(x=>Object.values(x.paths).includes(false))
  assert.equal(outstanding.length,s?.remaining||0)
  const potentials=p.filter(v=>v.potential)
  const note=problem(ids,outstanding)
  const flags={}
  for(const k of ['main','saved','ground'])if(stressCase[k])flags[k]=[stressCase[k].pending.length,stressCase[k].direct.length]
  const a={id:r.id,target:r.target,sha:r.sha,swaps:r.swaps,skipped:r.skipped,add:r.add,removed:r.removed,
   pending:r.main.pending,missing:r.missing,unknown:r.unknown,other:r.main.unknown+r.saved.unknown,
   old:r.main.old,main:r.main.fresh.length,saved:r.saved.fresh.length,fresh:scheduled.length,left:left.length,
   ground:ground.length,groundLeft:groundLeft.length,potential:potentials.length,fix,
   ...(r.changes.phase||r.changes.parent?{changed:r.changes}:{}),...(note?{note}:{}),
   ...(contacts.length?{contacts,flags}:{}),...(potentials.length?{unscheduled:potentials.map(p=>[p.i,p.j,...p.name])}:{})}
  rows.push(a)
  for(const stats of [index.stats,index.tiers[r.target]??={}]){
   for(const [k,n] of Object.entries({
    runs:1,parts:aliases.length,changed:r.swaps>0,swaps:r.swaps,skipped:r.skipped,
    added:r.add,newStatic:r.add>0,witness:p.filter(x=>x.static&&x.files).length,
    main:a.main>0,saved:a.saved>0,mainContacts:a.main,savedContacts:a.saved,
    fresh:a.fresh>0,regularPairs:a.fresh,left:a.left>0,leftPairs:a.left,normalDone:a.fresh>0&&!a.left,
    normalPartial:a.left>0&&a.left<a.fresh,normalHeld:a.left>0&&a.left===a.fresh,
    ground:a.ground>0,groundOnly:a.ground>0&&!a.fresh,siteOnlyLeft:a.groundLeft>0&&!a.fresh,groundPairs:a.ground,groundLeft:a.groundLeft>0,groundLeftPairs:a.groundLeft,
    triggered:!!s,contacts:contacts.length,contactWitness:contacts.filter(x=>x.files>0).length,unresolved:outstanding.length,affected:outstanding.length>0,
    full:fix?.mode==='full',phase:fix?.mode==='phase',regularFull:a.fresh>0&&fix?.mode==='full',regularPhase:a.fresh>0&&fix?.mode==='phase',
    regularFixed:a.fresh>0&&!!fix,fixed:!!(s&&fix),fixedAliases:s&&fix?aliases.length:0,
    potential:a.potential>0,potentialPairs:a.potential,potentialWitness:potentials.filter(x=>x.files).length,
    pending:a.pending>0,missing:a.missing>0,limit:fix?.mode==='limit',delay:fix?.delay?.length||0,
    approx:fix?.anchors?.filter(x=>x.approx).length||0,chain:fix?.anchors?.filter(x=>x.later).length||0,
    pressureMain:!!flags.main?.[0],pressureSaved:!!flags.saved?.[0],
    regroup:!!a.changed,newWait:r.main.wait.length+r.saved.wait.length+(r.ground?.wait.length||0),untested:r.uninspected,
   }))count(stats,k,n)
  }
  fs.writeSync(stream,JSON.stringify({hash:f.hash,id:r.id,raw:r,source:origin.base,selection:s,stress:stressCase,
   contacts:p,status:labelFor(a),suffix:extraName(a)})+'\n')
 }
}
fs.closeSync(stream)
assert.equal(index.stats.runs,lib.stats.read*6)
assert.equal(index.stats.parts,lib.stats.templates*6)
assert.equal(index.stats.added,22022)
assert.equal(index.stats.contacts,720)
assert.equal(index.stats.fresh,146)
assert.equal(index.stats.newWait+index.stats.untested,0)
fs.writeFileSync('tiers/fleet-index.json.tmp',JSON.stringify(index))
fs.renameSync(dir+'details.jsonl.tmp',dir+'details.jsonl')
fs.renameSync('tiers/fleet-index.json.tmp','tiers/fleet-index.json')
fs.writeFileSync(dir+'summary.json',JSON.stringify({tiers:index.tiers,stats:index.stats},null,2))
console.log(index.stats)
