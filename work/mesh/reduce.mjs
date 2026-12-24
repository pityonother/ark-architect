// Stream geometry through meshoptimizer's WASM module. No network or temporary mesh files.
import { MeshoptSimplifier as S } from 'meshoptimizer';
import { keepOutline } from './outline.mjs';
import { readSync, writeSync } from 'node:fs';
await S.ready;
const keepSourceOutline=process.argv.includes('--keep-outline');
function read(size) {
 const buf = Buffer.allocUnsafeSlow(size);
 for (let n = 0; n < size;) {
  const chunk = readSync(0, buf, n, size-n, null);
  if (chunk === 0 && !n) return null;
  if (chunk === 0) throw new Error("partial input");
  n += chunk;
 }
 return buf;
}
function send(buffer) {
 for (let pos=0; pos<buffer.length;) pos += writeSync(1,buffer,pos,buffer.length-pos);
}
for (;;) {
 const header = read(16);
 if (!header) break;
 const nv=header.readUInt32LE(0), ni=header.readUInt32LE(4), want=header.readUInt32LE(8);
 const v=new Float32Array(read(nv*12).buffer), ix=new Uint32Array(read(ni*4).buffer);
 const stride=header.readUInt32LE(12);
 const a=new Float32Array(read(nv*stride*4).buffer);
 const weights=[.22,.22,.22,3,3,1.5,1.5].slice(0,stride);
 const loose=[.15,.15,.15,2,2,1,1].slice(0,stride);
 // Keep the six source extrema for each local section.
 const bounds=new Uint32Array(6).fill(ix[0]);
 for(const i of ix) for(let j=0;j<3;j++) {
   if(v[3*i+j]<v[3*bounds[j]+j])bounds[j]=i;
   if(v[3*i+j]>v[3*bounds[j+3]+j])bounds[j+3]=i;
 }
 const flags=new Uint8Array(nv);
 for(const i of bounds)flags[i]=1;
 let [out,error] = S.simplifyWithAttributes(ix,v,3,a,stride,weights,flags,want,.08,['Prune','RegularizeLight']);
 // Protect sections and thin parts removed by pruning. Positions use UE cm.
 const lostExtent=indices=>{
   const extent=[Infinity,Infinity,Infinity,-Infinity,-Infinity,-Infinity];
   for (const i of indices) for (let j=0; j<3; j++) {
     const x=v[3*i+j];
     if (x<extent[j])extent[j]=x;
     if (x>extent[j+3])extent[j+3]=x;
   }
   return Math.max(...extent.map((x,j)=>Math.abs(x-v[3*bounds[j]+j%3])));
 };
 if (out.length<Math.min(120,want*.15)||lostExtent(out)>3) {
   const [fixed,err] = S.simplifyWithAttributes(ix,v,3,a,stride,weights,flags,want,.08,['RegularizeLight']);
   if (!out.length || (fixed.length<=want*2 && lostExtent(fixed)<lostExtent(out))) {
     out=fixed;error=err;
   }
 }
 let relaxed=false;
 if (out.length>Math.max(want*1.35,1500)) {
   const verts=S.generatePositionRemap(v,3);
   for (let i=0; i<nv; i++) {
    const j=verts[i];
    if (j===i) continue;
    let discontinuity=0;
    for(let c=3;c<stride;c++)discontinuity+=Math.abs(a[stride*i+c]-a[stride*j+c]);
    if (discontinuity>0.001) {
      flags[i]|=2;flags[j]|=2;
    }
   }
   let [tmp,err]=S.simplifyWithAttributes(out,v,3,a,stride,loose,flags,want,.10,['Prune','Permissive','RegularizeLight']);
   if (tmp.length<Math.min(120,want*.15)) {
     [tmp,err]=S.simplifyWithAttributes(out,v,3,a,stride,loose,flags,want,.10,['Permissive','RegularizeLight']);
   }
   if (tmp.length>=Math.min(120,want*.15)&&tmp.length<out.length) {out=tmp;error+=err;relaxed=true;}
 }
 // Disconnected decorative rubble in the cliff platform has hundreds of
 // thousands of UV islands. Relax seam locks only for such extreme outliers,
 // retaining the attribute metric, material split and original source corners.
 if (out.length>Math.max(want*15,60000)) {
   for (let i=0;i<nv;i++)flags[i]&=1;
   const extra=[.08,.08,.08,.45,.45,.1,.1].slice(0,stride);
   const [tmp,err]=S.simplifyWithAttributes(out,v,3,a,stride,extra,flags,want,.10,['Prune','Permissive','RegularizeLight']);
   if (tmp.length>=Math.min(120,want*.15)&&tmp.length<out.length&&lostExtent(tmp)<5) {
     out=tmp;error+=err;relaxed=true;
   }
 }
 if (keepSourceOutline && out.length && lostExtent(out)>1e-5) {
   out=keepOutline(v,ix,out,S.generatePositionRemap(v,3));
 }
 header.writeUInt32LE(out.length,0);
 header.writeFloatLE(error,4);
 header.writeUInt32LE(+relaxed,8);
 send(header.subarray(0,12));
 send(Buffer.from(out.buffer,out.byteOffset,out.byteLength));
}
