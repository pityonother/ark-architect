// Offline writer for the verified v1 records in the private samples only.
// The editor still exports JSON. Fail closed on any lossy field conversion.
import assert from 'node:assert/strict'
import {deflateSync,inflateSync} from 'node:zlib'
import {parseBinary} from '../work/exchange/native.js'
import {checkTemplate} from '../work/exchange/exchange.js'

// Same zero-run and high-nibble tokens as exchange/native.js.
function pack(data){
 const out=[]
 for(let i=0;i<data.length;){
  const c=data[i]
  if(c===0){
   let run=1
   while(run<14&&data[i+run]===0)run++
   if(run===3&&data[i+4]===0&&data[i+5]===0&&data[i+6]===0&&
       data[i+8]===0&&data[i+9]===0&&data[i+10]===0){
    out.push(255,data[i+3],data[i+7]);i+=11
   }else{
    out.push(run===1?0:240+run);i+=run
   }
  }else if(c>=240&&data[i+1]>=240){
   out.push(241,((c&15)<<4)|(data[i+1]&15));i+=2
  }else{
   if(c>=240)out.push(240)
   out.push(c);i++
  }
 }
 return Buffer.from(out)
}

export function encodeGroupNative(t,original=null){
 assert.deepEqual(checkTemplate(t).errors,[])
 assert(t.entries.length>0&&t.entries.length<=2000)
 const buf=Buffer.alloc(4*1024*1024)
 let p=0
 const int=n=>{p=buf.writeInt32LE(n,p)}
 const short=n=>{p=buf.writeInt16LE(n,p)}
 const double=n=>{p=buf.writeDoubleLE(n,p)}
 const float=n=>{p=buf.writeFloatLE(n,p)}
 const string=s=>{
  if(!s)return int(0)
  assert(!s.includes('\0'))
  const wide=/[^\x00-\x7f]/u.test(s)
  int((wide?-1:1)*(s.length+1))
  p+=buf.write(s+'\0',p,wide?'utf16le':'ascii')
 }
 const array=(xs,write)=>{int(xs.length);xs.forEach(write)}
 const paths=new Map()
 for(const e of t.entries)for(const k of [e.structure,e.skin]){
  if(k!=='None'&&!paths.has(k))paths.set(k,paths.size)
 }
 int(t.dataVersion)
 for(const key of ['creator','name','description','miscData'])string(t[key])
 array(t.snapOverrides,int)
 array([...paths.keys()],string)
 array(t.entries,e=>{
  short(paths.get(e.structure));short(e.skin==='None'?-1:paths.get(e.skin))
  const {x,y,z}=e.loc,{pitch,yaw,roll}=e.rot
  for(const v of [x,y,z,pitch,yaw,roll])double(v)
  int(Number(e.bIsFlipped));string(e.variant)
  p=buf.writeUInt32LE(e.skinId,p);int(0);int(e.skinVariant)
  assert.deepEqual(e.skinData.objectParams,[])
  array(e.skinData.floatParams,float)
  array(e.skinData.nameParams,string)
  array(e.skinData.stringParams,string)
  array(e.colors,int);string(e.containerName);string(e.miscEntryData)
 })
 const packed=pack(buf.subarray(0,p))
 if(original){
  // Verify the entire UE-saved payload, including path order and signed zero.
  // Different zlib versions need not produce identical compressed streams.
  assert.equal(original.readUInt32LE(0),1)
  assert.equal(original.readUInt32LE(4),packed.length)
  assert(packed.equals(inflateSync(original.subarray(8))),t.name+' 原件编码不一致')
 }
 const header=Buffer.alloc(8)
 header.writeUInt32LE(1);header.writeUInt32LE(packed.length,4)
 const result=Buffer.concat([header,deflateSync(packed)])
 assert.deepEqual(parseBinary(result),t)
 return result
}
