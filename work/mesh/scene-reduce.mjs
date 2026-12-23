// Position-only reduction for local terrain context. No material data.
import {MeshoptSimplifier as S} from 'meshoptimizer'
import {readSync,writeSync} from 'node:fs'
await S.ready
function read(size){
 const b=Buffer.allocUnsafeSlow(size)
 for(let i=0;i<size;){
  const n=readSync(0,b,i,size-i,null)
  if(!n){if(!i)return null;throw Error('incomplete scene')}
  i+=n
 }
 return b
}
function send(b){for(let j=0;j<b.length;)j+=writeSync(1,b,j,b.length-j)}
for(;;){
 const h=read(12)
 if(!h)break
 const count=h.readUInt32LE(0),length=h.readUInt32LE(4),limit=h.readUInt32LE(8)
 const v=new Float32Array(read(count*12).buffer),ix=new Uint32Array(read(length*4).buffer)
 let source=ix,coarse=0
 if(ix.length>900000){
  const [tmp,e]=S.simplifySloppy(ix,v,3,null,480000,.01)
  if(tmp.length>limit&&tmp.length<source.length){source=tmp;coarse=e}
 }
 let [out,error]=S.simplify(source,v,3,limit,.1,['Prune','RegularizeLight'])
 if(out.length>limit*2||!out.length){
  const [tmp,e]=S.simplifySloppy(source,v,3,null,limit,.06)
  if(tmp.length>0){out=tmp;error=e}
 }
 h.writeUInt32LE(out.length,0)
 h.writeFloatLE(error,4)
 h.writeFloatLE(coarse,8)
 send(h)
 send(Buffer.from(out.buffer,out.byteOffset,out.byteLength))
}
