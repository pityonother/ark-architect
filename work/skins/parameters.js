// Visual interpretation only. Never canonicalize the hammer's string array.
export const proxy='/Game/PrimalEarth/Test/StructureSkinCustomBP.StructureSkinCustomBP_C'
const decimal=/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)$/
const axes=['X','Y','Z']

export function baseSettings(raw,set={}){
 const fields=raw.split('|')
 if(fields.length<1||fields.length>9||fields.some(x=>x.length>24||!decimal.test(x)))return
 const [x=0,y=0,z=0,size=0,fx=0,fy=0,fz=0,...tail]=fields.map(Number)
 if(![x,y,z,size,...tail].every(Number.isFinite)||size<0)return
 // StructureSkinBase.GetSkinScale treats a recorded zero as unity *before*
 // clamping to the cosmetic's own extents. An old catalog may lack extents.
 const [lo,hi]=set.extents||[0,0]
 let scale=size||1
 if(lo>0&&hi>=lo)scale=Math.min(hi,Math.max(lo,scale))
 if(scale>1000||scale<.0001)return
 const flip=[fx,fy,fz].map(n=>n>0?-1:1)
 return {rotation:[x,y,z],scale,requested:size||1,flip,axes:axes.filter((_,i)=>flip[i]<0),tail}
}

export function parameters(e,set){
 const p=e.skinData
 if(!p||Object.keys(p).length!==4||!['floatParams','stringParams','objectParams','nameParams'].every(k=>Array.isArray(p[k]))||
    p.objectParams.length||p.nameParams.length||p.floatParams.length)return
 const out={variant:0}
 let vrt=false,hyper=false,author=false
 for(const field of p.stringParams){
  if(typeof field!=='string')return
  if(/^VRT\^\d+$/.test(field)&&!vrt){
   out.variant=Number(field.slice(4))
   if(!Number.isSafeInteger(out.variant))return
   vrt=true
  }else if(field.startsWith('BSE^')&&!out.bse){
   out.bse=baseSettings(field.slice(4),set)
   if(!out.bse)return
  }else if(e.skinId===1176885&&field==='|hyperrocks|T|||'&&!hyper)hyper=true
  else if(e.skinId===1176885&&field==='11768850'&&!author)author=true
  else if(e.skinId===1062233&&e.skinVariant===210&&p.stringParams.length<=2&&
          p.stringParams.every(v=>typeof v==='string'&&decimal.test(v)&&Math.abs(Number(v))<=1)){
   // GetCurrentOpacity uses an absolute second field or a relative first.
   const [delta,absolute]=p.stringParams.map(Number)
   out.opacity=Math.max(0,Math.min(1,absolute??((set.opacity??.59)+delta)))
  }else return
 }
 if(hyper!==author)return
 if(hyper)out.hyper=true
 return out
}
