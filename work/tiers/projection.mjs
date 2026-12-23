import {simulate} from '../order/simulate.js'
import {cat} from './fleet.mjs'
export function trial(e,a,ids,k,base,old,check){
 const inv=[]
 ids.forEach((x,i)=>inv[x]=i)
 const near=x=>ids.map(i=>x[i].filter(j=>inv[j]!=null).map(j=>inv[j]).sort((x,y)=>x-y))
 const move=x=>ids.map(i=>inv[x[i]]??-1)
 const data={links:near(a.links),parents:near(a.parents),floor:move(a.floor),wall:move(a.wall),support:ids.map(i=>a.support[i]),collisions:{issues:a.collisions.issues.filter(p=>inv[p.i]!=null&&inv[p.j]!=null).map(p=>({i:inv[p.i],j:inv[p.j],state:p.state}))}}
 const opt={fileOrder:k==='saved'||k==='groundFile',pillars:k.startsWith('ground')?'bottom':false}
 const q=simulate(cat,ids.map(i=>e[i]),data,opt)
 const rows=base.map(r=>({...r,phase:-1}))
 for(const r of q.rows){
  const i=ids[r.i]
  if((r.phase<0)!==(base[i].phase<0))return false
  rows[i]={i,phase:r.phase,pos:r.pos,parent:ids[r.parent]??-1,root:ids[r.root]??-1}
 }
 const after=check(rows)
 return [...after.hits].every(v=>old.hits.has(v))&&[...after.unknown].every(v=>old.unknown.has(v))
}
