// DevKit 101.4. These two CCOT alphas cover nearly every panel, unlike
// sparse emissive masks. The matching colorization map identifies region 4.
// Keep the original slot, UVs, dyes, metal/roughness and all original bytes.
const regionSources=new Set(['T_Tek_RoofQuarter_Inv_A_CCOT','T_Tek_WallWindowframe_A_CCOT'])
export function useTekRegion(d){
 return !!(d?.kind==='tek'&&d.mask&&d.emit&&d.sources?.some(p=>regionSources.has(p.split('/').pop())))
}
export function regionEmission(material){
 // Compose with the existing dye shader. Keep program keys distinct even
 // when switching between painted and unpainted versions of one model.
 const previous=material.onBeforeCompile
 const key=material.customProgramCacheKey()
 material.customProgramCacheKey=()=>key+'|tek-region4-v1'
 material.onBeforeCompile=function(shader,renderer){
  previous.call(this,shader,renderer)
  shader.fragmentShader=shader.fragmentShader.replace('#include <emissivemap_fragment>',`
   #ifdef USE_EMISSIVEMAP
    vec3 arkTekMask = texture2D(emissiveMap,vEmissiveMapUv).rgb;
    float arkLit = clamp(arkTekMask.r * arkTekMask.b - arkTekMask.g, 0.0, 1.0);
    totalEmissiveRadiance *= arkLit;
   #endif`)
 }
}
