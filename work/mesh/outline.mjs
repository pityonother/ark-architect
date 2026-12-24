// Pruning can erase an entire decorative island even with the extremal
// vertices locked. Work within one material section. Restore original full
// islands only, keeping their own UVs and normals, never stretching a mesh.
export function keepOutline(positions, source, simplified, positionRemap) {
  if (!simplified.length || simplified.length>=source.length) return simplified
  // Use a fresh position remap to recognise connectivity across UV seams.
  // Only this intermediate map is welded. Triangle indices never change.
  const roots=positionRemap
  function root(i) {
    let x=i
    while(roots[x]!==x) x=roots[x]
    while(i!==x){const next=roots[i];roots[i]=x;i=next}
    return x
  }
  for(let i=0;i<source.length;i+=3){
    const a=root(source[i])
    roots[root(source[i+1])]=a
    roots[root(source[i+2])]=a
  }
  const flags=new Uint8Array(roots.length)
  const lo=[Infinity,Infinity,Infinity],hi=[-Infinity,-Infinity,-Infinity]
  for(const i of simplified){
    flags[root(i)]=1
    for(let j=0;j<3;j++){
      const x=positions[3*i+j]
      lo[j]=Math.min(lo[j],x)
      hi[j]=Math.max(hi[j],x)
    }
  }
  for(const i of source){
    const r=root(i)
    if(flags[r])continue
    for(let j=0;j<3;j++){
      const x=positions[3*i+j]
      if(x<lo[j]-1e-5||x>hi[j]+1e-5){flags[r]=2;break}
    }
  }
  // Small disconnected ornaments are cheap, but avoid a large increase on
  // densely tessellated plants. Never add just part of a missing island.
  const budget=Math.max(3600,simplified.length*.35)
  let extra=0
  for(let j=0;j<source.length;j+=3){
    if(flags[root(source[j])]===2)extra+=3
    if(extra>budget)return simplified
  }
  if(!extra||extra+simplified.length>source.length)return simplified
  const result=new Uint32Array(simplified.length+extra)
  result.set(simplified)
  let end=simplified.length
  for(let i=0;i<source.length;i+=3){
    if(flags[root(source[i])]!==2)continue
    result[end++]=source[i]
    result[end++]=source[i+1]
    result[end++]=source[i+2]
  }
  return result
}
