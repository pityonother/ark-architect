/**
 * Offline model of the editor's template preparation. Input and snapOverrides
 * remain untouched: these are indices for analysis, not a new file format.
 * Native evidence and boundaries in order/evidence.md.
 */
export const batchSize=5, batchDelay=2, groupTolerance=75
// Comparison-equivalent array partition, including small ranges with equal
// X+Y values. Tie order is not a contract, so the UI marks them separately.
function diagonal(ids,sum,reverse){
 const less=(a,b)=>reverse?sum[a]>sum[b]:sum[a]<sum[b]
 function swap(i,j){const t=ids[i];ids[i]=ids[j];ids[j]=t}
 function heap(l,n){
  function sink(i,size){
   for(let j=2*i+1;j<size;j=2*i+1){
    if(j+1<size&&less(ids[l+j],ids[l+j+1]))j++
    if(!less(ids[l+i],ids[l+j]))break
    swap(l+i,l+j);i=j
   }
  }
  for(let i=(n>>1)-1;i>=0;i--)sink(i,n)
  for(let k=n-1;k>0;k--){swap(l,l+k);sink(0,k)}
 }
 function range(l,r,depth){
  if(l>=r)return
  if(depth<=0)return heap(l,r-l+1)
  if(r-l<8){
   for(let end=r;end>l;end--){
    let max=l
    for(let j=l+1;j<=end;j++)if(less(ids[max],ids[j]))max=j
    swap(end,max)
   }
   return
  }
  swap(l,(l+r+1)>>1)
  let a=l,b=r+1
  while(true){
   do a++;while(a<=r&&!less(ids[l],ids[a]))
   do b--;while(b>l&&!less(ids[b],ids[l]))
   if(a>b)break
   swap(a,b)
  }
  swap(l,b)
  range(l,b-1,depth-1);range(b+1,r,depth-1)
 }
 if(ids.length>1)range(0,ids.length-1,Math.trunc(2*Math.log(ids.length)))
}
export function prepare(catalog,entries){
 const pools=[new Map(),new Map()],sum=[],rows=[],indices=[]
 for(let i=0;i<entries.length;i++){
  const e=entries[i],c=catalog.classes[e.structure],r=c?.rules||{}
  const base=!!(r.bIsFoundation||r.bIsFenceFoundation),pool=pools[base?0:1]
  const z=Math.floor(e.loc.z)
  // First representative within the strict tolerance, in encounter order.
  let key=z
  for(const k of pool.keys())if(Math.abs(k-z)<groupTolerance){key=k;break}
  if(!pool.has(key))pool.set(key,[])
  pool.get(key).push(i)
  sum[i]=e.loc.x+e.loc.y
  rows.push({i,base,known:!!c,key,sum:sum[i],tie:false})
 }
 let reverse=false,band=0
 for(const pool of pools)for(const key of [...pool.keys()].sort((a,b)=>a-b)){
  const ids=pool.get(key)
  diagonal(ids,sum,reverse)
  for(const [j,i] of ids.entries()){
   const pos=indices.length
   Object.assign(rows[i],{pos,batch:Math.floor(pos/batchSize),band,reverse,
    tie:sum[ids[j-1]]===sum[i]||sum[ids[j+1]]===sum[i]})
   indices.push(i)
  }
  reverse=!reverse;band++
 }
 return {indices,rows,bands:band}
}
export function sortedIndices(catalog,entries){return prepare(catalog,entries).indices}
// One native-style scan. Real entry eligibility is stateful and needs game data.
export function scanBatch(indices,canBuild,built=new Set(),disabled=new Set(),size=batchSize){
 const result=[]
 for(const i of indices){
  if(built.has(i)||disabled.has(i)||!canBuild(i))continue
  result.push(i)
  if(result.length>=size)break
 }
 return result
}
