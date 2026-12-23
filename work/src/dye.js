import * as T from 'three'
import {palette,allowedSlots} from '../paint/paint.js'
export function dyeColors(entry){
 if(!entry?.colors?.some(Boolean))return []
 const slots=allowedSlots(entry.structure)
 return Array.from({length:6},(_,i)=>slots.includes(i)&&entry.colors[i]?palette[entry.colors[i]]?.linear:null)
}
// A texture, UV transform and six linear-RGB overrides. Geometry stays shared.
// Master parameter names have been resolved at bake time.
export function bindDye(mat,d,mesh,dyes,load){
 if(!d.mask||!mat.map||!dyes.some(Boolean))return
 const second=!!(d.maskUV&&mesh.uv1Offset!=null)
 const tex=mat.arkDyeMask=load(d.mask,d.maskXY,second?1:0,!!d.maskSRGB)
 const rgb=dyes.map(v=>new T.Vector4(...(v?.slice(0,3)||[0,0,0]),v?1:0))
 mat.customProgramCacheKey=()=> 'ark-region-3-'+Number(second)
 mat.onBeforeCompile=sh=>{
  sh.uniforms.arkMask={value:tex}
  sh.uniforms.arkScale={value:tex.repeat}
  sh.uniforms.arkDyes={value:rgb}
  sh.vertexShader=(second?'#ifndef USE_UV1\nattribute vec2 uv1;\n#endif\n':'')+'varying vec2 arkRegionUv;\n'+sh.vertexShader.replace('#include <uv_vertex>','#include <uv_vertex>\narkRegionUv='+(second?'uv1':'uv')+';')
  sh.fragmentShader=`
varying vec2 arkRegionUv;
uniform sampler2D arkMask;
uniform vec2 arkScale;
uniform vec4 arkDyes[6];
`+sh.fragmentShader.replace('#include <map_fragment>',`
#include <map_fragment>
vec3 m=texture2D(arkMask,arkRegionUv*arkScale).rgb;
vec3 first=clamp(m-m.gbr-m.brg,0.0,1.0);
vec3 second=clamp(m.gbr*m.brg-m,0.0,1.0);
vec4 result=arkDyes[0]*first.r+arkDyes[1]*first.g+arkDyes[2]*first.b+
            arkDyes[3]*second.r+arkDyes[4]*second.g+arkDyes[5]*second.b;
float value=dot(diffuseColor.rgb,vec3(0.2126,0.7152,0.0722));
diffuseColor.rgb=diffuseColor.rgb*(1.0-clamp(result.a,0.0,1.0))
           +result.rgb*clamp(0.16+value*1.53,0.12,1.22);
`)
 }
}
